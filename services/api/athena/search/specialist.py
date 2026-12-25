import asyncio
import re

import httpx
from defusedxml.ElementTree import fromstring as _xml_fromstring

ARXIV_API = "https://export.arxiv.org/api/query"
GITHUB_API = "https://api.github.com"
WIKI_API = "https://en.wikipedia.org/w/api.php"
OPENALEX_API = "https://api.openalex.org/works"
_UA = {"User-Agent": "ATHENA-Research/1.0 (https://github.com/VS-Kabilan/athena; student research)"}
_HTML = re.compile(r"<[^>]+>")
_PUNCT = re.compile(r"[?!:;\"“”]")
_LEAD = re.compile(
    r"^(what(?:'s| is| are| caused)|how(?: do| does| did)|why(?: do| does| did)|explain)\s+",
    re.I,
)


def normalize_query(query: str) -> str:
    """Turn a student question into a specialist-API query. arXiv returns nothing for a trailing '?'."""
    s = (query or "").strip()
    s = _PUNCT.sub(" ", s)
    s = s.replace("(", " ").replace(")", " ")
    s = _LEAD.sub("", s).strip()
    s = re.sub(r"\s+", " ", s).strip()
    return s or (query or "").strip()


async def arxiv_search(query: str, k: int = 5) -> list[dict]:
    query = normalize_query(query)
    params = {"search_query": f"all:{query}", "start": 0, "max_results": k, "sortBy": "relevance"}
    try:
        async with httpx.AsyncClient(timeout=12, follow_redirects=True) as c:
            r = await c.get(ARXIV_API, params=params)
            r.raise_for_status()
            root = _xml_fromstring(r.text)
    except Exception:
        return []
    ns = {"a": "http://www.w3.org/2005/Atom"}
    out = []
    for entry in root.findall("a:entry", ns):
        title = (entry.findtext("a:title", default="", namespaces=ns) or "").strip().replace("\n", " ")
        summary = (entry.findtext("a:summary", default="", namespaces=ns) or "").strip()
        url = (entry.findtext("a:id", default="", namespaces=ns) or "").strip()
        if url and title and summary:
            out.append({"url": url, "title": title, "snippet": summary[:300],
                        "content": f"{title}\n\n{summary}", "source_type": "paper"})
    return out

async def github_search(query: str, k: int = 4) -> list[dict]:
    query = normalize_query(query)
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "ATHENA-Research/1.0"}
    try:
        async with httpx.AsyncClient(timeout=12, follow_redirects=True, headers=headers) as c:
            r = await c.get(f"{GITHUB_API}/search/repositories",
                            params={"q": query, "sort": "stars", "per_page": k})
            r.raise_for_status()
            repos = r.json().get("items", [])
    except Exception:
        return []
    out = []
    selected = repos[:k]
    raw_headers = {"Accept": "application/vnd.github.raw+json", "User-Agent": "ATHENA-Research/1.0"}
    async with httpx.AsyncClient(timeout=12, follow_redirects=True, headers=raw_headers) as c:
        async def _readme(full: str) -> str:
            try:
                rr = await c.get(f"{GITHUB_API}/repos/{full}/readme")
                if rr.status_code == 200:
                    return rr.text[:4000]
            except Exception:
                pass
            return ""

        # fetch all READMEs concurrently instead of one serial round-trip per repo (N+1 latency)
        readmes = await asyncio.gather(
            *[_readme(repo.get("full_name") or "") for repo in selected],
            return_exceptions=True)
        for repo, readme in zip(selected, readmes):
            full = repo.get("full_name") or ""
            url = repo.get("html_url") or ""
            desc = repo.get("description") or ""
            stars = repo.get("stargazers_count", 0)
            if isinstance(readme, BaseException):
                readme = ""
            if not url:
                continue
            out.append({"url": url, "title": f"{full} (GitHub, {stars}★)",
                        "snippet": desc[:300], "content": f"{full} - {desc}\n\n{readme}",
                        "source_type": "github"})
    return out


def _strip_html(text: str) -> str:
    return _HTML.sub("", text or "").replace("&quot;", '"').replace("&amp;", "&").strip()


def reconstruct_abstract(inverted: dict | None) -> str:
    """Rebuild OpenAlex abstract text from its inverted index ({word: [positions]})."""
    if not inverted:
        return ""
    positions: list[tuple[int, str]] = []
    for word, idxs in inverted.items():
        if not isinstance(idxs, list):
            continue
        for i in idxs:
            try:
                positions.append((int(i), str(word)))
            except (TypeError, ValueError):
                continue
    positions.sort()
    return " ".join(w for _, w in positions)


def _openalex_url(work: dict) -> str:
    doi = (work.get("doi") or "").strip()
    if doi:
        return doi if doi.startswith("http") else f"https://doi.org/{doi.lstrip('/')}"
    loc = work.get("primary_location") or {}
    landing = (loc.get("landing_page_url") or "").strip()
    if landing:
        return landing
    return (work.get("id") or "").strip()


async def wikipedia_search(query: str, k: int = 3) -> list[dict]:
    """Free encyclopedia finder — no API key. Covers history, biology, and general student topics."""
    query = normalize_query(query)
    hits: list = []
    extracts: dict[str, dict] = {}
    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True, headers=_UA) as c:
            r = await c.get(WIKI_API, params={
                "action": "query", "list": "search", "srsearch": query,
                "srlimit": k, "format": "json", "utf8": 1,
            })
            r.raise_for_status()
            hits = (r.json().get("query") or {}).get("search") or []
            pageids = [str(h["pageid"]) for h in hits if h.get("pageid")
                       and not str(h.get("title") or "").endswith("(disambiguation)")]
            if pageids:
                try:
                    er = await c.get(WIKI_API, params={
                        "action": "query", "prop": "extracts|info", "exintro": 1,
                        "explaintext": 1, "inprop": "url", "pageids": "|".join(pageids),
                        "format": "json", "utf8": 1,
                    })
                    if er.status_code == 200:
                        extracts = ((er.json().get("query") or {}).get("pages") or {})
                except Exception:
                    extracts = {}
    except Exception:
        return []
    out = []
    by_id = {str(p.get("pageid")): p for p in extracts.values() if isinstance(p, dict)}
    for hit in hits[:k]:
        title = (hit.get("title") or "").strip()
        if not title or title.endswith("(disambiguation)"):
            continue
        page = by_id.get(str(hit.get("pageid"))) or {}
        extract = (page.get("extract") or "").strip()
        snippet = extract or _strip_html(hit.get("snippet") or "")
        url = (page.get("fullurl") or f"https://en.wikipedia.org/wiki/{title.replace(' ', '_')}").strip()
        if not url or not snippet:
            continue
        out.append({"url": url, "title": f"{title} (Wikipedia)",
                    "snippet": snippet[:300], "content": f"{title}\n\n{extract or snippet}",
                    "source_type": "wiki"})
    return out


async def openalex_search(query: str, k: int = 5) -> list[dict]:
    """Free scholarly finder across fields — no API key. Complements arXiv for non-CS papers."""
    query = normalize_query(query)
    works = []
    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True, headers=_UA) as c:
            for attempt in range(3):
                try:
                    r = await c.get(OPENALEX_API, params={
                        "search": query, "per_page": max(k * 2, 8),
                        "sort": "relevance_score:desc",
                        "filter": "type:article|review|preprint",
                        "mailto": "athena-research@localhost",
                    })
                    if r.status_code == 429:
                        wait = 2 * (attempt + 1)
                        try:
                            wait = min(int(r.headers.get("Retry-After") or wait), 8)
                        except ValueError:
                            pass
                        await asyncio.sleep(wait)
                        continue
                    r.raise_for_status()
                    works = r.json().get("results") or []
                    break
                except Exception:
                    if attempt == 2:
                        return []
    except Exception:
        return []
    # Keep OpenAlex relevance order, but put works that have an abstract first so the summarizer
    # gets real paper text instead of a title-only stub.
    works = [w for w in works if w.get("abstract_inverted_index")] + [
        w for w in works if not w.get("abstract_inverted_index")
    ]
    out = []
    for work in works:
        title = (work.get("display_name") or work.get("title") or "").strip()
        url = _openalex_url(work)
        abstract = reconstruct_abstract(work.get("abstract_inverted_index"))
        year = work.get("publication_year") or ""
        cited = work.get("cited_by_count") or 0
        if not title or not url:
            continue
        body = abstract or title
        label = f"{title} (OpenAlex{', ' + str(year) if year else ''}, {cited} cites)"
        out.append({"url": url, "title": label, "snippet": body[:300],
                    "content": f"{title}\n\n{body}", "source_type": "paper"})
        if len(out) >= k:
            break
    return out
