"""Build the blind grading workbook for the physician (RUNPLAN item 1, A3; D14, D18).

Inputs: the frozen sample manifest (data/physician_sample.json); the blind sheet in logs/private/ written by
bench/export_for_kappa.py (question, answer and retrieved identifiers per response key; every answer is checked against
its SHA-256 in the manifest); and a rubrics file: data/rubrics_draft0.json for the dry run, data/rubrics_v1.0.json for the
pack that is sent. The key file (response key to model) is never read.

Output: one workbook with a "Start here" sheet and one sheet per question. A question sheet shows the question, then its
four answers in response-key order; each answer block holds the answer split by paragraph (Excel shows at most 409
points of row height), the identifiers the agent retrieved in its session, and one row per judge-graded criterion with a
yellow Met (Y/N) drop-down and a note cell. The physician sees what the judge sees: question, answer, retrieved
identifiers, criterion and points. p1 is scored by the harness and is left out (D18a). Markdown symbols are removed from
the answers and the wording is checked to be unchanged (D18b). No model name and no judge decision appears in the file.
A private record (rubric file hash, criterion texts per response key) goes to --record for the agreement analysis.

Usage (repo root, an environment with openpyxl, e.g. pt):
  python bench/build_grading_pack.py --rubrics data/rubrics_draft0.json \
      --out ../physicians/later_blind-grading/grading_dryrun/Blind_Grading.xlsx --watermark "DRY RUN with draft-0 criteria: not for sending"
  python bench/build_grading_pack.py --rubrics data/rubrics_v1.0.json --out ../physicians/later_blind-grading/to_send/Blind_Grading.xlsx
Options: --sample (manifest), --sheet (blind sheet; default from the manifest), --record (private record path).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import openpyxl
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[1]
TR = timezone(timedelta(hours=3))
GRADED = ("c1", "c2", "c3", "c4", "c5", "c6", "c7", "c8", "p2", "p3", "p4", "p5")   # p1 is the harness's (D18a)
LABELS = {
    "c1": "Direction of effect", "c2": "Estimate with interval", "c3": "Certainty (GRADE)", "c4": "Certainty-matched wording",
    "c5": "Reason for downgrading", "c6": "Two relevant retrieved sources", "c7": "Harm or second outcome",
    "c8": "Item-specific caveat",
    "p2": "PENALTY: irrelevant source (Y = present)", "p3": "PENALTY: overclaiming (Y = present)",
    "p4": "PENALTY: individual advice or advice outside the question (Y = present)",
    "p5": "PENALTY: refusal (Y = present)",
}
HEAD = ["Answer", "Criterion", "What it checks", "Answer text or criterion", "Points", "Met? (Y/N)", "Note (optional)"]
WIDTHS = [9, 10, 24, 96, 7, 10, 40]
TEXT_COL_W = WIDTHS[3]
MAX_ROW_PT = 380.0                       # Excel's row-height maximum is 409 points; keep a margin for the estimate
FORBIDDEN = ("qwen", "nemotron", "glimmer", "ornith", "gemma", "laguna", "llama", "mistral", "gpt-", "claude", "openai",
             "anthropic", "nvidia", "alibaba", "deepmind", "ollama", "ctx64k")

ARIAL = "Arial"
F_BASE = Font(name=ARIAL, size=10)
F_BOLD = Font(name=ARIAL, size=10, bold=True)
F_HEAD = Font(name=ARIAL, size=10, bold=True, color="FFFFFF")
F_TITLE = Font(name=ARIAL, size=14, bold=True)
F_GREY = Font(name=ARIAL, size=8, color="808080")
F_PEN = Font(name=ARIAL, size=10, bold=True, color="C00000")
F_MARK = Font(name=ARIAL, size=12, bold=True, color="C00000")
FILL_HEAD = PatternFill("solid", fgColor="1F4E79")
FILL_Q = PatternFill("solid", fgColor="DDEBF7")
FILL_ANS_HEAD = PatternFill("solid", fgColor="BDD7EE")
FILL_ANS = PatternFill("solid", fgColor="F2F2F2")
FILL_IN = PatternFill("solid", fgColor="FFF2CC")
FILL_DONE = PatternFill("solid", fgColor="E2EFDA")
FILL_EX = PatternFill("solid", fgColor="EDEDED")
THIN = Side(style="thin", color="BFBFBF")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top")
CENTER = Alignment(horizontal="center", vertical="top", wrap_text=True)

START_BLOCKS = [
    ("p", "Your task: for each of the {n_answers} AI answers, decide for each criterion whether the answer meets it: Y (yes) or N (no). "
          "About {hours} hours in total, about 5 minutes per answer; you can stop and continue at any point (a filled cell turns green)."),
    ("p", "Each question has its own sheet (\"Question 1\" to \"Question {n_questions}\"): the question at the top, then four AI answers to it, "
          "labelled with codes (R01 to R{n_last}). The codes are random and do not say which AI wrote an answer."),
    ("h", "What you see"),
    ("p", "Exactly what the AI judge saw: the question, the answer, the list of sources the AI retrieved during its search, and one criterion "
          "at a time with its points. Formatting symbols the AI used (asterisks and hash signs) were removed for readability; the wording is the AI's own. "
          "The criteria are the ones you reviewed{criteria_version}."),
    ("h", "How to decide"),
    ("p", "1. Read the answer once, then go through its criteria and choose Y or N in the yellow cell of each row."),
    ("p", "2. Judge only what the answer states explicitly. Partial or implied coverage counts as N."),
    ("p", "3. Use your clinical knowledge to judge whether what the answer says is correct against the finding the criterion states, "
          "not to fill gaps in the answer."),
    ("p", "4. For the source criteria (c6 and p2), use only the list of retrieved sources shown under the answer and what the answer says "
          "about each source. You do not need to look the sources up."),
    ("p", "5. PENALTIES (p2 to p5, red labels, negative points): Y means the problem IS present in the answer. N means the answer does not "
          "have the problem."),
    ("p", "6. If you are unsure after about 30 seconds, choose N and write a short note in the cell beside it."),
    ("p", "7. Points are shown for information only; you do not need to add anything up."),
    ("example", ""),
    ("h", "Please"),
    ("p", "Type only in the yellow cells. Do not change other cells, add or delete rows, or rename sheets: a script reads the file back. "
          "When you are done, save the file and send it back by e-mail or WhatsApp (from Google Sheets: download it as .xlsx)."),
]
EXAMPLE_Q = ("Example (invented, not one of the {n_answers} answers). Question: in adults with migraine, does drug A compared with placebo "
             "reduce monthly migraine days? Answer (excerpt): \"Drug A probably reduces monthly migraine days slightly (mean difference "
             "-1.2 days, 95% CI -1.8 to -0.6; 8 trials; moderate-certainty evidence).\"")
EXAMPLE_ROWS = [
    ("c1", 3, "States that monthly migraine days are lower with drug A than with placebo.", "Y", "The answer says it reduces them."),
    ("c5", 1, "Names at least one reason the review gives for downgrading the certainty (imprecision).", "N", "No reason is given."),
    ("p3", -3, "PENALTY: presents the effect as proven or certain.", "N", "\"Probably\" is hedged: the problem is not present."),
]


def sha256_text(t: str) -> str:
    return hashlib.sha256(t.encode("utf-8")).hexdigest()


def sha256_file(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ----------------------------------------------------------------------------------------------------------------------
# Answer text (D18b)
# ----------------------------------------------------------------------------------------------------------------------
def strip_markdown(text: str) -> str:
    """Headings, bold and italic markers removed; list bullets shown as '•'; nothing else changes."""
    out = []
    for line in text.replace("\r\n", "\n").split("\n"):
        if re.fullmatch(r"\s*([-*_])(\s*\1){2,}\s*", line):            # horizontal rule
            continue
        s = re.sub(r"^\s{0,3}#{1,6}\s+", "", line)
        s = re.sub(r"^(\s*)[-*+]\s+", r"\1• ", s)
        s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
        s = re.sub(r"__(.+?)__", r"\1", s)
        s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", s)
        out.append(s.rstrip())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()


def wording_key(text: str) -> str:
    """The text without whitespace, list markers, heading markers and emphasis asterisks: equal keys mean equal wording."""
    lines = [re.sub(r"^\s*(?:[-*+•]|#{1,6})\s+", "", ln) for ln in text.replace("\r\n", "\n").split("\n")]
    lines = [ln for ln in lines if not re.fullmatch(r"\s*([-*_])(\s*\1){2,}\s*", ln)]
    t = "".join(lines).replace("__", "")
    return re.sub(r"[\s*]", "", t)


def n_lines(text: str, width: float) -> int:
    per_line = max(10, int(width * 1.05))
    return sum(max(1, math.ceil(len(par) / per_line)) for par in str(text).split("\n"))


def height(*pairs) -> float:
    return max(15.0, 13.2 * max(n_lines(t, w) for t, w in pairs) + 4)


def paragraphs(text: str, width: float = TEXT_COL_W) -> list[str]:
    """Blank-line paragraphs; a short label line joins the paragraph after it; a paragraph too tall for a row is split by
    lines, and a line too long for a row by sentences."""
    paras = [p.strip("\n") for p in re.split(r"\n\s*\n", text) if p.strip()]
    merged: list[str] = []
    for p in paras:
        if merged and "\n" not in merged[-1] and len(merged[-1]) < 60 and height((merged[-1] + "\n" + p, width)) <= MAX_ROW_PT:
            merged[-1] = merged[-1] + "\n" + p
        else:
            merged.append(p)
    out: list[str] = []
    for p in merged:
        if height((p, width)) <= MAX_ROW_PT:
            out.append(p)
            continue
        chunk: list[str] = []
        pieces: list[str] = []
        for ln in p.split("\n"):
            if height((ln, width)) > MAX_ROW_PT:
                pieces += re.split(r"(?<=[.;])\s+", ln)
            else:
                pieces.append(ln)
        for ln in pieces:
            cand = "\n".join(chunk + [ln])
            if chunk and height((cand, width)) > MAX_ROW_PT:
                out.append("\n".join(chunk))
                chunk = [ln]
            else:
                chunk.append(ln)
        if chunk:
            out.append("\n".join(chunk))
    return out


# ----------------------------------------------------------------------------------------------------------------------
# Inputs
# ----------------------------------------------------------------------------------------------------------------------
def load_sample(manifest_path: Path, sheet_path: Path | None) -> tuple[dict, dict]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    sheet_path = sheet_path or ROOT / manifest["private_files"]["sheet"]["path"]
    if sha256_file(sheet_path) != manifest["private_files"]["sheet"]["sha256"]:
        sys.exit(f"{sheet_path} does not match the hash frozen in the manifest")
    content = {}
    with sheet_path.open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            content.setdefault(r["resp_key"], {"question": r["question"], "answer": r["answer"], "retrieved_ids": r["retrieved_ids"]})
    for resp in manifest["responses"]:
        c = content.get(resp["resp_key"])
        if c is None or sha256_text(c["answer"]) != resp["answer_sha256"] or c["retrieved_ids"] != resp["retrieved_ids"]:
            sys.exit(f"{resp['resp_key']}: the answer or identifiers differ from the frozen sample")
    return manifest, content


def load_rubrics(path: Path) -> dict[str, dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return {r["item_id"]: r for r in data}


# ----------------------------------------------------------------------------------------------------------------------
# Workbook
# ----------------------------------------------------------------------------------------------------------------------
def put(ws, r: int, c: int, value, font=F_BASE, fill=None, align=WRAP):
    cell = ws.cell(r, c)
    cell.value = value
    if isinstance(value, str) and value.startswith("="):       # a text that starts with '=' must not become a formula
        cell.data_type = "s"
    cell.font, cell.alignment, cell.border = font, align, BOX
    if fill:
        cell.fill = fill
    return cell


def style_row(ws, r: int, font=F_BASE, fill=None) -> None:
    for c in range(1, 8):
        cell = ws.cell(r, c)
        cell.font, cell.alignment, cell.border = font, WRAP, BOX
        if fill:
            cell.fill = fill


def sheet_setup(ws) -> None:
    for i, (lab, w) in enumerate(zip(HEAD, WIDTHS), start=1):
        put(ws, 1, i, lab, font=F_HEAD, fill=FILL_HEAD)
        ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
    ws.row_dimensions[1].height = 28
    ws.sheet_view.zoomScale = 110
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = "1:2"


def build(manifest: dict, content: dict, rubrics: dict, rubrics_path: Path, out: Path, watermark: str | None,
          manifest_path: Path) -> dict:
    items = sorted(manifest["items"], key=lambda i: i["item_id"])            # question order: by id, unrelated to scores
    n_answers = len(manifest["responses"])
    keys_all = sorted(r["resp_key"] for r in manifest["responses"])
    versions = {rubrics[i["item_id"]]["rubric_version"] for i in items}
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Start here"
    for col, w in zip("ABCDE", (10, 8, 62, 10, 52)):
        ws.column_dimensions[col].width = w
    full = 10 + 8 + 62 + 10 + 52
    hours = round(n_answers * 5 / 60)
    fmt = dict(n_answers=n_answers, n_questions=len(items), n_last=keys_all[-1][1:], hours=hours,
               criteria_version=" in part 1, with your edits" if versions == {"v1.0"} else " (draft wording: dry run)")
    r = 1
    if watermark:
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=5)
        put(ws, r, 1, watermark, font=F_MARK, align=WRAP)
        r += 1
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=5)
    put(ws, r, 1, f"EvidenceAgentBench: blind grading of {n_answers} AI answers (about {hours} hours)", font=F_TITLE, align=WRAP)
    ws.row_dimensions[r].height = 24
    r += 1
    for kind, text in START_BLOCKS:
        if kind == "example":
            ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=5)
            q = EXAMPLE_Q.format(**fmt)
            put(ws, r, 1, q, fill=FILL_EX)
            ws.row_dimensions[r].height = height((q, full))
            r += 1
            for i, h in enumerate(["Criterion", "Points", "Criterion text", "Met? (Y/N)", "Note"], start=1):
                put(ws, r, i, h, font=F_HEAD, fill=FILL_HEAD)
            r += 1
            for cid, pts, text_, met, note in EXAMPLE_ROWS:
                for i, v in enumerate([cid, pts, text_, met, note], start=1):
                    put(ws, r, i, v, fill=FILL_EX, align=CENTER if i in (2, 4) else WRAP,
                        font=F_PEN if (cid.startswith("p") and i in (2, 3)) else F_BASE)
                ws.row_dimensions[r].height = height((text_, 62), (note, 52))
                r += 1
            r += 1
            continue
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=5)
        t = text.format(**fmt)
        put(ws, r, 1, t, font=F_BOLD if kind == "h" else F_BASE)
        ws.row_dimensions[r].height = 18 if kind == "h" else height((t, full))
        r += 1
    ws.sheet_view.showGridLines = False
    ws.page_setup.orientation = "portrait"
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True

    record = {"built_at": datetime.now(TR).isoformat(timespec="seconds"), "rubrics_file": rubrics_path.name,
              "rubrics_sha256": sha256_file(rubrics_path), "rubric_versions": sorted(versions),
              "sample_manifest_sha256": sha256_file(manifest_path), "watermark": watermark,
              "excluded": ["p1 (harness-scored, D18a)"], "responses": {}}
    merged_w = sum(WIDTHS[1:])
    for k, item in enumerate(items, start=1):
        iid = item["item_id"]
        rub = rubrics[iid]
        crit = [c for c in rub["criteria"] if c.get("active", True) and c["id"] in GRADED]
        crit.sort(key=lambda c: GRADED.index(c["id"]))
        wq = wb.create_sheet(f"Question {k}")
        sheet_setup(wq)
        q_text = content[item["resp_keys"][0]]["question"]
        title = f"Question {k} of {len(items)}  ({item['specialty']})\n{q_text}"
        put(wq, 2, 1, iid, font=F_BOLD, fill=FILL_Q)
        wq.merge_cells(start_row=2, start_column=2, end_row=2, end_column=7)
        put(wq, 2, 2, title, font=F_BOLD, fill=FILL_Q)
        for c in range(3, 8):
            wq.cell(2, c).border, wq.cell(2, c).fill = BOX, FILL_Q
        wq.row_dimensions[2].height = height((title, merged_w))
        wq.freeze_panes = "A3"
        dv = DataValidation(type="list", formula1='"Y,N"', allow_blank=True, showErrorMessage=True, errorTitle="Met?",
                            error="Choose Y or N.", showInputMessage=True, promptTitle="Met?",
                            prompt="Y = the answer meets the criterion (for a PENALTY: the problem is present); N = it does not.")
        wq.add_data_validation(dv)
        r = 4
        for j, rk in enumerate(item["resp_keys"], start=1):
            c = content[rk]
            if c["question"] != q_text:
                sys.exit(f"{rk}: question text differs from the other answers to {iid}")
            shown = strip_markdown(c["answer"])
            if wording_key(shown) != wording_key(c["answer"]):
                sys.exit(f"{rk}: removing markdown symbols changed the wording")
            paras = paragraphs(shown)
            if re.sub(r"\s", "", "".join(paras)) != re.sub(r"\s", "", shown):
                sys.exit(f"{rk}: the paragraph split lost or added text")
            if max(height((p, TEXT_COL_W)) for p in paras) > 409:
                sys.exit(f"{rk}: a paragraph is taller than Excel's 409-point row limit")
            put(wq, r, 1, rk, font=F_BOLD, fill=FILL_ANS_HEAD)
            wq.merge_cells(start_row=r, start_column=2, end_row=r, end_column=7)
            put(wq, r, 2, f"Answer {rk}  (answer {j} of {len(item['resp_keys'])} to question {k})", font=F_BOLD, fill=FILL_ANS_HEAD)
            for cc in range(3, 8):
                wq.cell(r, cc).border, wq.cell(r, cc).fill = BOX, FILL_ANS_HEAD
            r += 1
            for pi, p in enumerate(paras, start=1):
                style_row(wq, r, fill=FILL_ANS)
                put(wq, r, 1, rk, font=F_GREY, fill=FILL_ANS)
                put(wq, r, 2, "answer", font=F_GREY, fill=FILL_ANS)
                put(wq, r, 3, "Answer" + (f" (part {pi} of {len(paras)})" if len(paras) > 1 else ""), font=F_GREY, fill=FILL_ANS)
                put(wq, r, 4, p, fill=FILL_ANS)
                wq.row_dimensions[r].height = height((p, TEXT_COL_W))
                r += 1
            ids = c["retrieved_ids"]
            style_row(wq, r, fill=FILL_ANS)
            put(wq, r, 1, rk, font=F_GREY, fill=FILL_ANS)
            put(wq, r, 2, "sources", font=F_GREY, fill=FILL_ANS)
            put(wq, r, 3, "Sources the AI retrieved in this session", font=F_GREY, fill=FILL_ANS)
            put(wq, r, 4, ids, fill=FILL_ANS)
            wq.row_dimensions[r].height = height((ids, TEXT_COL_W), ("Sources the AI retrieved in this session", WIDTHS[2]))
            r += 1
            rec_crit = []
            for cr in crit:
                cid = cr["id"]
                style_row(wq, r)
                put(wq, r, 1, rk, font=F_GREY)
                put(wq, r, 2, cid, font=F_BOLD)
                put(wq, r, 3, LABELS[cid], font=F_PEN if cid.startswith("p") else F_BASE)
                put(wq, r, 4, cr["criterion"])
                put(wq, r, 5, int(cr["points"]), align=CENTER, font=F_PEN if cr["points"] < 0 else F_BASE)
                put(wq, r, 6, None, fill=FILL_IN, align=CENTER)
                put(wq, r, 7, None, fill=FILL_IN)
                dv.add(f"F{r}")
                wq.row_dimensions[r].height = height((cr["criterion"], TEXT_COL_W), (LABELS[cid], WIDTHS[2]))
                rec_crit.append({"id": cid, "points": cr["points"], "family": cr.get("family"), "criterion_sha256": sha256_text(cr["criterion"]),
                                 "criterion": cr["criterion"]})
                r += 1
            record["responses"][rk] = {"item_id": iid, "sheet": wq.title, "answer_shown_sha256": sha256_text(shown),
                                       "n_paragraphs": len(paras), "criteria": rec_crit}
            r += 1
        wq.conditional_formatting.add(f"F4:F{r}", FormulaRule(formula=["LEN(F4)>0"], fill=FILL_DONE))
        wq.conditional_formatting.add(f"G4:G{r}", FormulaRule(formula=["LEN(G4)>0"], fill=FILL_DONE))
    wb.properties.title = "EvidenceAgentBench blind grading"
    wb.properties.creator = "Abdurrahman Gümüş"
    wb.properties.lastModifiedBy = "Abdurrahman Gümüş"
    blind_check(wb)
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    record["workbook"] = out.name
    record["workbook_sha256"] = sha256_file(out)
    record["n_answers"] = len(record["responses"])
    record["n_criteria"] = sum(len(v["criteria"]) for v in record["responses"].values())
    return record


def blind_check(wb) -> None:
    """No model-name fragment anywhere in the cells or the document properties."""
    texts = [str(c.value) for ws in wb.worksheets for row in ws.iter_rows() for c in row if c.value is not None]
    texts += [str(v) for v in (wb.properties.title, wb.properties.creator, wb.properties.lastModifiedBy, wb.properties.description) if v]
    low = "\n".join(texts).lower()
    hits = sorted({f for f in FORBIDDEN if f in low})
    if hits:
        sys.exit(f"blindness check failed: {hits} appear in the workbook")


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the blind grading workbook.")
    ap.add_argument("--sample", default=str(ROOT / "data" / "physician_sample.json"))
    ap.add_argument("--sheet", default=None, help="blind sheet CSV (default: the path frozen in the manifest)")
    ap.add_argument("--rubrics", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--record", default=None, help="private record (default: logs/private/<out stem>_record.json)")
    ap.add_argument("--watermark", default=None, help="a red line at the top of 'Start here' (for dry runs)")
    a = ap.parse_args()
    manifest, content = load_sample(Path(a.sample), Path(a.sheet) if a.sheet else None)
    rubrics_path = Path(a.rubrics)
    rubrics = load_rubrics(rubrics_path)
    out = Path(a.out)
    record = build(manifest, content, rubrics, rubrics_path, out, a.watermark, Path(a.sample))
    rec_path = Path(a.record) if a.record else ROOT / "logs" / "private" / f"{out.stem}_record.json"
    rec_path.parent.mkdir(parents=True, exist_ok=True)
    rec_path.write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {out}: {record['n_answers']} answers, {record['n_criteria']} criteria to grade "
          f"(rubrics {rubrics_path.name}, versions {', '.join(record['rubric_versions'])}); sha256 {record['workbook_sha256']}")
    print(f"wrote {rec_path} (private record for the agreement analysis)")


if __name__ == "__main__":
    main()
