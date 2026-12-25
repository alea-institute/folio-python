# Fresh reading of the merged library

2026-12-25. Base: `main` at `0afa614`. There is no private companion to this file.

## State

A review compared the library with the published ontology, using two independent readers (`ElementTree` and `rdflib`), and with small hand-made ontologies. Each defect has one pull request with a test that fails on `main`.

| Pull request | Fix |
| --- | --- |
| #108 | Lookups accept an ontology's own IRIs, such as `urn:example:lease` |
| #109 | `rdfs:seeAlso` exports links as links and prose as text |
| #110 | `skos:inScheme` links are kept |
| #111 | Downloads are read in the encoding that their XML names |
| #112 | An alternative label survives after an equal hidden label |

They merge in any order without conflicts. None changes a result on the published ontology. This file can merge at any time.

## Verified without a defect

- Every field of all 18,323 classes and 175 labelled properties, apart from the known limits below.
- Parents, children, and subgraphs at depths 1, 2, 16, and unlimited, against a separate traversal.
- Label lookups for all 70,391 labels against a plain index; text queries, triples, connections, and RapidFuzz scores, sampled, against plain scans.
- RDF/XML and JSON-LD exports of every class state the same facts. RDF/XML and JSON reload unchanged.
- Loading with a missing or damaged cache, from six processes at once, and without a network.

## Questions for the owner

New in this review; none has been changed:

1. **Labels in several languages.** The last `rdfs:label` wins, whatever its language, and lookups miss the others. Recommendation: prefer the untagged label, then English.
2. **Classes written as `rdf:Description`.** Some tools, `rdflib` among them, write classes this way. Such a file loads with no classes and no error. Recommendation: read a description typed `owl:Class` as a class.
3. **"Engagement Terms".** The published branch is labelled "Engagement Attributes", so `query(branch="Engagement Attributes")` returns `[]`. Recommendation: accept both.
4. **`owl:Thing`.** `get_parents()` reaches it, but `get_children()` of it is empty. Recommendation: document this.
5. **Preferred property names.** `get_properties_by_label("folio:witnessed")` finds a property that `find_connections()` does not accept by that name. Twelve properties with connections are affected. Recommendation: accept it.
6. **Exact spelling with `kaos-nlp-core`.** A label search for "Client Tax ID" returns `CLIENT_TAX_ID` first, because both score 100. Six of 2,500 sampled labels behave this way. Recommendation: put the exact spelling first.

New facts on earlier questions:

- **Short labels** (`2026-12-25-search-speed-order-and-lookups.md`). With `marisa-trie`, 1,842 of 41,398 prefixes of up to three characters miss a class. The branch `claude/fresh-1225-short-labels-in-prefix-search` holds a tested fix without a pull request, because the plan for prefix ranking chose to leave this alone. It removes no result. It changes the first result of 344 two-letter prefixes. Recommendation: open it.
- **Repeated translations** (`2026-12-25-defect-sweep.md`, question 3). They affect 74 classes. A new field for the extra translations would avoid changing `translations`.

## Known and unfixed

- Text stops at an XML processing instruction or at nested markup. The published ontology has neither. Removing instructions in the parser is not the answer: a test requires that the source tree keep them.
- One Hebrew label with vowel marks in an unusual order does not match prefixes typed in the standard order.

## Next step

Merge #108 to #112, then answer the questions. The version stays 0.4.2 until the owner decides on a release.
