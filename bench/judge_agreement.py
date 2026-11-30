"""Agreement between two judges on the same answers (item 5: the second local judge; D17).

Reads one or more decisions.jsonl files written by bench/rescore.py, where `original_met` is the decision of the judge of
record and `met` the decision of the second judge on the same (answer, criterion). p1 is scored by the harness, not by a
judge, and is left out. Reports percent agreement, Cohen's kappa, Gwet's AC1 and macro-F1 (the judge of record is the
reference for F1) overall, per family, per criterion and per agent, with cluster-bootstrap 95% intervals over reviews
(same functions, resamples and seed as bench/agreement.py), the direction of the disagreements, and each agent's mean
score on the judged criteria under each judge. Nothing here changes a score of record.

Usage (repo root; the pt environment, like bench/agreement.py, because that module needs openpyxl):
  python bench/judge_agreement.py --decisions logs/judge2-sample/decisions.jsonl logs/judge2-cleanroom/decisions.jsonl \
      --out results/judge_agreement
Options: --unanswered FILE drops rollouts with no submitted answer (two judges agree trivially on an empty answer);
--exclude-agent TEXT drops the answers of agents whose model name contains TEXT (use it when the second judge is
also an agent, so that it does not grade its own answers; its own-answer rows are still shown in a separate table);
--exclude-criteria ID [ID ...] leaves those criteria out of every statistic, for sensitivity analyses (say so when reporting).
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bench.agreement import bootstrap, metrics  # noqa: E402

STATS = ("agreement", "kappa", "ac1", "macro_f1")


def load(paths: list[str]) -> list[dict]:
    rows = []
    for p in paths:
        for line in Path(p).read_text().splitlines():
            if line.strip():
                rows.append(json.loads(line))
    return rows


def block(rows: list[dict], cluster_of: dict[str, str]) -> dict:
    pairs = [(bool(r["original_met"]), bool(r["met"])) for r in rows]
    clusters: dict[str, list] = defaultdict(list)
    for r, p in zip(rows, pairs):
        clusters[cluster_of.get(r["sample_id"], r["sample_id"])].append(p)
    m = metrics(pairs)
    m["ci"] = bootstrap(clusters) if len(clusters) > 1 else {}
    m["clusters"] = len(clusters)
    return m


def judged_score(rows: list[dict], key: str) -> float:
    """Mean over answers of clip((positive points met - penalty points)/positive points) on the judged criteria."""
    by_answer: dict[tuple, list[dict]] = defaultdict(list)
    for r in rows:
        by_answer[(r["log"], r["sample_id"], r["epoch"])].append(r)
    scores = []
    for rs in by_answer.values():
        total = sum(r["points"] for r in rs if r["points"] > 0)
        got = sum(r["points"] for r in rs if r["points"] > 0 and r[key]) + sum(r["points"] for r in rs if r["points"] < 0 and r[key])
        if total:
            scores.append(min(1.0, max(0.0, got / total)))
    return sum(scores) / len(scores) if scores else float("nan")


def fmt(m: dict, s: str) -> str:
    if m.get("n", 0) == 0 or m.get(s) is None or m[s] != m[s]:
        return "n/a"
    ci = m.get("ci", {}).get(s)
    return f"{m[s]:.3f}" + (f" [{ci['lo']:.3f}, {ci['hi']:.3f}]" if ci and ci["lo"] == ci["lo"] else "")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--decisions", nargs="+", required=True)
    ap.add_argument("--exclude-agent", default=None)
    ap.add_argument("--exclude-criteria", nargs="*", default=[], help="criterion ids left out of every statistic (sensitivity analysis)")
    ap.add_argument("--unanswered", default=None, help="JSON list of [log file name, sample id, epoch] for rollouts with no submitted answer; they are dropped, since two judges agree trivially on an empty answer")
    ap.add_argument("--out", required=True, help="path prefix; writes <prefix>.md and <prefix>.json")
    a = ap.parse_args()
    raw = load(a.decisions)
    skip = {(x[0], x[1], int(x[2])) for x in json.loads(Path(a.unanswered).read_text())} if a.unanswered else set()
    n_unanswered = len({(r["log"], r["sample_id"], int(r["epoch"])) for r in raw} & skip)
    raw = [r for r in raw if (r["log"], r["sample_id"], int(r["epoch"])) not in skip]
    rows = [r for r in raw if r.get("original_met") is not None and r["criterion_id"] != "p1" and r["criterion_id"] not in a.exclude_criteria]
    judges = sorted({r["judge"] for r in rows}); originals = sorted({r["original_judge"] for r in rows})
    if len(judges) != 1 or len(originals) != 1:
        sys.exit(f"expected one second judge and one judge of record, found {judges} and {originals}")
    own = [r for r in rows if a.exclude_agent and a.exclude_agent in r["model"]]
    rows = [r for r in rows if not (a.exclude_agent and a.exclude_agent in r["model"])]
    data = json.loads((Path(__file__).resolve().parents[1] / "data" / "items.json").read_text())
    items = data if isinstance(data, list) else data["items"]
    cluster_of = {it["id"]: str(it["review"].get("pmid") or it["review"].get("doi")) for it in items}
    res = {"second_judge": judges[0], "judge_of_record": originals[0], "files": a.decisions, "excluded_agent": a.exclude_agent, "excluded_criteria": a.exclude_criteria, "unanswered_rollouts_dropped": n_unanswered,
           "rubric_versions": sorted({r["rubric_version"] for r in rows}), "n_rows_read": len(raw), "n_p1_or_unpaired_dropped": len(raw) - len(rows) - len(own),
           "answers": len({(r["log"], r["sample_id"], r["epoch"]) for r in rows}), "overall": block(rows, cluster_of), "by_family": {}, "by_criterion": {}, "by_agent": {}, "by_task": {}}
    for name, key in (("by_family", "family"), ("by_criterion", "criterion_id"), ("by_agent", "model"), ("by_task", "task")):
        groups: dict[str, list[dict]] = defaultdict(list)
        for r in rows:
            groups[r[key]].append(r)
        for g, rs in sorted(groups.items()):
            res[name][g] = block(rs, cluster_of)
            if name == "by_agent":
                res[name][g]["score_judge_of_record"] = judged_score(rs, "original_met")
                res[name][g]["score_second_judge"] = judged_score(rs, "met")
    if own:
        res["own_answers_of_second_judge"] = block(own, cluster_of)
    t = res["overall"]["table"]
    L = [f"# Agreement between two judges: {res['second_judge']} against {res['judge_of_record']} (the judge of record)", "",
         f"Rubric version(s): {', '.join(res['rubric_versions'])}. Answers: {res['answers']}; judged criterion decisions compared: {res['overall']['n']} "
         f"(p1 is scored by the harness and left out). Review clusters: {res['overall']['clusters']}. Intervals: 95%, cluster bootstrap over reviews.", ""]
    if a.unanswered:
        L += [f"Rollouts with no submitted answer were dropped: {n_unanswered}.", ""]
    if a.exclude_criteria:
        L += [f"Criteria left out of every statistic (sensitivity analysis): {', '.join(a.exclude_criteria)}.", ""]
    if a.exclude_agent:
        L += [f"Answers of agents matching `{a.exclude_agent}` are excluded, because the second judge is that model.", ""]
    L += ["| Scope | n | Agreement | Cohen's kappa | Gwet's AC1 | Macro-F1 |", "|---|---:|---|---|---|---|",
          "| All judged criteria | {} | {} | {} | {} | {} |".format(res["overall"]["n"], *(fmt(res["overall"], s) for s in STATS))]
    for name, title in (("by_task", "Condition"), ("by_family", "Family"), ("by_criterion", "Criterion")):
        L += ["", f"## By {title.lower()}", "", f"| {title} | n | Agreement | Cohen's kappa | Gwet's AC1 | Macro-F1 | Met: record | Met: second |", "|---|---:|---|---|---|---|---:|---:|"]
        for g, m in res[name].items():
            L.append("| {} | {} | {} | {} | {} | {} | {:.3f} | {:.3f} |".format(g, m["n"], *(fmt(m, s) for s in STATS), m["met_rate_physician"], m["met_rate_judge"]))
    L += ["", "## Direction of the disagreements", "", f"Second judge says met where the judge of record says not met: {t['judge_only_met']}. The reverse: {t['physician_only_met']}. Both met: {t['both_met']}; neither: {t['neither_met']}.",
          "", "## By agent (mean score on the judged criteria; p1 is the same under both judges)", "", "| Agent | Decisions | Agreement | Score: judge of record | Score: second judge | Difference |", "|---|---:|---|---:|---:|---:|"]
    for g, m in res["by_agent"].items():
        L.append(f"| {g} | {m['n']} | {fmt(m, 'agreement')} | {m['score_judge_of_record']:.3f} | {m['score_second_judge']:.3f} | {m['score_second_judge'] - m['score_judge_of_record']:+.3f} |")
    if own:
        o = res["own_answers_of_second_judge"]
        L += ["", f"## The second judge on its own answers (excluded above): n {o['n']}, agreement {fmt(o, 'agreement')}, met rate {o['met_rate_judge']:.3f} against {o['met_rate_physician']:.3f} for the judge of record."]
    out = Path(a.out)
    out.with_suffix(".md").write_text("\n".join(L) + "\n")
    out.with_suffix(".json").write_text(json.dumps(res, indent=1, default=float))
    print("\n".join(L[:9])); print(f"wrote {out.with_suffix('.md')} and {out.with_suffix('.json')}")


if __name__ == "__main__":
    main()
