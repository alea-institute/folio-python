# Fresh reading of the merged library

2026-12-25. Base: `main` at `0afa614`. There is no private companion to this file.

## State

A review compared the library with the published ontology, using two independent readers (`ElementTree` and `rdflib`), and with small hand-made ontologies. Each defect has one pull request with a test that fails on `main`.

| Pull request | Fix |
| --- | --- |
| #108 | Prefix search finds labels of one or two characters |
| #109 | Lookups accept an ontology's own IRIs, such as `urn:example:lease` |
| #110 | `rdfs:seeAlso` exports links as links and prose as text |
| #111 | `skos:inScheme` links are kept |
| #112 | Downloads are read in the encoding that their XML names |
| #113 | An alternative label survives after an equal hidden label |
| #114 | Text continues past an XML processing instruction |

They merge in any order without conflicts. This file can merge at any time.

## Verified without a defect

- All 18,323 classes and 175 labelled properties, apart from the questions below.
- Parents, children, and subgraphs at depths 1, 2, 16, and unlimited, against a separate traversal.
- Label lookups for all 70,391 labels, text queries, triples, connections, and RapidFuzz scores, against plain scans.
- RDF/XML and JSON-LD exports of every class state the same facts, and reload unchanged.
- Loading with a missing or damaged cache, from six processes at once, and without a network.

## Questions for the owner

Each has a recommendation; none has been changed.

1. **Repeated translations.** `translations` holds one label per language. On 74 classes a language repeats, and exports write 95 labels without their language. Recommendation: add a field for the others.
2. **Labels in several languages.** The last `rdfs:label` wins, whatever its language, and lookups miss the others. Recommendation: prefer the untagged label, then English.
3. **Classes written as `rdf:Description`.** Some tools, `rdflib` among them, write classes this way; such a file loads with no classes and no error. Recommendation: read a description typed `owl:Class` as a class, or log a warning.
4. **Unknown `match_mode`.** `query(match_mode="Regex")` returns `[]`. Recommendation: raise `ValueError`.
5. **"Engagement Terms".** The published branch is labelled "Engagement Attributes", so `query(branch="Engagement Attributes")` returns `[]`. Recommendation: accept both.
6. **`owl:Thing`.** `get_parents()` reaches it, but `get_children()` of it is empty. Recommendation: document this.
7. **Preferred property names.** `get_properties_by_label("folio:witnessed")` finds a property that `find_connections()` does not accept by that name. Twelve properties with connections are affected. Recommendation: accept it.
8. **Exact spelling with `kaos-nlp-core`.** "Client ID" returns `CLIENT_ID` first, because both score 100. Six of 2,500 sampled labels behave this way. Recommendation: put the exact spelling first.
9. **Several values.** Definitions (87 classes), sources (42), and four other single-valued fields keep one value; the triples keep all. Recommendation: document this.

## Next step

Merge #108 to #114, then answer the questions. The version stays 0.4.2 until the owner decides on a release.
