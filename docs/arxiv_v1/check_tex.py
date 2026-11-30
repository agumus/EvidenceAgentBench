"""Static checks of the report's LaTeX when no TeX engine is available (not a substitute for compiling).

Follows \\input from report.tex and checks: matched \\begin/\\end; balanced braces outside Verbatim and escapes; every
\\cite key in references.bib; every \\ref with a \\label; every control word either defined in the sources (\\newcommand)
or on a list of standard LaTeX and package commands; \\input and \\includegraphics files present; no non-ASCII character;
no em dash (---); no bare _ or & outside math, verbatim, tabular rows and command arguments that take raw text.
Usage: python docs/report/check_tex.py      (exit code 1 on any finding)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STANDARD = set("""
documentclass usepackage newcommand renewcommand input title author date and thanks maketitle begin end section subsection
paragraph label ref cite citep citet emph textbf texttt textit textcolor footnote item itemsep leftmargin caption centering
small footnotesize scriptsize normalsize large includegraphics linewidth textwidth toprule midrule bottomrule endhead par
smallskip parbox url href bibliographystyle bibliography appendix max frac sum text in times geq leq pm alpha beta kappa mu
textsuperscript textbackslash textasciitilde textasciicircum c u texttt tau tabcolsep setlength hline cline multicolumn
Verbatim fontsize selectfont allowbreak endfirsthead endfoot endlastfoot floatplacement vspace hspace noindent quad qquad left right bigl bigr Bigl Bigr mathrm mathbf ldots dots cdot
""".split())
SPECIAL_ARGS = ("label", "ref", "cite", "citep", "citet", "input", "includegraphics", "url", "href", "bibliography",
                "bibliographystyle", "usepackage", "documentclass", "begin", "end", "newcommand")


def strip_comments(line: str) -> str:
    out, i = [], 0
    while i < len(line):
        if line[i] == "\\" and i + 1 < len(line):
            out.append(line[i:i + 2])
            i += 2
            continue
        if line[i] == "%":
            break
        out.append(line[i])
        i += 1
    return "".join(out)


def load(path: Path, seen: list) -> list[tuple[Path, int, str]]:
    lines = []
    in_verb = False
    for n, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if in_verb:
            lines.append((path, n, "\x00VERB"))
            if "\\end{Verbatim}" in raw:
                in_verb = False
                lines[-1] = (path, n, "\\end{Verbatim}")
            continue
        line = strip_comments(raw)
        if "\\begin{Verbatim}" in line:
            in_verb = True
        lines.append((path, n, line))
        for m in re.finditer(r"\\input\{([^}]+)\}", line):
            target = HERE / (m.group(1) if m.group(1).endswith(".tex") else m.group(1) + ".tex")
            if not target.exists():
                seen.append(f"{path.name}:{n}: \\input file missing: {target.name}")
            else:
                lines += load(target, seen)
    return lines


def main() -> None:
    problems: list[str] = []
    lines = load(HERE / "report.tex", problems)
    text_by_file: dict[Path, list[tuple[int, str]]] = {}
    for p, n, l in lines:
        text_by_file.setdefault(p, []).append((n, l))
    defined = set()
    for p, n, l in lines:
        defined.update(re.findall(r"\\newcommand\{\\([A-Za-z]+)\}", l))
    bib = (HERE / "references.bib").read_text(encoding="utf-8")
    bib_keys = set(re.findall(r"@\w+\{([^,\s]+),", bib))
    if bib.count("{") != bib.count("}"):
        problems.append("references.bib: unbalanced braces")
    labels, refs, cites = set(), [], []
    for p, rows in text_by_file.items():
        stack, depth, in_display = [], 0, False
        for n, l in rows:
            if l == "\x00VERB":
                continue
            if l.strip().startswith("\\["):
                in_display = True
            for m in re.finditer(r"\\(begin|end)\{([^}]+)\}", l):
                if m.group(1) == "begin":
                    stack.append((m.group(2), n))
                elif not stack or stack[-1][0] != m.group(2):
                    problems.append(f"{p.name}:{n}: \\end{{{m.group(2)}}} without matching \\begin (open: {stack[-1] if stack else None})")
                else:
                    stack.pop()
            clean = re.sub(r"\\[{}%&_#$]", "", l)
            depth += clean.count("{") - clean.count("}")
            if depth < 0:
                problems.append(f"{p.name}:{n}: closing brace without an opening one")
                depth = 0
            labels.update(re.findall(r"\\label\{([^}]+)\}", l))
            refs += [(p.name, n, r) for r in re.findall(r"\\ref\{([^}]+)\}", l)]
            for m in re.finditer(r"\\cite[pt]?\{([^}]+)\}", l):
                cites += [(p.name, n, k.strip()) for k in m.group(1).split(",")]
            for cw in re.findall(r"\\([A-Za-z]+)", l):
                if cw not in defined and cw not in STANDARD:
                    problems.append(f"{p.name}:{n}: unknown command \\{cw}")
            if "---" in l:
                problems.append(f"{p.name}:{n}: em dash (---)")
            if any(ord(ch) > 127 for ch in l):
                problems.append(f"{p.name}:{n}: non-ASCII character: {sorted({ch for ch in l if ord(ch) > 127})}")
            if in_display:
                if "\\]" in l:
                    in_display = False
                continue
            scan = re.sub(r"\$[^$]*\$", "", l)
            scan = re.sub(r"\\(" + "|".join(SPECIAL_ARGS) + r")(\[[^\]]*\])?\{[^}]*\}", "", scan)
            scan = re.sub(r"\\texttt\{[^}]*\}", "", scan)
            if re.search(r"(?<!\\)_", scan):
                problems.append(f"{p.name}:{n}: bare underscore outside math or a raw argument")
            if "&" in re.sub(r"\\&", "", scan) and not (l.rstrip().endswith("\\\\") or "&" in l and "\\\\" in l):
                problems.append(f"{p.name}:{n}: bare & outside a table row")
        if stack:
            problems.append(f"{p.name}: environments left open: {stack}")
        if depth != 0:
            problems.append(f"{p.name}: braces unbalanced by {depth}")
    for f, n, r in refs:
        if r not in labels:
            problems.append(f"{f}:{n}: \\ref{{{r}}} has no \\label")
    for f, n, k in cites:
        if k not in bib_keys:
            problems.append(f"{f}:{n}: \\cite key not in references.bib: {k}")
    for p, n, l in lines:
        for g in re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", l):
            if not (HERE / g).exists():
                problems.append(f"{p.name}:{n}: figure missing: {g}")
    unused = bib_keys - {k for _, _, k in cites}
    print(f"files: {len(text_by_file)}; labels {len(labels)}, refs {len(refs)}, citations {len(cites)} "
          f"({len({k for _, _, k in cites})} keys; unused bib entries: {sorted(unused) or 'none'})")
    for pr in problems:
        print("PROBLEM", pr)
    print("OK" if not problems else f"{len(problems)} problems")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
