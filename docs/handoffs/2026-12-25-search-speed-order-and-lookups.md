# Handoff: search speed, repeatable order, and lookups

There is no private companion to this file. It follows `2026-12-25-review-67-83.md`.

## State on 2026-12-25

Eleven pull requests are open against `main`, one per cause:

| PR | Change | Depends on |
| --- | --- | --- |
| #87 | RapidFuzz searches compose the searched text once per graph | |
| #88 | Definition search compares only definitions that can reach the page | #87 |
| #89 | The definition of the query comes first among equal matches | #88 |
| #90 | Equal kaos scores keep graph order | |
| #91 | Iterating over a graph ends | |
| #92 | A web page served in place of the ontology is an error | |
| #93 | Label lookups and queries match both accent spellings | |
| #94 | `parse_owl()` on a loaded graph adds only missing links | |
| #95 | A missing query finds nothing on the kaos backend | |
| #96 | The namespace tag cache is bounded | |
| #97 | Changelog entries for #54 to #66, and this file | |

A trial merge in this order produced no conflicts. **Use merge commits for #87, #88, and #89.** Squashing #87 makes #88 and #89 conflict, because they contain its original commit. To squash instead, squash #89 alone, which contains all three, and close #87 and #88. Both routes give the same tree. The others can be squashed. Each pull request holds its own `CHANGES.md` entry, evidence, and decisions.

This closes limits 3, 4, and 5 of the previous handoff.

## Checked and left alone

- **Parent loops:** no traversal runs forever. Existing tests cover cycles at depths 4, -1, and -5.
- **`normalize_iri()` cache:** #46 already bounded it.
- **"Provider Identifier":** a definition search still returns "Tax ID - Firm" first, because the class's own definition never uses the phrase.

## Limits that remain

1. A definition search takes about 116 to 149 ms when fewer definitions share a word with the query than the limit asks for.
2. Search time grows with the query's length. A server should cap the length it accepts.
3. After a second `parse_owl()`, the prefix ranking's location preference reads only the newest document.
4. A search that runs during `refresh()` can combine old and new state.

## Questions for the owner

1. **Short labels:** should `search_by_prefix("US")` find labels under three characters? The `marisa-trie` index omits 675 of them, and the core-only fallback finds them. A test and the fp-8 plan pin the difference.
2. **Preferred labels:** should `query(label=...)` and `query(any_text=...)` also read `preferred_label`? 1,813 classes have one that differs from their label.
3. **Unknown match modes:** should `query(match_mode="typo")` raise instead of returning `[]`?

## Constraints

- No merges, releases, version changes, or force-pushes from the cloud lane.

## Next step

Merge in the order of the table once CI passes, with merge commits for the first three. Rerun any job that fails because the ontology host answered 503.
