"""Create Ollama model tags with a fixed context window for the benchmark.

Inspect's `ollama/` provider talks to Ollama's OpenAI-compatible endpoint, which ignores a per-request
`options.num_ctx` (checked on Ollama 0.40.6: the model loads with its full context, 262144 tokens for the
panel models). The one per-model way to cap the context is a derived tag that adds `PARAMETER num_ctx` to
the base model. The derived tag shares the weight blobs (no extra disk), loads with the capped context and
is removable with `ollama rm`.

Usage (repo root, Ollama running):
  python bench/ollama_variants.py qwen3.8:27b-mlx-bf16 gemma4:31b-mlx          # creates <tag>-ctx64k
  python bench/ollama_variants.py --num-ctx 32768 --suffix -ctx32k gemma4:31b-mlx
  python bench/ollama_variants.py --remove qwen3.8:27b-mlx-bf16                  # removes the derived tag
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

OLLAMA = "http://localhost:11434"


def installed_tags() -> set[str]:
    with urllib.request.urlopen(f"{OLLAMA}/api/tags", timeout=30) as r:
        return {m["name"] for m in json.load(r).get("models", [])}


def derived_name(base: str, suffix: str) -> str:
    name, _, tag = base.partition(":")
    return f"{name}:{tag or 'latest'}{suffix}"


def create(base: str, suffix: str, num_ctx: int, tags: set[str]) -> str:
    target = derived_name(base, suffix)
    if base not in tags:
        sys.exit(f"base model {base!r} is not installed (ollama pull {base})")
    if target in tags:
        print(f"exists   {target}")
        return target
    with tempfile.TemporaryDirectory() as tmp:
        modelfile = Path(tmp) / "Modelfile"
        modelfile.write_text(f"FROM {base}\nPARAMETER num_ctx {num_ctx}\n")
        subprocess.run(["ollama", "create", target, "-f", str(modelfile)], check=True, capture_output=True)
    print(f"created  {target}  (FROM {base}, num_ctx {num_ctx})")
    return target


def main() -> None:
    ap = argparse.ArgumentParser(description="Create (or remove) Ollama tags with a fixed num_ctx.")
    ap.add_argument("models", nargs="+", help="base Ollama tags, e.g. qwen3.8:27b-mlx-bf16")
    ap.add_argument("--num-ctx", type=int, default=65536)
    ap.add_argument("--suffix", default="-ctx64k")
    ap.add_argument("--remove", action="store_true", help="remove the derived tags instead of creating them")
    args = ap.parse_args()
    tags = installed_tags()
    for base in args.models:
        if args.remove:
            target = derived_name(base, args.suffix)
            if target in tags:
                subprocess.run(["ollama", "rm", target], check=True, capture_output=True)
                print(f"removed  {target}")
            else:
                print(f"absent   {target}")
        else:
            create(base, args.suffix, args.num_ctx, tags)


if __name__ == "__main__":
    main()
