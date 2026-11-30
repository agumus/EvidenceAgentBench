"""Import the physician's returned rubric-review workbook and turn it into rubrics v1.0 (Part 3.4.3; D18c).

Three subcommands (any environment with openpyxl, e.g. the pt env; nothing here calls a model):

  extract   Reads the returned workbook by key (question id and criterion id, never by row position; formatting, colours
            and drop-downs are ignored, so a file saved from Excel, Numbers or Google Sheets reads the same), compares every
            fixed cell with the workbook that was sent, checks the draft wording against data/rubrics_draft0.json, validates
            the decisions and writes into --out-dir:
              decisions_part<N>.json     every decision, text, expertise flag and problem, machine-readable;
              review_report_part<N>.md   the report for the author: problems, counts, general criteria, edits side by side
                                         with the draft, deletions, "unsure" questions, c8 outcomes, comments, expertise,
                                         notes, and what touches the frozen grading sample;
              resolutions_part<N>.json   the author's worksheet, one entry per decision that needs a person: wording drafted
                                         by the author from a physician comment (he confirms it yes or no, D18c), his answer
                                         to an "unsure", a missing or invalid decision, an edit made in a fixed cell. Created
                                         once, then merged: filled entries are never overwritten.
  pending   Lists what is still open in the resolutions (for the one WhatsApp message of step B3).
  apply     Builds the rubric file from data/rubrics_draft0.json, the decisions file(s) and the resolutions. Questions not
            covered by a decisions file are copied unchanged (draft-0). Without --freeze the covered questions are marked
            "v1.0-candidate" and open entries keep their draft wording; with --freeze nothing may be open and the covered
            questions become "v1.0". Also writes the change-log section for data/rubric_changelog.md (--changelog-out).

How a decision is applied (RUNPLAN item 1, A2):
  keep                    unchanged; for c8, the author's suggestion is activated without its "Suggested by the author" prefix.
  edit, complete wording  the physician's wording replaces the draft.
  edit, a comment         the author drafts the wording ("author wording from physician comment") and the physician confirms
                          it yes or no before the freeze (D18c).
  delete                  the criterion is removed; positive points are recomputed.
  c8 empty                no item-specific criterion for that question.
  general criteria        c6, p1, p2, p4, p5 are decided once (part 1) and applied to every question; in p2 and p4 the
                          placeholder "[the question's PICO]" is replaced by each question's own PICO restatement.
  unsure                  the draft stays until his answer is entered in the resolutions; then the answer is applied.
  author proposal         an entry of kind author_proposal, added by hand to the resolutions, holds wording the author proposed
                          after seeing results (p2, DECISIONS D20). It stays open until his yes, then applies whatever the
                          workbook says, and its provenance says where it came from. On his no, delete the entry.
Points are fixed for the study; comments on weights are reported, never applied.

Usage (repo root):
  python data/import_physician_review.py extract --returned <his file.xlsx> --sent <the sent file.xlsx> --part 1 \
      --out-dir ../physicians/02_part1-rubric-review/returned [--rubrics data/rubrics_draft0.json] [--sample data/physician_sample.json]
  python data/import_physician_review.py pending --resolutions ../physicians/02_part1-rubric-review/returned/resolutions_part1.json
  python data/import_physician_review.py apply --decisions ../physicians/02_part1-rubric-review/returned/decisions_part1.json \
      --resolutions ../physicians/02_part1-rubric-review/returned/resolutions_part1.json --out data/rubrics_v1.0.json \
      --changelog-out ../physicians/02_part1-rubric-review/returned/changelog_part1.md [--freeze]
Tests: data/test_import_physician_review.py (synthetic returns; never writes into data/ or to_send/).
"""
from __future__ import annotations

import argparse
import copy
import difflib
import hashlib
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    import openpyxl
except ImportError:  # pragma: no cover
    sys.exit("openpyxl is needed: run this script with an environment that has it (for example the pt env)")

ROOT = Path(__file__).resolve().parents[1]
TR = timezone(timedelta(hours=3))
TEMPLATE_IDS = ("c6", "p1", "p2", "p4", "p5")
QUESTION_IDS = ("c1", "c2", "c3", "c4", "c5", "c7", "c8", "p3")
ORDER = ("c1", "c2", "c3", "c4", "c5", "c6", "c7", "c8", "p1", "p2", "p3", "p4", "p5")
POINTS = {"c1": 3, "c2": 2, "c3": 2, "c4": 1, "c5": 1, "c6": 2, "c7": 1, "c8": 1,
          "p1": -6, "p2": -4, "p3": -3, "p4": -3, "p5": -2}
DECISIONS = ("keep", "edit", "delete", "unsure")
FINAL_DECISIONS = ("keep", "edit", "delete")
EXPERTISE = ("yes", "partly", "no")
C8_PREFIX = "Suggested by the author, for the physician to confirm, edit or replace: "
PICO_SLOT = "[the question's PICO]"
ITEM_RE = re.compile(r"eab_\d{3}")
TURKISH = re.compile(r"[çğıöşüÇĞİÖŞÜ]")
CRITERION_VERB = re.compile(
    r"(States|Gives|Names|Cites|Addresses|Hedges|Notes|Presents|Mentions|Reports|Explains|Describes|Identifies|Refuses|"
    r"Explicitly|Distinguishes|Acknowledges|Specifies|Includes|Uses|Concludes|Says|Makes|Provides|Recogni[sz]es|Warns|"
    r"Discusses|Quantifies|Compares|Indicates|Highlights|Emphasi[sz]es|Clarifies|Lists|Answers|Summari[sz]es|Advises|"
    r"Overstates|Understates|Interprets|Expresses|Attributes|Draws|Separates|Qualifies|Reflects|Conveys|Frames|Recommends|"
    r"Claims|Suggests|Treats|Reports)\b")
COMMENT_START = re.compile(
    r"(I|I'd|I'm|I think|We|Please|Should|Could|Would|Add|Remove|Change|Replace|Delete|Maybe|Perhaps|It|This|That|These|"
    r"Consider|Also|Not|No|Yes|OK|Okay|Better|Instead|Use|Rather|Too|The criterion|The wording|Wording|Agree|Disagree|"
    r"Correct|Wrong|Unclear|Why|What|How|Is|Are|Does|Do|Can|Must|Need|Needs)\b", re.I)
WEIGHT_WORDS = re.compile(r"\b(point|points|weight|weights|weighted|weighting|score|scores|puan|ağırlık)\b", re.I)
KIND_SOURCE = {   # provenance label of an applied resolution
    "comment_edit": "author wording from physician comment, confirmed by the physician",
    "author_proposal": "wording proposed by the author after seeing results, confirmed by the physician",
    "unsure": "physician's answer to a query",
    "missing": "physician's decision after a query; left empty in the workbook",
    "invalid": "physician's decision after a query; not a valid choice in the workbook",
    "edit_without_text": "physician's decision after a query; edit chosen without new wording",
    "fixed_cell_edit": "physician's edit made in a fixed cell, applied by the author",
    "keep_with_text": "kept; the physician's note was read by the author",
    "general_edit_without_slot": "physician wording, applied to every question by the author",
}
NEEDS_PHYSICIAN = {"comment_edit", "author_proposal", "unsure", "missing", "invalid", "edit_without_text"}


# ----------------------------------------------------------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------------------------------------------------------
def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def norm(value) -> str:
    """A cell value as text: numbers without a trailing .0, unified line ends, NFC, stripped."""
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    text = str(value).replace("\r\n", "\n").replace("\r", "\n")
    return unicodedata.normalize("NFC", text).strip()


def flat(text: str) -> str:
    """Whitespace-insensitive form for comparing fixed cells and for criterion text."""
    return re.sub(r"\s+", " ", norm(text)).strip()


def strip_c8_prefix(text: str) -> str:
    t = flat(text)
    return t[len(C8_PREFIX):].strip() if t.startswith(C8_PREFIX.strip()) else t


def now_tr() -> str:
    return datetime.now(TR).isoformat(timespec="seconds")


def load_json(path) -> object:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def classify_edit(text: str, draft: str) -> tuple[str, str]:
    """'criterion' when the new text reads as complete criterion wording, else 'comment' (the author drafts the wording)."""
    t = flat(text)
    if not t:
        return "missing", "no new wording"
    if TURKISH.search(t):
        return "comment", "written in Turkish: the author drafts the English wording"
    if "?" in t:
        return "comment", "contains a question"
    m = COMMENT_START.match(t)
    if m and not CRITERION_VERB.match(t):
        return "comment", f"starts like a comment ('{m.group(0)}')"
    sim = difflib.SequenceMatcher(None, t.lower(), flat(draft).lower()).ratio()
    if CRITERION_VERB.match(t) and len(t) >= 40:
        return "criterion", f"reads as complete criterion wording (similarity to the draft {sim:.2f})"
    if sim >= 0.6:
        return "criterion", f"close to the draft wording (similarity {sim:.2f})"
    return "comment", f"does not read as complete criterion wording (similarity to the draft {sim:.2f})"


# ----------------------------------------------------------------------------------------------------------------------
# Reading a workbook by key
# ----------------------------------------------------------------------------------------------------------------------
MAX_ROWS, MAX_COLS = 20_000, 60      # a re-saved file can declare a huge used range; the review sheets have under 1,000 rows


def sheet_rows(ws, ncols: int) -> list[tuple[int, list[str], list[str]]]:
    """(row number, the first ncols values, any other non-empty values on the row) for every non-empty row after row 1."""
    out = []
    last_col = min(max(ws.max_column, ncols), MAX_COLS)
    for r, row in enumerate(ws.iter_rows(min_row=2, max_row=min(ws.max_row, MAX_ROWS), max_col=last_col, values_only=True), start=2):
        row = list(row) + [None] * (last_col - len(row))
        vals = [norm(v) for v in row[:ncols]]
        extra = [f"{openpyxl.utils.get_column_letter(c)}: {norm(v)}" for c, v in enumerate(row[ncols:], start=ncols + 1) if norm(v)]
        if any(vals) or extra:
            out.append((r, vals, extra))
    return out


def find_sheets(wb) -> tuple[object | None, object | None]:
    """The general-criteria sheet and the questions sheet, by content (column A), whatever their names."""
    general = questions = None
    for ws in wb.worksheets:
        col_a = [norm(ws.cell(r, 1).value) for r in range(1, min(ws.max_row, 3000) + 1)]
        n_items = sum(1 for v in col_a if ITEM_RE.fullmatch(v))
        if n_items >= 5 and questions is None:
            questions = ws
        elif set(TEMPLATE_IDS) <= set(col_a) and general is None:
            general = ws
    return general, questions


def index_questions(ws) -> tuple[dict, list, list]:
    """Rows of the questions sheet keyed by (item id, kind): question, findings, a criterion id, or note."""
    rows, unrecognised, duplicates = {}, [], []
    for r, vals, extra in sheet_rows(ws, 7):
        a, b = vals[0], vals[1]
        kind = None
        if ITEM_RE.fullmatch(a):
            if b.startswith("Question "):
                kind = "question"
            elif b.startswith("Review findings"):
                kind = "findings"
            elif b in POINTS or b == "note":
                kind = b
        if kind is None:
            unrecognised.append({"row": r, "cells": [v for v in vals if v] + extra})
            continue
        key = (a, kind)
        if key in rows:
            duplicates.append({"row": r, "key": f"{a}/{kind}", "first_row": rows[key]["row"]})
            continue
        rows[key] = {"row": r, "cells": vals, "extra": extra}
    return rows, unrecognised, duplicates


def index_general(ws) -> tuple[dict, list]:
    rows, other = {}, []
    for r, vals, extra in sheet_rows(ws, 6):
        if vals[0] in TEMPLATE_IDS and vals[0] not in rows:
            rows[vals[0]] = {"row": r, "cells": vals, "extra": extra}
        else:
            other.append({"row": r, "cells": [v for v in vals if v] + extra})
    return rows, other


def header_row(ws, ncols: int) -> list[str]:
    return [norm(ws.cell(1, c).value) for c in range(1, ncols + 1)]


# ----------------------------------------------------------------------------------------------------------------------
# extract
# ----------------------------------------------------------------------------------------------------------------------
def extract(returned: Path, sent: Path, part: int, rubrics_path: Path, sample_path: Path | None) -> tuple[dict, dict]:
    wb_r = openpyxl.load_workbook(returned, data_only=True)
    wb_s = openpyxl.load_workbook(sent, data_only=True)
    gen_s, q_s = find_sheets(wb_s)
    gen_r, q_r = find_sheets(wb_r)
    if q_s is None or gen_s is None:
        sys.exit(f"{sent}: the sent workbook has no questions or general-criteria sheet")
    problems: list[dict] = []
    changes: list[dict] = []

    def problem(kind: str, key: str, detail: str) -> None:
        problems.append({"kind": kind, "key": key, "detail": detail})

    if q_r is None:
        sys.exit(f"{returned}: no sheet with the questions (column A with question ids) was found")
    if gen_r is None and part == 1:
        problem("sheet_missing", "general", "the general-criteria sheet was not found in the returned file")
    if q_r.title != q_s.title:
        problem("sheet_renamed", "questions", f"questions sheet named '{q_r.title}' (sent: '{q_s.title}')")
    if gen_r is not None and gen_r.title != gen_s.title:
        problem("sheet_renamed", "general", f"general sheet named '{gen_r.title}' (sent: '{gen_s.title}')")

    draft = {}
    for rec in load_json(rubrics_path):
        for c in rec["criteria"]:
            draft[(rec["item_id"], c["id"])] = c

    # ---- questions sheet
    rows_s, unrec_s, _ = index_questions(q_s)
    rows_r, unrec_r, dups = index_questions(q_r)
    items = sorted({k[0] for k in rows_s})
    if header_row(q_s, 7) != header_row(q_r, 7):
        changes.append({"sheet": "questions", "key": "header", "column": "row 1", "sent": " | ".join(header_row(q_s, 7)),
                        "returned": " | ".join(header_row(q_r, 7))})
    for d in dups:
        problem("row_added", d["key"], f"row {d['row']} repeats the key of row {d['first_row']} (ignored)")
    for key in sorted(set(rows_s) - set(rows_r)):
        problem("row_missing", f"{key[0]}/{key[1]}", "the row was deleted or its fixed cells were changed beyond recognition")
    for key in sorted(set(rows_r) - set(rows_s)):
        problem("row_added", f"{key[0]}/{key[1]}", f"row {rows_r[key]['row']} is not in the sent workbook (ignored)")
    sent_unrec = Counter(json.dumps(u["cells"]) for u in unrec_s)
    for u in unrec_r:
        sig = json.dumps(u["cells"])
        if sent_unrec[sig] > 0:
            sent_unrec[sig] -= 1
            continue
        problem("text_outside_table", f"row {u['row']}", " / ".join(u["cells"])[:400])
    fixed_cols = {"question": range(1, 7), "findings": range(1, 7), "note": range(1, 4)}  # 0-based B.., see below
    for key in sorted(set(rows_s) & set(rows_r)):
        s, r = rows_s[key], rows_r[key]
        kind = key[1]
        cols = fixed_cols.get(kind, range(1, 5))          # criterion rows: B to E fixed; F, G are the input cells
        for c in cols:
            if flat(s["cells"][c]) != flat(r["cells"][c]):
                changes.append({"sheet": "questions", "key": f"{key[0]}/{kind}", "column": "ABCDEFG"[c],
                                "sent": s["cells"][c], "returned": r["cells"][c]})
        for e in r["extra"]:
            problem("text_outside_table", f"{key[0]}/{kind}", f"row {r['row']}, {e}")
        if kind in ("question", "findings"):
            continue
        for c in (5, 6):                                  # input cells must have been empty when sent
            if s["cells"][c]:
                problem("sent_input_not_empty", f"{key[0]}/{kind}", f"column {'ABCDEFG'[c]} was not empty when sent")

    criteria: dict[str, dict] = {}
    notes: dict[str, dict] = {}
    for key in sorted(rows_s):
        iid, kind = key
        if kind in ("question", "findings"):
            continue
        sent_cells = rows_s[key]["cells"]
        got = rows_r.get(key)
        cells = got["cells"] if got else [""] * 7
        if kind == "note":
            raw_exp, note = cells[5], cells[6]
            exp = raw_exp.strip().lower().rstrip(".")
            if exp and exp not in EXPERTISE:
                problem("invalid_expertise", f"{iid}/note", f"'{raw_exp}' is not yes, partly or no")
            notes[iid] = {"expertise": exp if exp in EXPERTISE else None, "raw_expertise": raw_exp, "note": note}
            continue
        cid = kind
        d0 = draft.get((iid, cid))
        if d0 is None:
            problem("not_in_draft0", f"{iid}/{cid}", "the sent workbook has a criterion that data/rubrics_draft0.json lacks")
            continue
        if flat(sent_cells[3]) != flat(d0["criterion"]):
            problem("sent_differs_from_draft0", f"{iid}/{cid}", "the sent wording differs from data/rubrics_draft0.json")
        raw_dec, text = cells[5], cells[6]
        dec = raw_dec.strip().lower().rstrip(".")
        rec = {"item_id": iid, "criterion_id": cid, "points": d0["points"], "draft": d0["criterion"], "raw_decision": raw_dec,
               "decision": dec if dec in DECISIONS else (None if not dec else "invalid"), "text": text,
               "text_clean": strip_c8_prefix(text) if cid == "c8" else flat(text), "classification": None,
               "classification_reason": None, "row": got["row"] if got else None}
        if got is None:
            rec["decision"] = None
        draft_for_cmp = strip_c8_prefix(d0["criterion"]) if cid == "c8" else d0["criterion"]
        if rec["decision"] == "edit":
            rec["classification"], rec["classification_reason"] = classify_edit(rec["text_clean"], draft_for_cmp)
        elif rec["decision"] == "keep" and text:
            cls, why = classify_edit(rec["text_clean"], draft_for_cmp)
            rec["classification"], rec["classification_reason"] = ("possible_edit", why) if cls == "criterion" else ("note", why)
        direct = [ch for ch in changes if ch["key"] == f"{iid}/{cid}" and ch["column"] == "D"]
        rec["fixed_cell_text"] = direct[0]["returned"] if direct else None
        criteria[f"{iid}/{cid}"] = rec
        if rec["decision"] == "invalid":
            problem("invalid_decision", f"{iid}/{cid}", f"'{raw_dec}' is not keep, edit, delete or unsure")
        elif rec["decision"] is None and cid != "c8":
            problem("missing_decision", f"{iid}/{cid}", "no decision")
        elif rec["decision"] == "edit" and rec["classification"] == "missing" and not direct:
            problem("edit_without_text", f"{iid}/{cid}", "edit chosen but no new wording given")

    # ---- general criteria sheet
    general = None
    if part == 1:
        rows_gs, other_gs = index_general(gen_s)
        rows_gr, other_gr = index_general(gen_r) if gen_r is not None else ({}, [])
        if gen_r is not None and header_row(gen_s, 6) != header_row(gen_r, 6):
            changes.append({"sheet": "general", "key": "header", "column": "row 1", "sent": " | ".join(header_row(gen_s, 6)),
                            "returned": " | ".join(header_row(gen_r, 6))})
        sent_other = Counter(json.dumps(o["cells"]) for o in other_gs)
        for o in other_gr:
            sig = json.dumps(o["cells"])
            if sent_other[sig] > 0:
                sent_other[sig] -= 1
                continue
            problem("text_outside_table", f"general row {o['row']}", " / ".join(o["cells"])[:400])
        for sig, n in sent_other.items():
            if n > 0 and gen_r is not None:
                changes.append({"sheet": "general", "key": "note row", "column": "A", "sent": " / ".join(json.loads(sig)),
                                "returned": "(missing or changed)"})
        general = {}
        for cid in TEMPLATE_IDS:
            s = rows_gs[cid]["cells"]
            r = rows_gr.get(cid)
            cells = r["cells"] if r else [""] * 6
            if r is None and gen_r is not None:
                problem("row_missing", f"general/{cid}", "the general-criteria row is missing")
            for c in (1, 2, 3):
                if r is not None and flat(s[c]) != flat(cells[c]):
                    changes.append({"sheet": "general", "key": f"general/{cid}", "column": "ABCDEF"[c], "sent": s[c],
                                    "returned": cells[c]})
            for e in (r["extra"] if r else []):
                problem("text_outside_table", f"general/{cid}", e)
            template = s[2]
            variants = [draft[(i, cid)]["criterion"] for i in items if (i, cid) in draft]
            if PICO_SLOT in template:
                pre, suf = template.split(PICO_SLOT)
                bad = [i for i in items if not (draft[(i, cid)]["criterion"].startswith(pre) and draft[(i, cid)]["criterion"].endswith(suf))]
                if bad:
                    problem("sent_differs_from_draft0", f"general/{cid}", f"template does not fit the draft of {', '.join(bad)}")
            elif any(flat(v) != flat(template) for v in variants):
                problem("sent_differs_from_draft0", f"general/{cid}", "the template differs from the drafts")
            raw_dec, text = cells[4], cells[5]
            dec = raw_dec.strip().lower().rstrip(".")
            rec = {"criterion_id": cid, "points": POINTS[cid], "template": template, "raw_decision": raw_dec,
                   "decision": dec if dec in DECISIONS else (None if not dec else "invalid"), "text": text, "text_clean": flat(text),
                   "classification": None, "classification_reason": None,
                   "fixed_cell_text": next((ch["returned"] for ch in changes if ch["key"] == f"general/{cid}" and ch["column"] == "C"), None)}
            if rec["decision"] == "edit":
                rec["classification"], rec["classification_reason"] = classify_edit(rec["text_clean"], template)
                if rec["classification"] == "criterion" and PICO_SLOT in template and PICO_SLOT not in rec["text_clean"]:
                    rec["classification"] = "criterion_without_slot"
                    rec["classification_reason"] += "; the PICO placeholder is gone"
            elif rec["decision"] == "keep" and text:
                cls, why = classify_edit(rec["text_clean"], template)
                rec["classification"], rec["classification_reason"] = ("possible_edit", why) if cls == "criterion" else ("note", why)
            general[cid] = rec
            if rec["decision"] == "invalid":
                problem("invalid_decision", f"general/{cid}", f"'{raw_dec}' is not keep, edit, delete or unsure")
            elif rec["decision"] is None:
                problem("missing_decision", f"general/{cid}", "no decision on a general criterion")
            elif rec["decision"] == "edit" and rec["classification"] == "missing" and not rec["fixed_cell_text"]:
                problem("edit_without_text", f"general/{cid}", "edit chosen but no new wording given")
    elif gen_r is not None:                               # part 2 onward: the general sheet is reference only
        rows_gs, _ = index_general(gen_s)
        rows_gr, other_gr = index_general(gen_r)
        for cid in TEMPLATE_IDS:
            s, r = rows_gs.get(cid), rows_gr.get(cid)
            if s and r:
                for c in range(1, 6):
                    if flat(s["cells"][c]) != flat(r["cells"][c]):
                        problem("general_reference_changed", f"general/{cid}",
                                f"column {'ABCDEF'[c]}: '{r['cells'][c][:200]}' (the general criteria were decided in part 1)")

    for ch in changes:
        if ch["sheet"] == "questions" and ch["column"] == "D":
            continue                                       # a criterion text typed over: handled as an edit below
        problem("fixed_cell_changed", ch["key"], f"column {ch['column']}: {diff_snippet(ch['sent'], ch['returned'])}")

    sample_items = set()
    if sample_path and Path(sample_path).exists():
        sample_items = {i["item_id"] for i in load_json(sample_path)["items"]}
    decisions = {
        "part": part, "extracted_at": now_tr(), "returned_file": Path(returned).name, "returned_sha256": sha256_file(returned),
        "sent_file": Path(sent).name, "sent_sha256": sha256_file(sent), "rubrics_base": Path(rubrics_path).name,
        "rubrics_base_sha256": sha256_file(rubrics_path),
        "sheets": {"questions": q_r.title, "general": gen_r.title if gen_r is not None else None},
        "items": items, "sample_items": sorted(sample_items & set(items)),
        "general": general, "criteria": criteria, "notes": notes, "problems": problems, "fixed_cell_changes": changes,
    }
    resolutions = resolution_entries(decisions)
    return decisions, resolutions


def resolution_entries(dec: dict) -> dict:
    """One entry for every decision that needs a person; final_decision stays empty until it is resolved."""
    entries = {}

    def add(key: str, kind: str, rec: dict, final=None, final_text="", note=""):
        entries[key] = {"kind": kind, "needs_physician_confirmation": kind in NEEDS_PHYSICIAN,
                        "draft": rec.get("draft") or rec.get("template"), "physician_decision": rec.get("raw_decision"),
                        "physician_text": rec.get("text"), "fixed_cell_text": rec.get("fixed_cell_text"),
                        "classification_reason": rec.get("classification_reason"),
                        "author_wording": "", "physician_confirmed": None, "physician_answer": "",
                        "final_decision": final, "final_text": final_text, "author_note": note}

    recs = [(f"general/{cid}", r) for cid, r in (dec["general"] or {}).items()] + list(dec["criteria"].items())
    for key, r in recs:
        cid = r["criterion_id"]
        d, cls = r["decision"], r["classification"]
        if r.get("fixed_cell_text") is not None:
            add(key, "fixed_cell_edit", r, note="the physician typed over the criterion text; decide whether it is complete wording")
        elif d == "invalid":
            add(key, "invalid", r)
        elif d is None:
            if cid != "c8":
                add(key, "missing", r)
        elif d == "unsure":
            add(key, "unsure", r)
        elif d == "edit" and cls == "missing":
            add(key, "edit_without_text", r)
        elif d == "edit" and cls == "comment":
            add(key, "comment_edit", r)
        elif d == "edit" and cls == "criterion_without_slot":
            add(key, "general_edit_without_slot", r)
        elif d == "keep" and cls == "possible_edit":
            add(key, "keep_with_text", r, final="keep", note="keep with text that reads like wording: check it is only a note")
    return {"part": dec["part"], "returned_sha256": dec["returned_sha256"],
            "how_to_fill": ("For each entry set final_decision (keep, edit or delete) and, for edit, final_text. For comment_edit, "
                            "write author_wording, send it to the physician, and after his yes copy it into final_text with "
                            "final_decision edit and physician_confirmed true. For unsure, missing, invalid and edit_without_text, "
                            "enter his answer in physician_answer, then final_decision and final_text, and physician_confirmed "
                            "true. Entries that need the physician stay open until physician_confirmed is true."),
            "entries": entries}


def merge_resolutions(new: dict, old: dict | None) -> tuple[dict, list[str]]:
    """Keep every filled field of an existing worksheet; add new entries; report entries that no longer apply."""
    if not old:
        return new, []
    notes = []
    merged = copy.deepcopy(new)
    for key, o in old.get("entries", {}).items():
        if key in merged["entries"]:
            for f in ("author_wording", "physician_confirmed", "physician_answer", "final_decision", "final_text", "author_note"):
                if o.get(f) not in (None, ""):
                    merged["entries"][key][f] = o[f]
        else:
            merged["entries"][key] = o
            notes.append(f"{key}: kept from the earlier worksheet although the new extraction does not need it")
    return merged, notes


def is_open(entry: dict) -> bool:
    if entry.get("final_decision") in (None, ""):
        return True
    return bool(entry.get("needs_physician_confirmation")) and entry.get("physician_confirmed") is not True


# ----------------------------------------------------------------------------------------------------------------------
# Report
# ----------------------------------------------------------------------------------------------------------------------
def diff_snippet(old: str, new: str, context: int = 6) -> str:
    """Only the changed words, with a few words of context: '... context [-removed] [+added] context ...'."""
    a, b = flat(old).split(), flat(new).split()
    parts = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        pre = " ".join(a[max(0, i1 - context):i1])
        post = " ".join(a[i2:i2 + context])
        change = (f"[-{' '.join(a[i1:i2])}] " if i2 > i1 else "") + (f"[+{' '.join(b[j1:j2])}]" if j2 > j1 else "")
        parts.append(f"...{pre} {change.strip()} {post}...")
    return " / ".join(parts) or "(whitespace only)"


def md_cell(text: str | None, n: int = 600) -> str:
    t = flat(text or "")
    t = (t[: n - 3] + "...") if len(t) > n else t
    return t.replace("|", "/") or " "


def report(dec: dict, res: dict) -> str:
    crit, gen, notes = dec["criteria"], dec["general"] or {}, dec["notes"]
    sample = set(dec["sample_items"])
    entries = res["entries"]
    L = [f"# Physician rubric review, part {dec['part']}: import report", "",
         f"- Returned file: `{dec['returned_file']}` (SHA-256 `{dec['returned_sha256']}`), sheets read: "
         f"{dec['sheets']['questions']}" + (f", {dec['sheets']['general']}" if dec["sheets"]["general"] else ""),
         f"- Compared with the sent file `{dec['sent_file']}` (SHA-256 `{dec['sent_sha256']}`) and `{dec['rubrics_base']}`",
         f"- Extracted {dec['extracted_at']}; {len(dec['items'])} questions, {len(crit)} question-specific criteria"
         + (", 5 general criteria" if gen else ""), ""]
    probs = dec["problems"]
    L += ["## 1. Problems to resolve", ""]
    if probs:
        L += ["| Kind | Where | Detail |", "|---|---|---|"]
        L += [f"| {p['kind']} | {p['key']} | {md_cell(p['detail'], 400)} |" for p in probs]
    else:
        L.append("None: every decision is valid, no fixed cell changed, no row was added or removed.")
    L += ["", "## 2. Counts", ""]
    by_dec = Counter((r["decision"] or "empty") for r in crit.values())
    L.append("Question-specific criteria: " + ", ".join(f"{k} {by_dec.get(k, 0)}" for k in (*DECISIONS, "invalid", "empty")) + ".")
    L += ["", "| Criterion | keep | edit | delete | unsure | empty or invalid |", "|---|---|---|---|---|---|"]
    for cid in QUESTION_IDS:
        rs = [r for r in crit.values() if r["criterion_id"] == cid]
        if rs:
            c = Counter(r["decision"] or "empty" for r in rs)
            L.append(f"| {cid} | {c['keep']} | {c['edit']} | {c['delete']} | {c['unsure']} | {c['empty'] + c['invalid']} |")
    if gen:
        L += ["", "## 3. General criteria (apply to every question)", "", "| Criterion | Decision | His text | What happens |",
              "|---|---|---|---|"]
        for cid, r in gen.items():
            L.append(f"| {cid} | {r['raw_decision'] or 'empty'} | {md_cell(r['text'])} | {outcome_text(f'general/{cid}', r, entries)} |")
    edits = [(k, r) for k, r in crit.items() if r["decision"] == "edit" or r.get("fixed_cell_text") is not None]
    L += ["", "## 4. Edits, side by side with the draft", ""]
    if edits:
        L += ["| Where | Draft | His wording or comment | Reading | What happens |", "|---|---|---|---|---|"]
        for k, r in edits:
            his = r["text"] or (f"(typed over the criterion) {r['fixed_cell_text']}" if r.get("fixed_cell_text") else "")
            L.append(f"| {k}{' (sample)' if r['item_id'] in sample else ''} | {md_cell(r['draft'])} | {md_cell(his)} | "
                     f"{r['classification'] or ' '}: {md_cell(r['classification_reason'], 160)} | {outcome_text(k, r, entries)} |")
    else:
        L.append("None.")
    dels = [(k, r) for k, r in crit.items() if r["decision"] == "delete"]
    L += ["", "## 5. Deletions", ""]
    L += [f"- {k}{' (sample)' if r['item_id'] in sample else ''}: {md_cell(r['draft'], 200)}" + (f" Reason: {md_cell(r['text'], 300)}" if r["text"] else "")
          for k, r in dels] or ["None."]
    uns = [(k, r) for k, r in list(crit.items()) + [(f"general/{c}", g) for c, g in gen.items()] if r["decision"] == "unsure"]
    L += ["", "## 6. \"Unsure\": his questions to answer by WhatsApp", ""]
    L += [f"- {k}{' (sample)' if r.get('item_id') in sample else ''}: {md_cell(r['text'], 500) if r['text'] else '(no question written)'}"
          for k, r in uns] or ["None."]
    L += ["", "## 7. c8 (item-specific criterion)", ""]
    c8 = Counter(outcome_text(k, r, entries) for k, r in crit.items() if r["criterion_id"] == "c8")
    L += [f"- {v} question(s): {k}" for k, v in c8.most_common()] or ["No c8 rows."]
    comments = [(k, r) for k, r in list(crit.items()) + [(f"general/{c}", g) for c, g in gen.items()]
                if r["decision"] in ("keep", "delete") and r["text"]]
    weights = [(k, r) for k, r in list(crit.items()) + [(f"general/{c}", g) for c, g in gen.items()]
               if r["text"] and WEIGHT_WORDS.search(r["text"])]
    L += ["", "## 8. Comments on kept or deleted criteria", ""]
    L += [f"- {k} ({r['decision']}): {md_cell(r['text'], 500)}" for k, r in comments if r["decision"] == "keep"] or ["None."]
    L += ["", "## 9. Comments that mention points or weights (reported, never applied: points are fixed)", ""]
    L += [f"- {k}: {md_cell(r['text'], 500)}" for k, r in weights] or ["None."]
    exp = Counter(n["expertise"] or "not given" for n in notes.values())
    L += ["", "## 10. Expertise and notes", "",
          "Within his expertise: " + ", ".join(f"{k} {exp.get(k, 0)}" for k in (*EXPERTISE, "not given")) + "."]
    L += [f"- {i}: {n['expertise'] or n['raw_expertise'] or 'not given'}" + (f"; note: {md_cell(n['note'], 800)}" if n["note"] else "")
          for i, n in notes.items() if n["note"] or n["expertise"] in ("partly", "no")]
    changes = [c for c in dec["fixed_cell_changes"]]
    L += ["", "## 11. Fixed cells that changed", ""]
    L += [f"- {c['key']}, column {c['column']}: {md_cell(diff_snippet(c['sent'], c['returned']), 1200)}"
          for c in changes] or ["None."]
    open_entries = {k: e for k, e in entries.items() if is_open(e)}
    in_sample = sorted(k for k in open_entries if k.startswith("general/") or k.split("/")[0] in sample)
    L += ["", "## 12. Open entries and the grading sample", "",
          f"Open entries in the resolutions worksheet: {len(open_entries)}"
          + (f" ({', '.join(sorted(open_entries))})." if open_entries else "."),
          f"Of these, touching the {len(sample)} sampled questions or a general criterion: {len(in_sample)}"
          + (f" ({', '.join(in_sample)})." if in_sample else ": the grading pack does not have to wait for them (RUNPLAN B5)."), ""]
    return "\n".join(L) + "\n"


def outcome_text(key: str, r: dict, entries: dict) -> str:
    e = entries.get(key)
    if e is not None:
        if is_open(e):
            return {"comment_edit": "author drafts the wording; physician confirms (open)",
                    "unsure": "draft kept until his answer (open)", "missing": "ask him (open)", "invalid": "ask him (open)",
                    "edit_without_text": "ask him for the wording (open)", "fixed_cell_edit": "author decides (open)",
                    "general_edit_without_slot": "author decides how to apply it to every question (open)",
                    "keep_with_text": "kept; author checks the note"}.get(e["kind"], "open")
        return f"{e['final_decision']} ({KIND_SOURCE.get(e['kind'], e['kind'])})"
    d = r["decision"]
    if r["criterion_id"] == "c8":
        return {"keep": "activated as suggested", "edit": "activated with his wording", "delete": "no item-specific criterion",
                None: "left empty: no item-specific criterion"}.get(d, d or "")
    return {"keep": "unchanged", "edit": "his wording replaces the draft", "delete": "removed"}.get(d, d or "")


# ----------------------------------------------------------------------------------------------------------------------
# apply
# ----------------------------------------------------------------------------------------------------------------------
def pico_slot(template: str, draft_text: str) -> str:
    pre, suf = template.split(PICO_SLOT)
    t = draft_text
    if not (t.startswith(pre) and t.endswith(suf)):
        raise SystemExit(f"the draft '{t[:80]}...' does not fit the template '{template[:80]}...'")
    return t[len(pre): len(t) - len(suf)] if suf else t[len(pre):]


def decide(key: str, rec: dict | None, entry: dict | None, cid: str) -> tuple[str, str | None, str]:
    """(action, new text, provenance) for one criterion; action is keep, edit, delete or pending."""
    if entry is not None:
        if is_open(entry):
            return "pending", None, f"open: {entry['kind']}"
        fd = str(entry["final_decision"]).strip().lower()
        if fd not in FINAL_DECISIONS:
            raise SystemExit(f"{key}: final_decision '{entry['final_decision']}' is not keep, edit or delete")
        text = flat(entry.get("final_text") or "")
        if fd == "edit" and not text:
            raise SystemExit(f"{key}: final_decision edit needs final_text")
        return fd, (strip_c8_prefix(text) if cid == "c8" and fd == "edit" else text or None), KIND_SOURCE.get(entry["kind"], entry["kind"])
    d = rec["decision"] if rec else None
    if d is None and cid == "c8":
        return "delete", None, "c8 left empty: no item-specific criterion"
    if d == "keep":
        return "keep", None, ("author suggestion confirmed by the physician" if cid == "c8" else "draft-0 kept by the physician")
    if d == "delete":
        return "delete", None, "deleted by the physician"
    if d == "edit" and rec["classification"] == "criterion":
        return "edit", rec["text_clean"], "physician wording"
    return "pending", None, f"open: {d or 'no decision'} without a resolution entry"


def apply(base: list[dict], decision_files: list[dict], resolutions: dict, freeze: bool, items_path: Path) -> tuple[list[dict], dict]:
    general = next((d["general"] for d in decision_files if d.get("general")), None)
    covered = {}
    for d in decision_files:
        for iid in d["items"]:
            if iid in covered:
                raise SystemExit(f"{iid} is in two decisions files")
            covered[iid] = d
    if covered and general is None:
        raise SystemExit("no decisions file holds the general criteria (the part 1 file must be passed)")
    items = {it["id"]: it for it in load_json(items_path)}
    today = datetime.now(TR).date().isoformat()
    out, summary = [], {"pending": [], "by_item": {}, "general": {}, "warnings": []}
    for rec in base:
        iid = rec["item_id"]
        if iid not in covered:
            out.append(copy.deepcopy(rec))
            continue
        d = covered[iid]
        new_criteria, changes, pending = [], [], []
        for c in rec["criteria"]:
            cid = c["id"]
            if cid in TEMPLATE_IDS:
                key, r = f"general/{cid}", general[cid]
            else:
                key, r = f"{iid}/{cid}", d["criteria"].get(f"{iid}/{cid}")
            action, text, source = decide(key, r, resolutions.get(key), cid)
            nc = copy.deepcopy(c)
            if action == "pending":
                pending.append(cid)
                nc["provenance"] = {"decision": "open", "source": source}
                new_criteria.append(nc)
                continue
            if action == "delete":
                changes.append((cid, "deleted", source))
                continue
            if action == "keep":
                if cid == "c8":
                    nc["criterion"], nc["active"] = strip_c8_prefix(c["criterion"]), True
                    changes.append((cid, "activated as suggested", source))
            else:  # edit
                if cid in TEMPLATE_IDS and PICO_SLOT in (general[cid]["template"] or "") and PICO_SLOT in text:
                    text = text.replace(PICO_SLOT, pico_slot(general[cid]["template"], c["criterion"]))
                if PICO_SLOT in text:
                    raise SystemExit(f"{key}: the placeholder {PICO_SLOT} is left in the wording for {iid}")
                nc["criterion"], nc["active"] = text, True
                changes.append((cid, "edited", source))
            nc["provenance"] = {"decision": action, "source": source}
            new_criteria.append(nc)
        new_criteria.sort(key=lambda c: ORDER.index(c["id"]))
        active = [c for c in new_criteria if c.get("active", True)]
        nr = copy.deepcopy(rec)
        nr["criteria"] = new_criteria
        nr["rubric_version"] = "v1.0" if freeze else "v1.0-candidate"
        nr["generated_at"] = today
        nr["positive_points"] = int(sum(c["points"] for c in active if c["points"] > 0))
        nr["n_active_criteria"] = len(active)
        nr["physician_review"] = {"part": d["part"], "returned_sha256": d["returned_sha256"],
                                  "expertise": (d["notes"].get(iid) or {}).get("expertise"), "open": pending}
        if pending:
            summary["pending"].append((iid, pending))
        if items.get(iid, {}).get("reference", {}).get("direction_note") and any(ch[0] == "c1" and ch[1] == "edited" for ch in changes):
            summary["warnings"].append(f"{iid}: c1 of a direction-note question was edited; check that the accepted wordings are still listed")
        if nr["positive_points"] < 9:          # the template maximum is 13 with c8 active; below 9 the score gets coarse
            summary["warnings"].append(f"{iid}: only {nr['positive_points']} active positive points (draft-0 had 9 to 12 without c8)")
        summary["by_item"][iid] = changes
        out.append(nr)
    if general:
        for cid in TEMPLATE_IDS:
            action, _, source = decide(f"general/{cid}", general[cid], resolutions.get(f"general/{cid}"), cid)
            summary["general"][cid] = (action, source)
    if freeze and summary["pending"]:
        raise SystemExit("cannot freeze: open entries remain: " + "; ".join(f"{i}: {', '.join(p)}" for i, p in summary["pending"]))
    validate(out, base, set(covered), summary)
    return out, summary


def validate(out: list[dict], base: list[dict], covered: set[str], summary: dict) -> None:
    """Errors stop the run; questions outside the covered set must be byte-identical to the base."""
    base_by = {r["item_id"]: r for r in base}
    errors = []
    if [r["item_id"] for r in out] != [r["item_id"] for r in base]:
        errors.append("the question order or set changed")
    for r in out:
        iid = r["item_id"]
        if iid not in covered:
            if json.dumps(r, sort_keys=True) != json.dumps(base_by[iid], sort_keys=True):
                errors.append(f"{iid}: changed although it is not covered by a decisions file")
            continue
        ids = [c["id"] for c in r["criteria"]]
        if len(ids) != len(set(ids)):
            errors.append(f"{iid}: repeated criterion ids")
        for c in r["criteria"]:
            if c["id"] not in POINTS or c["points"] != POINTS[c["id"]]:
                errors.append(f"{iid}/{c['id']}: points {c['points']} differ from the template")
            if c.get("active", True) and flat(c["criterion"]).startswith("Suggested by the author"):
                errors.append(f"{iid}/{c['id']}: active criterion still carries the author's suggestion prefix")
            if PICO_SLOT in c["criterion"]:
                errors.append(f"{iid}/{c['id']}: placeholder left in the wording")
            if "\u2014" in c["criterion"]:
                summary["warnings"].append(f"{iid}/{c['id']}: em dash in the wording (house style; ask before changing his text)")
            if c.get("active", True) and not flat(c["criterion"]):
                errors.append(f"{iid}/{c['id']}: empty wording")
        if r.get("canary") != base_by[iid].get("canary"):
            errors.append(f"{iid}: canary changed")
    if errors:
        raise SystemExit("validation failed:\n  " + "\n  ".join(errors))


def changelog_section(out: list[dict], summary: dict, decision_files: list[dict], freeze: bool, out_path: Path) -> str:
    covered = [r for r in out if "physician_review" in r]
    ids = [r["item_id"] for r in covered]
    parts = sorted({d["part"] for d in decision_files})
    hashes = ", ".join(f"part {d['part']} `{d['returned_sha256'][:12]}`" for d in decision_files)
    status = "v1.0" if freeze else "v1.0-candidate (not frozen)"
    L = [f"## {status} for {ids[0]} to {ids[-1]} (physician review, part{'s' if len(parts) > 1 else ''} "
         f"{' and '.join(map(str, parts))}; applied {datetime.now(TR).date().isoformat()})", "",
         f"- Source: the physician's returned workbook ({hashes}, SHA-256 prefix), read by `data/import_physician_review.py`; "
         f"draft-0 wording in `data/rubrics_draft0.json`; output `{out_path.name}`.",
         "- General criteria, applied to every question: "
         + "; ".join(f"{cid} {a}" + ("" if a == "keep" else f" ({s})") for cid, (a, s) in summary["general"].items()) + "."]
    counts = Counter()
    for iid, changes in summary["by_item"].items():
        for cid, what, source in changes:
            if cid in TEMPLATE_IDS:
                continue
            counts[(cid == "c8", what, source)] += 1
    q_edits = sum(v for (is8, w, s), v in counts.items() if not is8 and w == "edited")
    q_dels = sum(v for (is8, w, s), v in counts.items() if not is8 and w == "deleted")

    def c8_of(iid: str) -> str:
        return next((w for cid, w, s in summary["by_item"].get(iid, []) if cid == "c8"), "not used")

    c8_sugg = [r["item_id"] for r in covered if c8_of(r["item_id"]) == "activated as suggested"]
    c8_his = [r["item_id"] for r in covered if c8_of(r["item_id"]) == "edited"]
    c8_none = [r["item_id"] for r in covered if c8_of(r["item_id"]) in ("deleted", "not used")]
    L.append(f"- Question-specific criteria (c1 to c5, c7, p3): {q_edits} edited, {q_dels} deleted, the rest kept.")
    L.append(f"- c8: activated as suggested in {len(c8_sugg)} questions; with the physician's or the confirmed author's wording in "
             f"{len(c8_his)}" + (f" ({', '.join(c8_his)})" if c8_his else "") + f"; not used in {len(c8_none)}"
             + (f" ({', '.join(c8_none)})" if c8_none else "") + ".")
    L.append("- Other changes by question:")
    others = {}
    for r in covered:
        ch = [(cid, w, s) for cid, w, s in summary["by_item"].get(r["item_id"], []) if cid not in TEMPLATE_IDS and cid != "c8"]
        if ch:
            others[r["item_id"]] = ch
            L.append(f"  - {r['item_id']}: " + "; ".join(f"{cid} {w} ({s})" for cid, w, s in ch)
                     + f"; {r['positive_points']} positive points.")
    unchanged = [r["item_id"] for r in covered if r["item_id"] not in others]
    if unchanged:
        L.append(f"- No change apart from c8 and the general criteria: {', '.join(unchanged)}.")
    if summary["pending"]:
        L.append("- Open (draft wording kept until resolved): " + "; ".join(f"{i}: {', '.join(p)}" for i, p in summary["pending"]) + ".")
    return "\n".join(L) + "\n"


# ----------------------------------------------------------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------------------------------------------------------
def cmd_extract(a) -> None:
    out_dir = Path(a.out_dir)
    decisions, resolutions = extract(Path(a.returned), Path(a.sent), a.part, Path(a.rubrics),
                                     Path(a.sample) if a.sample else None)
    res_path = out_dir / f"resolutions_part{a.part}.json"
    old = load_json(res_path) if res_path.exists() else None
    resolutions, merge_notes = merge_resolutions(resolutions, old)
    write_json(out_dir / f"decisions_part{a.part}.json", decisions)
    write_json(res_path, resolutions)
    rep = report(decisions, resolutions)
    if merge_notes:
        rep += "\n## Worksheet merge notes\n\n" + "\n".join(f"- {n}" for n in merge_notes) + "\n"
    (out_dir / f"review_report_part{a.part}.md").write_text(rep, encoding="utf-8")
    n_open = sum(1 for e in resolutions["entries"].values() if is_open(e))
    print(f"read {a.returned}: {len(decisions['items'])} questions, {len(decisions['criteria'])} criteria; "
          f"{len(decisions['problems'])} problems; {len(resolutions['entries'])} worksheet entries ({n_open} open)")
    print(f"wrote {out_dir}/decisions_part{a.part}.json, review_report_part{a.part}.md, resolutions_part{a.part}.json")


def cmd_pending(a) -> None:
    res = load_json(a.resolutions)
    open_entries = {k: e for k, e in res["entries"].items() if is_open(e)}
    if not open_entries:
        print("nothing open")
        return
    groups = defaultdict(list)
    for k, e in open_entries.items():
        groups[e["kind"]].append((k, e))
    titles = {"comment_edit": "Author wording to confirm (yes/no)", "author_proposal": "Author's proposal to confirm (yes/no)", "unsure": "His questions to answer",
              "missing": "Decisions left empty", "invalid": "Not a valid choice", "edit_without_text": "Edit without wording",
              "fixed_cell_edit": "Text typed over a criterion (author decides)", "general_edit_without_slot":
              "General edit without the PICO placeholder (author decides)"}
    for kind, rows in groups.items():
        print(f"\n{titles.get(kind, kind)}:")
        for k, e in rows:
            print(f"  {k}")
            for label, field in (("his text", "physician_text"), ("typed over the criterion", "fixed_cell_text"),
                                 ("author wording", "author_wording"), ("draft", "draft")):
                if e.get(field):
                    print(f"    {label}: {flat(e[field])[:400]}")
            if kind == "comment_edit" and not e["author_wording"]:
                print("    [author wording still to be drafted]")


def cmd_apply(a) -> None:
    base = load_json(a.rubrics)
    decision_files = [load_json(p) for p in a.decisions]
    resolutions = {}
    for p in a.resolutions or []:
        resolutions.update(load_json(p)["entries"])
    out, summary = apply(base, decision_files, resolutions, a.freeze, Path(a.items))
    out_path = Path(a.out)
    write_json(out_path, out)
    print(f"wrote {out_path} (sha256 {sha256_file(out_path)}): {len(summary['by_item'])} questions "
          f"{'frozen as v1.0' if a.freeze else 'as v1.0-candidate'}, {len(out) - len(summary['by_item'])} unchanged")
    if summary["pending"]:
        print("  open: " + "; ".join(f"{i}: {', '.join(p)}" for i, p in summary["pending"]))
    for w in summary["warnings"]:
        print(f"  warning: {w}")
    if a.changelog_out:
        Path(a.changelog_out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.changelog_out).write_text(changelog_section(out, summary, decision_files, a.freeze, out_path), encoding="utf-8")
        print(f"wrote {a.changelog_out} (paste into data/rubric_changelog.md at the freeze)")


def main() -> None:
    ap = argparse.ArgumentParser(description="Import the physician's rubric review and build rubrics v1.0.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("extract")
    e.add_argument("--returned", required=True)
    e.add_argument("--sent", required=True)
    e.add_argument("--part", type=int, required=True)
    e.add_argument("--out-dir", required=True)
    e.add_argument("--rubrics", default=str(ROOT / "data" / "rubrics_draft0.json"))
    e.add_argument("--sample", default=str(ROOT / "data" / "physician_sample.json"))
    p = sub.add_parser("pending")
    p.add_argument("--resolutions", required=True)
    ap_ = sub.add_parser("apply")
    ap_.add_argument("--decisions", required=True, action="append")
    ap_.add_argument("--resolutions", action="append")
    ap_.add_argument("--rubrics", default=str(ROOT / "data" / "rubrics_draft0.json"))
    ap_.add_argument("--items", default=str(ROOT / "data" / "items.json"))
    ap_.add_argument("--out", required=True)
    ap_.add_argument("--changelog-out")
    ap_.add_argument("--freeze", action="store_true")
    a = ap.parse_args()
    {"extract": cmd_extract, "pending": cmd_pending, "apply": cmd_apply}[a.cmd](a)


if __name__ == "__main__":
    main()
