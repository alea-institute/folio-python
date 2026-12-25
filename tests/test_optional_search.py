"""Optional fuzzy search must handle sparse inputs and absent extras."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

import folio.graph
import folio.kaos_search


IRI = "https://folio.openlegalstandard.org/Rcontract"
CLASS = (
    f'<owl:Class rdf:about="{IRI}"><rdfs:label>Contract</rdfs:label>{{}}</owl:Class>'
)


@pytest.mark.parametrize("contents", ["", CLASS.format("")])
def test_empty_definition_corpus(local_graph, contents):
    # The development environment must exercise actual RapidFuzz, not silently skip it.
    import rapidfuzz

    assert folio.graph.rapidfuzz is rapidfuzz
    assert local_graph(contents).search_by_definition("contract") == []


def test_populated_definition_corpus(local_graph):
    graph = local_graph(
        CLASS.format("<skos:definition>A binding agreement</skos:definition>")
    )
    results = graph.search_by_definition("binding agreement", limit=1)
    assert len(results) == 1
    assert results[0][0].iri == IRI
    assert results[0][1] > 90


@pytest.mark.parametrize(
    "contents", ["", CLASS.format("<skos:definition>Agreement</skos:definition>")]
)
def test_missing_rapidfuzz_errors_even_for_empty_corpus(
    local_graph, monkeypatch, contents
):
    graph = local_graph(contents)
    monkeypatch.setattr(folio.graph, "rapidfuzz", None)
    monkeypatch.setattr(folio.kaos_search, "KAOS_AVAILABLE", False)
    for search in (graph.search_by_label, graph.search_by_definition):
        with pytest.raises(RuntimeError, match="search extra must be installed"):
            search("contract")


def test_python_prefix_and_structured_text_without_search(local_graph, monkeypatch):
    monkeypatch.setattr(folio.graph, "marisa_trie", None)
    monkeypatch.setattr(folio.graph, "rapidfuzz", None)
    graph = local_graph(CLASS.format("<skos:altLabel>Agreement</skos:altLabel>"))
    assert [c.iri for c in graph.search_by_prefix("CON")] == [IRI]
    assert [c.iri for c in graph.search_by_prefix("Agr", case_sensitive=True)] == [IRI]
    assert [c.iri for c in graph.query(label="Contract", match_mode="exact")] == [IRI]
    assert [c.iri for c in graph.query(label="tract", match_mode="substring")] == [IRI]


BROKEN_IMPORT_PROBE = """
import folio.graph
from folio import FOLIO

expected = {expected!r}
for name in ("rapidfuzz", "marisa_trie", "alea_llm_client"):
    assert (getattr(folio.graph, name) is not None) == (name in expected), name
FOLIO.load_owl = staticmethod(
    lambda **kwargs: '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"/>'
)
graph = FOLIO(use_cache=False)
assert graph.search_by_prefix("contract") == []
"""


@pytest.mark.parametrize("broken", ["rapidfuzz", "marisa_trie", "alea_llm_client"])
def test_broken_optional_package_disables_only_itself(tmp_path, broken):
    """An installed package that fails to import must not take others with it."""
    names = {"rapidfuzz", "marisa_trie", "alea_llm_client"}
    for name in names:
        package = tmp_path / name
        package.mkdir()
        # Stubs keep this independent of the installed provider and its credentials.
        source = (
            f"raise ImportError('broken {name}')\n"
            if name == broken
            else "Trie = lambda labels: type('T', (), {'keys': lambda s, p='': []})()\n"
            "class BaseAIModel: pass\n"
            "OpenAIModel = lambda **kwargs: BaseAIModel()\n"
            "get_llm_kwargs = lambda *args, **kwargs: {}\n"
        )
        (package / "__init__.py").write_text(source, encoding="utf-8")
    if broken != "alea_llm_client":
        prompts = tmp_path / "alea_llm_client" / "llms" / "prompts"
        prompts.mkdir(parents=True)
        for package in (prompts.parent, prompts):
            (package / "__init__.py").touch()
        (prompts / "sections.py").write_text(
            "format_prompt = format_instructions = str\n", encoding="utf-8"
        )

    root = Path(folio.graph.__file__).parents[1]
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            BROKEN_IMPORT_PROBE.format(expected=sorted(names - {broken})),
        ],
        env={**os.environ, "PYTHONPATH": os.pathsep.join([str(tmp_path), str(root)])},
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )

    assert result.returncode == 0, result.stdout + result.stderr
