import pytest, respx, httpx
from athena.search.specialist import (
    arxiv_search, github_search, wikipedia_search, openalex_search, reconstruct_abstract,
    normalize_query,
)

ARXIV_XML = """<?xml version="1.0"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>http://arxiv.org/abs/2312.10997v1</id>
    <title>Retrieval-Augmented Generation for LLMs: A Survey</title>
    <summary>This paper surveys retrieval augmented generation methods and frameworks in detail.</summary>
  </entry>
</feed>"""

@pytest.mark.asyncio
@respx.mock
async def test_arxiv_parses_abstract():
    respx.get("https://export.arxiv.org/api/query").mock(return_value=httpx.Response(200, text=ARXIV_XML))
    res = await arxiv_search("rag", k=3)
    assert res and res[0]["source_type"] == "paper"
    assert "survey" in res[0]["content"].lower()
    assert res[0]["url"].startswith("http://arxiv.org/abs/")

@pytest.mark.asyncio
@respx.mock
async def test_github_parses_repo_and_readme():
    respx.get("https://api.github.com/search/repositories").mock(return_value=httpx.Response(200, json={
        "items": [{"full_name": "run-llama/llama_index", "html_url": "https://github.com/run-llama/llama_index",
                   "description": "LlamaIndex is a data framework", "stargazers_count": 30000}]}))
    respx.get("https://api.github.com/repos/run-llama/llama_index/readme").mock(
        return_value=httpx.Response(200, text="LlamaIndex README: a data framework for LLM applications."))
    res = await github_search("llamaindex", k=2)
    assert res and res[0]["source_type"] == "github"
    assert "data framework" in res[0]["content"].lower()
    assert res[0]["url"] == "https://github.com/run-llama/llama_index"


def test_normalize_query_strips_student_question_words():
    assert normalize_query("What is retrieval-augmented generation (RAG)?") == "retrieval-augmented generation RAG"
    assert normalize_query("How do mRNA vaccines work?") == "mRNA vaccines work"
    assert normalize_query("What caused the Industrial Revolution?") == "the Industrial Revolution"


def test_reconstruct_abstract_orders_words():
    inv = {"Vaccines": [0], "teach": [1], "cells": [2]}
    assert reconstruct_abstract(inv) == "Vaccines teach cells"
    assert reconstruct_abstract(None) == ""


@pytest.mark.asyncio
@respx.mock
async def test_wikipedia_parses_extract():
    respx.get("https://en.wikipedia.org/w/api.php").mock(side_effect=[
        httpx.Response(200, json={"query": {"search": [
            {"pageid": 1, "title": "Industrial Revolution",
             "snippet": "The <span>Industrial Revolution</span> began in Britain."}]}}),
        httpx.Response(200, json={"query": {"pages": {"1": {
            "pageid": 1, "title": "Industrial Revolution",
            "extract": "The Industrial Revolution was the transition to new manufacturing processes.",
            "fullurl": "https://en.wikipedia.org/wiki/Industrial_Revolution"}}}}),
    ])
    res = await wikipedia_search("industrial revolution", k=2)
    assert res and res[0]["source_type"] == "wiki"
    assert "manufacturing" in res[0]["content"].lower()
    assert res[0]["url"] == "https://en.wikipedia.org/wiki/Industrial_Revolution"


@pytest.mark.asyncio
@respx.mock
async def test_openalex_parses_work_and_doi():
    respx.get("https://api.openalex.org/works").mock(return_value=httpx.Response(200, json={
        "results": [{
            "id": "https://openalex.org/W123",
            "doi": "https://doi.org/10.1000/mrna",
            "display_name": "mRNA vaccines — a new era in vaccinology",
            "publication_year": 2018,
            "cited_by_count": 4000,
            "abstract_inverted_index": {"mRNA": [0], "vaccines": [1], "work": [2]},
            "primary_location": {"landing_page_url": "https://example.com/paper"},
        }]}))
    res = await openalex_search("mrna vaccines", k=2)
    assert res and res[0]["source_type"] == "paper"
    assert res[0]["url"] == "https://doi.org/10.1000/mrna"
    assert "mrna vaccines work" in res[0]["content"].lower()


@pytest.mark.asyncio
@respx.mock
async def test_wikipedia_and_openalex_fail_soft():
    respx.get("https://en.wikipedia.org/w/api.php").mock(return_value=httpx.Response(503))
    respx.get("https://api.openalex.org/works").mock(return_value=httpx.Response(500))
    assert await wikipedia_search("anything") == []
    assert await openalex_search("anything") == []
