"""The constructor merges provider settings as its docstring describes."""

from types import SimpleNamespace

import folio.graph
from folio import FOLIO


def test_explicit_llm_kwargs_override_effort_and_tier(monkeypatch):
    model = object()
    monkeypatch.setattr(
        FOLIO,
        "load_owl",
        staticmethod(
            lambda **kwargs: (
                '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"/>'
            )
        ),
    )
    monkeypatch.setattr(folio.graph, "alea_llm_client", SimpleNamespace())
    monkeypatch.setattr(
        folio.graph,
        "get_llm_kwargs",
        lambda llm, effort, tier: {"reasoning_effort": effort, "service_tier": tier},
    )
    supplied = {"reasoning_effort": "high"}

    graph = FOLIO(llm=model, llm_kwargs=supplied, effort="low", tier="flex")

    assert graph.llm is model
    assert graph.llm_kwargs == {"reasoning_effort": "high", "service_tier": "flex"}
    assert supplied == {"reasoning_effort": "high"}
