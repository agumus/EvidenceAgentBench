"""Check that each API key in .env works, without printing any key.

Run from the repo root: python bench/check_keys.py
"""
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")


def check(name, env, fn):
    key = os.getenv(env, "").strip()
    if not key:
        print(f"  --  {name:<10} {env} is empty")
        return
    try:
        msg = fn(key)
        print(f"  OK  {name:<10} {msg}")
    except Exception as e:  # report the failure, never the key
        print(f"  !!  {name:<10} failed: {type(e).__name__}: {str(e)[:120].replace(key, '***')}")


def ncbi(k):
    r = httpx.get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi",
                  params={"db": "pubmed", "term": "cochrane", "retmax": 1, "retmode": "json", "api_key": k,
                          "email": os.getenv("NCBI_EMAIL", "")}, timeout=30)
    r.raise_for_status()
    d = r.json()
    if "error" in d:
        raise RuntimeError(d["error"])
    return f"key accepted (PubMed count for 'cochrane': {d['esearchresult']['count']})"


def openai(k):
    r = httpx.get("https://api.openai.com/v1/models", headers={"Authorization": f"Bearer {k}"}, timeout=30)
    r.raise_for_status()
    ids = sorted(m["id"] for m in r.json()["data"])
    return f"{len(ids)} models visible, e.g. {[i for i in ids if i.startswith(('gpt-4.1', 'gpt-6', 'gpt-5'))][:8]}"


def anthropic(k):
    r = httpx.get("https://api.anthropic.com/v1/models", headers={"x-api-key": k, "anthropic-version": "2023-06-01"}, timeout=30)
    r.raise_for_status()
    ids = [m["id"] for m in r.json()["data"]]
    return f"{len(ids)} models visible, e.g. {ids[:8]}"


def google(k):
    r = httpx.get("https://generativelanguage.googleapis.com/v1beta/models", params={"key": k, "pageSize": 200}, timeout=30)
    r.raise_for_status()
    ids = [m["name"].removeprefix("models/") for m in r.json().get("models", [])]
    return f"{len(ids)} models visible, e.g. {[i for i in ids if i.startswith('gemini')][:8]}"


def deepseek(k):
    r = httpx.get("https://api.deepseek.com/models", headers={"Authorization": f"Bearer {k}"}, timeout=30)
    r.raise_for_status()
    return f"models: {[m['id'] for m in r.json()['data']]}"


def together(k):
    r = httpx.get("https://api.together.xyz/v1/models", headers={"Authorization": f"Bearer {k}"}, timeout=60)
    r.raise_for_status()
    return f"{len(r.json())} models visible"


print("API key check (keys are never printed):")
for args in [("NCBI", "NCBI_API_KEY", ncbi), ("OpenAI", "OPENAI_API_KEY", openai), ("Anthropic", "ANTHROPIC_API_KEY", anthropic),
             ("Google", "GOOGLE_API_KEY", google), ("DeepSeek", "DEEPSEEK_API_KEY", deepseek), ("Together", "TOGETHER_API_KEY", together)]:
    check(*args)
