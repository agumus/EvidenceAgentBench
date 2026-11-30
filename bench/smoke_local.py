"""Smoke test: can a model call a live PubMed tool inside an Inspect ReAct agent?

Run: inspect eval bench/smoke_local.py --model ollama/<model> --log-dir logs/smoke --max-connections 1
"""
import httpx
from inspect_ai import Task, task
from inspect_ai.agent import react
from inspect_ai.dataset import Sample
from inspect_ai.scorer import includes
from inspect_ai.tool import tool

EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"


@tool
def pubmed_search():
    async def execute(query: str, max_results: int = 5) -> str:
        """Search PubMed and return up to 5 matching records as 'PMID | date | journal | title'.

        Args:
            query: A PubMed search query.
            max_results: Number of records to return (1 to 5).
        """
        n = max(1, min(int(max_results), 5))
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.get(f"{EUTILS}/esearch.fcgi", params={"db": "pubmed", "term": query, "retmax": n, "retmode": "json"})
            ids = r.json()["esearchresult"]["idlist"]
            if not ids:
                return "No records found."
            s = await client.get(f"{EUTILS}/esummary.fcgi", params={"db": "pubmed", "id": ",".join(ids), "retmode": "json"})
            res = s.json()["result"]
        return "\n".join(f"PMID {i} | {res[i].get('pubdate', '')} | {res[i].get('source', '')} | {res[i].get('title', '')}" for i in ids)

    return execute


@task
def smoke_local():
    ask = "Use the pubmed_search tool to find the PMID of the 2026 Cochrane review titled '{t}'. Reply with the PMID only."
    return Task(
        dataset=[
            Sample(input=ask.format(t="Exercise-based cardiac rehabilitation for coronary heart disease"), target="42754260"),
            Sample(input=ask.format(t="Blood pressure management in reperfused ischemic stroke"), target="42445947"),
        ],
        solver=react(tools=[pubmed_search()]),
        scorer=includes(),
        message_limit=20,
    )
