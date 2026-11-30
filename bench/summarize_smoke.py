"""Print per-sample score, tool calls, tokens and time for the newest log in a directory."""
import sys
from pathlib import Path
from inspect_ai.log import read_eval_log

log = read_eval_log(str(sorted(Path(sys.argv[1]).glob("*.eval"))[-1]))
print(f"model={log.eval.model} status={log.status}")
for s in log.samples or []:
    calls = [c.function for m in s.messages if getattr(m, "tool_calls", None) for c in m.tool_calls]
    u = sum((mu.total_tokens or 0) for mu in (s.model_usage or {}).values())
    score = next(iter(s.scores.values())).value if s.scores else None
    print(f"  sample {s.id}: score={score} tool_calls={calls} tokens={u} time={s.total_time:.0f}s answer={str(s.output.completion)[:80]!r}")
