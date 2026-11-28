"""Offline tests for Project 2. No API key, no network."""

import httpx
import pytest
import research_sources
from research_graph import Finding, Report, ResearchPlan, build_graph
from research_sources import Source, SourceError

ATOM_FEED = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>http://arxiv.org/abs/1234.5678v1</id>
    <title>A Study of
      Retrieval</title>
    <summary>We study retrieval.</summary>
  </entry>
</feed>"""


def fake_server(monkeypatch, handler):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(research_sources, "HTTP", client)


# region source_tests
def test_arxiv_feed_is_parsed(monkeypatch):
    fake_server(monkeypatch, lambda r: httpx.Response(200, text=ATOM_FEED))
    [paper] = research_sources.search_arxiv("retrieval")
    assert paper.title == "A Study of Retrieval"  # Whitespace cleaned.
    assert paper.url == "http://arxiv.org/abs/1234.5678v1"


def test_http_errors_become_source_errors(monkeypatch):
    fake_server(monkeypatch, lambda r: httpx.Response(403))
    with pytest.raises(SourceError):
        research_sources.search_wikipedia("anything")


# endregion


# region graph_tests
def paper(title: str) -> Source:
    return Source("", title, f"http://x/{title}", "text", "arxiv")


def test_bad_citation_triggers_one_rewrite_and_errors_are_kept():
    drafts = iter([
        # First draft cites S9, which doesn't exist.
        Report(title="t", summary="s", open_questions=[],
               findings=[Finding(claim="c", source_ids=["S9"])]),
        Report(title="t", summary="s", open_questions=[],
               findings=[Finding(claim="c", source_ids=["S1"])]),
    ])  # fmt: skip
    feedback_seen = []

    def writer(question, sources, problems):
        feedback_seen.append(problems)
        return next(drafts)

    def broken_search(query):
        raise SourceError("service down")

    graph = build_graph(
        planner=lambda q: ResearchPlan(queries=["q1"]),
        writer=writer,
        searches=(lambda q: [paper("A")], broken_search),
    )
    state = graph.invoke({"question": "?", "errors": [], "rewrites": 0})

    assert [s.id for s in state["sources"]] == ["S1"]
    assert state["errors"] == ["service down"]
    assert feedback_seen[1] == ["finding 1 cites unknown source S9"]
    assert state["problems"] == []  # The rewrite fixed it.


# endregion
