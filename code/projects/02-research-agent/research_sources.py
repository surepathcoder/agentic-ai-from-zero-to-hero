"""Project 2 - Search tools for two free, keyless sources.

* Wikipedia's API:  https://www.mediawiki.org/wiki/API:Main_page
* arXiv's API:      https://info.arxiv.org/help/api/
"""

import os
import xml.etree.ElementTree as ET
from dataclasses import dataclass

import httpx

# Wikipedia's policy requires a User-Agent with contact details, and
# refuses (403) requests without one. Put YOUR site or email in .env.
USER_AGENT = os.getenv(
    "RESEARCH_USER_AGENT",
    "AgenticAIBookExample/1.0 (https://github.com/your-name/your-repo; "
    "you@example.com)",
)
HTTP = httpx.Client(timeout=15.0, headers={"User-Agent": USER_AGENT})


# region source
@dataclass
class Source:
    id: str  # Filled in later: S1, S2, ...
    title: str
    url: str
    text: str
    origin: str  # "wikipedia" or "arxiv"


class SourceError(Exception):
    """A search service failed. The graph records it and carries on."""


# endregion


# region wikipedia
def search_wikipedia(query: str, limit: int = 2) -> list[Source]:
    api = "https://en.wikipedia.org/w/api.php"
    try:
        found = HTTP.get(
            api,
            params={
                "action": "query",
                "list": "search",
                "srsearch": query,
                "srlimit": limit,
                "format": "json",
            },
        )
        found.raise_for_status()
        titles = [hit["title"] for hit in found.json()["query"]["search"]]
        if not titles:
            return []
        pages = HTTP.get(
            api,
            params={
                "action": "query",
                "prop": "extracts",
                "exintro": 1,
                "explaintext": 1,
                "redirects": 1,
                "format": "json",
                "titles": "|".join(titles),
            },
        )
        pages.raise_for_status()
    except (httpx.HTTPError, KeyError, ValueError) as error:
        raise SourceError(f"Wikipedia: {error}") from error
    return [
        Source(
            id="",
            title=page["title"],
            url="https://en.wikipedia.org/wiki/"
            + page["title"].replace(" ", "_"),
            text=page.get("extract", "")[:1500],
            origin="wikipedia",
        )
        for page in pages.json()["query"]["pages"].values()
        if page.get("extract")
    ]  # fmt: skip


# endregion


# region arxiv
ATOM = {"a": "http://www.w3.org/2005/Atom"}


def search_arxiv(query: str, limit: int = 2) -> list[Source]:
    try:
        response = HTTP.get(
            "https://export.arxiv.org/api/query",
            params={"search_query": f"all:{query}", "max_results": limit},
        )
        response.raise_for_status()
        feed = ET.fromstring(response.text)
    except (httpx.HTTPError, ET.ParseError) as error:
        raise SourceError(f"arXiv: {error}") from error
    sources = []
    for entry in feed.findall("a:entry", ATOM):
        sources.append(
            Source(
                id="",
                title=" ".join(entry.findtext("a:title", "", ATOM).split()),
                url=entry.findtext("a:id", "", ATOM),
                text=" ".join(
                    entry.findtext("a:summary", "", ATOM).split()
                )[:1500],
                origin="arxiv",
            )
        )
    return sources


# endregion
