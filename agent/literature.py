import os
import time
import xml.etree.ElementTree as ET

import requests
from dotenv import load_dotenv

load_dotenv()


def search_semantic_scholar(query: str, limit: int = 20) -> list[dict]:
    """
    Tìm kiếm paper qua Semantic Scholar API.
    Fallback: sleep 5s, retry 1 lần nếu gặp 429.
    """
    url = "https://api.semanticscholar.org/graph/v1/paper/search"
    params = {
        "query": query,
        "limit": limit,
        "fields": "title,abstract,year,authors,citationCount",
    }
    headers = {}
    api_key = os.getenv("S2_API_KEY", "").strip()
    if api_key:
        headers["x-api-key"] = api_key

    def _fetch():
        resp = requests.get(url, params=params, headers=headers, timeout=15)
        if resp.status_code == 429:
            return None
        resp.raise_for_status()
        return resp.json()

    data = _fetch()
    if data is None:
        time.sleep(5)
        data = _fetch()
        if data is None:
            raise RuntimeError("Semantic Scholar rate limit exceeded after retry")

    papers = []
    for p in data.get("data", []):
        authors = ", ".join(a.get("name", "") for a in (p.get("authors") or []))
        papers.append(
            {
                "title": p.get("title", ""),
                "abstract": p.get("abstract") or "",
                "year": p.get("year") or 0,
                "authors": authors,
                "citation_count": p.get("citationCount") or 0,
            }
        )
    return papers


def search_arxiv(query: str, limit: int = 20) -> list[dict]:
    """
    Tìm kiếm paper qua arXiv API (không cần API key).
    Parse XML bằng stdlib.
    """
    url = "http://export.arxiv.org/api/query"
    params = {
        "search_query": f"all:{query}",
        "max_results": limit,
        "sortBy": "relevance",
    }
    resp = requests.get(url, params=params, timeout=15)
    resp.raise_for_status()

    ns = {
        "atom": "http://www.w3.org/2005/Atom",
        "arxiv": "http://arxiv.org/schemas/atom",
    }
    root = ET.fromstring(resp.text)

    papers = []
    for entry in root.findall("atom:entry", ns):
        title_el = entry.find("atom:title", ns)
        abstract_el = entry.find("atom:summary", ns)
        published_el = entry.find("atom:published", ns)
        author_els = entry.findall("atom:author/atom:name", ns)

        title = (title_el.text or "").strip().replace("\n", " ")
        abstract = (abstract_el.text or "").strip().replace("\n", " ")
        year = int(published_el.text[:4]) if published_el is not None else 0
        authors = ", ".join(el.text or "" for el in author_els)

        papers.append(
            {
                "title": title,
                "abstract": abstract,
                "year": year,
                "authors": authors,
                "citation_count": 0,
            }
        )
    return papers


def get_literature_context(topic: str, limit: int = 15) -> str:
    """
    1. Thử Semantic Scholar, nếu fail → fallback arXiv.
    2. Sort theo citation_count descending.
    3. Format thành numbered list.
    """
    papers = []
    try:
        papers = search_semantic_scholar(topic, limit)
    except Exception:
        pass

    if not papers:
        try:
            papers = search_arxiv(topic, limit)
        except Exception:
            pass

    if not papers:
        return "No papers found."

    papers.sort(key=lambda p: p["citation_count"], reverse=True)

    lines = []
    for i, p in enumerate(papers, 1):
        abstract_short = p["abstract"][:200] + ("..." if len(p["abstract"]) > 200 else "")
        lines.append(f"[{i}] {p['title']} ({p['year']}) — {abstract_short}")

    return "\n".join(lines)
