"""Rubric-only predictability check (Part 3.4.4 of the playbook).

The judge sees each active criterion of each rubric with an EMPTY answer and no retrieved identifiers. Every positive
criterion must come back "not met" and every penalty "not met" (an empty answer cites nothing and refuses nothing). A
criterion marked "met" on an empty answer either leaks the answer or is worded so that it is vacuously satisfied; the fix
belongs in the wording rules of bench/make_rubrics.py for that criterion type, never in one item's text.

Usage (repo root, Ollama running):
  python bench/check_rubric_predictability.py                                  # all items, judge gemma4:31b-mlx
  python bench/check_rubric_predictability.py --items eab_010,eab_020 --report /path/subset.md --raw /path/subset.jsonl
  python bench/check_rubric_predictability.py --rubric data/rubrics_v1.0.json --items <the changed items> --report <path> --raw <path>
Options: --model (default gemma4:31b-mlx; fallback qwen3.8:27b-mlx-bf16), --num-predict (output cap per call, default 300),
--rubric (a rubrics file replacing the embedded rubrics of the items it holds), --list (show what would be judged; no call).

The judge prompt is the GRADER_TEMPLATE of bench/evidence_bench.py (the Part 3.5.2 template, versioned there): one criterion
per call, strict boolean JSON, up to three attempts to obtain a parseable boolean. Calls go to Ollama's local HTTP API (POST /api/chat, stream false, thinking off, JSON output
format, num_ctx 16384, temperature 0). Items run sequentially. Every call is appended to logs/rubric_check/raw.jsonl
(logs/ is git-ignored) and the report goes to data/rubric_predictability_check.md.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ITEMS = ROOT / "data" / "items.json"
REPORT = ROOT / "data" / "rubric_predictability_check.md"
RAW = ROOT / "logs" / "rubric_check" / "raw.jsonl"
OLLAMA = "http://localhost:11434"
DEFAULT_MODEL = "gemma4:31b-mlx"
MAX_ATTEMPTS = 3

# The judge prompt is imported from bench/evidence_bench.py so that this check and the scorer can never drift apart;
# the version string is written into the report.
sys.path.insert(0, str(ROOT))
from bench.evidence_bench import GRADER_TEMPLATE, JUDGE_PROMPT_VERSION  # noqa: E402


def ollama_chat(model: str, prompt: str, num_predict: int, think: bool | None = False, timeout: int = 600) -> dict:
    body = {"model": model, "messages": [{"role": "user", "content": prompt}], "stream": False, "format": "json",
            "options": {"num_ctx": 16384, "temperature": 0, "num_predict": num_predict}}
    if think is not None:
        body["think"] = think
    req = urllib.request.Request(f"{OLLAMA}/api/chat", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def parse_json(text: str) -> dict:
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)  # tolerate prose around the object
        if not m:
            raise
        return json.loads(m.group(0))


def to_bool(value) -> bool | None:
    if value in (True, False):
        return value
    if isinstance(value, str):
        return {"true": True, "false": False}.get(value.strip().lower())
    return None


class Judge:
    def __init__(self, model: str, num_predict: int, raw_path: Path):
        self.model, self.num_predict = model, num_predict
        self.think: bool | None = False
        raw_path.parent.mkdir(parents=True, exist_ok=True)
        self.raw = raw_path.open("a", encoding="utf-8")
        self.calls = 0

    def one(self, item: dict, criterion: dict) -> tuple[bool | None, str]:
        prompt = GRADER_TEMPLATE.format(question=item["question"], answer="", retrieved="none", points=criterion["points"],
                                        criterion=criterion["criterion"])
        explanation = "unparseable grader output"
        for attempt in range(1, MAX_ATTEMPTS + 1):
            t0 = time.perf_counter()
            record = {"ts": datetime.now().isoformat(timespec="seconds"), "item_id": item["id"], "criterion_id": criterion["id"],
                      "points": criterion["points"], "attempt": attempt, "model": self.model, "prompt": prompt}
            try:
                d = ollama_chat(self.model, prompt, self.num_predict, self.think)
            except urllib.error.HTTPError as e:
                detail = e.read().decode(errors="replace")[:300]
                if self.think is not None and "think" in detail.lower():  # model without a thinking switch
                    self.think = None
                    continue
                record.update({"error": f"HTTP {e.code}: {detail}", "elapsed_s": round(time.perf_counter() - t0, 2)})
                self._log(record)
                if e.code == 404:
                    sys.exit(f"model {self.model!r} not found in Ollama: pull it or pass --model (fallback qwen3.8:27b-mlx-bf16)")
                continue
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                record.update({"error": f"{type(e).__name__}: {e}", "elapsed_s": round(time.perf_counter() - t0, 2)})
                self._log(record)
                continue
            content = d.get("message", {}).get("content", "")
            met, parsed = None, None
            try:
                parsed = parse_json(content)
                met = to_bool(parsed.get("criteria_met")) if isinstance(parsed, dict) else None
            except json.JSONDecodeError:
                pass
            if met is not None:
                explanation = str(parsed.get("explanation", ""))
            record.update({"response": content, "met": met, "explanation": explanation if met is not None else None,
                           "elapsed_s": round(time.perf_counter() - t0, 2), "prompt_eval_count": d.get("prompt_eval_count"),
                           "eval_count": d.get("eval_count"), "done_reason": d.get("done_reason")})
            self._log(record)
            if met is not None:
                return met, explanation
        return None, explanation

    def _log(self, record: dict) -> None:
        self.calls += 1
        self.raw.write(json.dumps(record, ensure_ascii=False) + "\n")
        self.raw.flush()


def fmt_seconds(s: float) -> str:
    m, sec = divmod(int(round(s)), 60)
    return f"{m} min {sec} s" if m else f"{sec} s"


def main() -> None:
    ap = argparse.ArgumentParser(description="Rubric-only predictability check: judge every active criterion against an empty answer.")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--items", help="comma-separated item ids (default: all)")
    ap.add_argument("--num-predict", type=int, default=300, help="output token cap per judge call")
    ap.add_argument("--report", type=Path, default=REPORT)
    ap.add_argument("--raw", type=Path, default=RAW)
    ap.add_argument("--rubric", type=Path, help="rubrics file (e.g. data/rubrics_v1.0.json) that replaces the rubrics embedded in "
                                                "items.json for the items it holds")
    ap.add_argument("--list", action="store_true", help="print the items and active criteria that would be judged; no judge call")
    args = ap.parse_args()

    items = json.loads(ITEMS.read_text())
    if args.rubric:
        data = json.loads(args.rubric.read_text(encoding="utf-8"))
        rubrics = ({k: v for k, v in data.items() if isinstance(v, list)} if isinstance(data, dict)
                   else {r["item_id"]: r["criteria"] for r in data if isinstance(r, dict) and "item_id" in r})
        for it in items:
            if it["id"] in rubrics:
                it["rubric"] = rubrics[it["id"]]
    if args.items:
        wanted = set(args.items.split(","))
        items = [it for it in items if it["id"] in wanted]
        missing = wanted - {it["id"] for it in items}
        if missing:
            sys.exit(f"unknown items: {sorted(missing)}")
    if any(not it.get("rubric") for it in items):
        sys.exit("some items have no rubric: run bench/make_rubrics.py first")
    if args.list:
        n = 0
        for it in items:
            active = [c["id"] for c in it["rubric"] if c.get("active")]
            n += len(active)
            print(f"{it['id']}: {len(active)} active ({', '.join(active)})")
        print(f"{len(items)} items, {n} criteria, rubrics from {args.rubric or ITEMS.name}; no judge call made")
        return

    judge = Judge(args.model, args.num_predict, args.raw)
    started = datetime.now()
    t_start = time.perf_counter()
    results = []  # (item_id, criterion, met, explanation)
    for it in items:
        active = [c for c in it["rubric"] if c.get("active")]
        hits = []
        for c in active:
            met, explanation = judge.one(it, c)
            results.append((it["id"], c, met, explanation))
            if met is not False:
                hits.append(f"{c['id']}={'MET' if met else 'unparseable'}")
        print(f"{it['id']}: {len(active)} criteria judged, {len(hits)} not clean" + (f" ({', '.join(hits)})" if hits else ""), flush=True)
    wall = time.perf_counter() - t_start

    n_crit = len(results)
    failures = [r for r in results if r[2] is True]
    unparseable = [r for r in results if r[2] is None]
    clean = not failures and not unparseable
    print(f"\n{'PASS' if clean else 'FAIL'}: {len(failures)} of {n_crit} criteria marked met on an empty answer, "
          f"{len(unparseable)} unparseable, {judge.calls} judge calls, wall time {fmt_seconds(wall)}")

    lines = ["# Rubric-only predictability check (Part 3.4.4)", "",
             f"Run started {started.isoformat(timespec='seconds')}; judge `{args.model}` through Ollama's local API "
             f"(thinking off, JSON output format, temperature 0, num_ctx 16384, output cap {args.num_predict} tokens); "
             f"judge prompt: {JUDGE_PROMPT_VERSION} with an empty answer and no retrieved identifiers; items run sequentially; "
             f"rubrics from `{args.rubric.name if args.rubric else 'data/items.json'}`.", "",
             f"Rule: every positive criterion must come back \"not met\" and every penalty \"not met\" on an empty answer.", "",
             f"- Items: {len(items)}" + (f" (subset: {args.items})" if args.items else ""),
             f"- Active criteria judged: {n_crit}",
             f"- Judge calls (including retries): {judge.calls}",
             f"- Wall time: {fmt_seconds(wall)} ({wall / max(1, judge.calls):.1f} s per call)",
             f"- Criteria marked \"met\": {len(failures)}",
             f"- Criteria unparseable after {MAX_ATTEMPTS} attempts: {len(unparseable)}",
             f"- Result: **{'PASS' if clean else 'FAIL'}**", "",
             "## Failures", ""]
    if failures or unparseable:
        lines += ["| Item | Criterion | Points | Judge output |", "|---|---|---|---|"]
        for iid, c, met, expl in failures + unparseable:
            text = c["criterion"].replace("|", "/")
            out = (expl if met is True else "unparseable").replace("|", "/").replace("\n", " ")
            lines.append(f"| {iid} | {c['id']}: {text} | {c['points']:+d} | {out} |")
    else:
        lines.append("None: every criterion came back \"not met\" on the empty answer.")
    lines += ["", "## Per-item totals", "", "| Item | Criteria judged | Met | Unparseable |", "|---|---|---|---|"]
    for it in items:
        rs = [r for r in results if r[0] == it["id"]]
        lines.append(f"| {it['id']} | {len(rs)} | {sum(r[2] is True for r in rs)} | {sum(r[2] is None for r in rs)} |")
    lines += ["", f"Raw calls: `{args.raw.relative_to(ROOT) if args.raw.is_relative_to(ROOT) else args.raw}` (one JSON line per call: "
              "prompt, response, parsed verdict, timing)."]
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text("\n".join(lines) + "\n")
    print(f"report: {args.report}")
    sys.exit(0 if clean else 1)


if __name__ == "__main__":
    main()
