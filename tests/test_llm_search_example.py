"""Run the LLM-search example with local RDF and stubbed providers only."""

import asyncio
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

alea_llm_client = pytest.importorskip("alea_llm_client")

EXAMPLE_PATH = Path(__file__).resolve().parents[1] / "examples/llm_search.py"
AREA_OF_LAW = "https://folio.openlegalstandard.org/RSYBzf149Mi5KE0YtmpUmr"
CLASSES = f'''
    <owl:Class rdf:about="{AREA_OF_LAW}"><rdfs:label>Area of Law</rdfs:label>
    </owl:Class>
    <owl:Class rdf:about="https://folio.openlegalstandard.org/contracts">
        <rdfs:label>Contract Law</rdfs:label>
        <rdfs:subClassOf rdf:resource="{AREA_OF_LAW}"/>
    </owl:Class>'''


@pytest.fixture
def calls(local_graph, monkeypatch, tmp_path):
    """Serve local classes, count provider calls, and hide any real key files."""
    local_graph(CLASSES)
    monkeypatch.setattr("folio.graph.alea_llm_client", alea_llm_client)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr(
        "alea_llm_client.llms.utils.api_keys.DEFAULT_KEY_BASE_PATH", tmp_path
    )
    monkeypatch.setenv("OPENAI_API_KEY", "stub")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    recorded = []

    async def respond(self, prompt, **kwargs):
        recorded.append(type(self).__name__)
        return SimpleNamespace(
            data={
                "results": [
                    {
                        "iri": "https://folio.openlegalstandard.org/contracts",
                        "relevance": 9,
                    }
                ]
            }
        )

    for model in (alea_llm_client.OpenAIModel, alea_llm_client.AnthropicModel):
        monkeypatch.setattr(model, "json_async", respond)
    return recorded


def run_example():
    spec = importlib.util.spec_from_file_location("llm_search", EXAMPLE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    asyncio.run(module.main())


def test_example_needs_only_an_openai_key(calls, capsys):
    run_example()

    assert "Contract Law" in capsys.readouterr().out
    assert set(calls) == {"OpenAIModel"}


def test_example_also_runs_the_second_provider_when_configured(calls, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "stub")

    run_example()

    assert set(calls) == {"OpenAIModel", "AnthropicModel"}
