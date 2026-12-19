"""Exercise the disk cache with synthetic OWL and filesystem failures."""

import hashlib
import io
from pathlib import Path

import pytest

from folio import FOLIO


HTTP_URL = "https://example.org/ontology.owl"
BEFORE = """<?xml version="1.0" encoding="UTF-8"?>
<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
         xmlns:owl="http://www.w3.org/2002/07/owl#">
  <owl:Ontology rdf:about="https://example.org/caché/avant"/>
</rdf:RDF>
"""
AFTER = BEFORE.replace("avant", "après")


def cache_entry(root, source_type, key):
    digest = hashlib.blake2b(key.encode("utf-8")).hexdigest()
    return root / source_type / f"{digest}.owl"


@pytest.mark.parametrize(
    ("source_type", "key", "source_options"),
    [
        ("http", HTTP_URL, {"http_url": HTTP_URL}),
        (
            "github",
            "owner/repo/release",
            {
                "github_repo_owner": "owner",
                "github_repo_name": "repo",
                "github_repo_branch": "release",
            },
        ),
    ],
)
def test_cache_is_compatible_with_legacy_entries(
    tmp_path, source_type, key, source_options
):
    entry = cache_entry(tmp_path, source_type, key)
    entry.parent.mkdir()
    entry.write_bytes(BEFORE.encode("utf-8"))

    assert FOLIO.load_cache(tmp_path, source_type, **source_options) == BEFORE
    FOLIO.save_cache(AFTER, str(tmp_path), source_type, **source_options)

    assert FOLIO.load_cache(tmp_path, source_type, **source_options) == AFTER
    assert entry.read_bytes() == AFTER.encode("utf-8")
    assert list(entry.parent.iterdir()) == [entry]


@pytest.mark.parametrize("existing", [False, True])
@pytest.mark.parametrize("failure", ["write", "close", "replace"])
def test_cache_staging_failure_preserves_entry(
    tmp_path, monkeypatch, existing, failure
):
    options = {"cache_path": tmp_path, "source_type": "http", "http_url": HTTP_URL}
    entry = cache_entry(tmp_path, "http", HTTP_URL)
    if existing:
        FOLIO.save_cache(BEFORE, **options)

    error = OSError(f"injected cache {failure} failure")
    real_open = io.open

    def open_with_fault(path, mode="r", *args, **kwargs):
        stream = real_open(path, mode, *args, **kwargs)
        if mode != "wt" or Path(path) not in (entry, entry.parent):
            return stream

        if failure == "write":
            real_write = stream.write

            def fail_write(buffer):
                real_write(buffer[: len(buffer) // 2])
                stream.flush()
                raise error

            stream.write = fail_write
        else:
            real_close = stream.close

            def fail_close():
                stream.close = real_close
                real_close()
                raise error

            stream.close = fail_close
        return stream

    def fail_replace(source, destination):
        assert source.read_bytes() == AFTER.encode("utf-8")
        assert destination == entry
        raise error

    if failure == "replace":
        # Python 3.10's pathlib binds os.replace when it is imported.
        monkeypatch.setattr(Path, "replace", fail_replace)
    else:
        monkeypatch.setattr(io, "open", open_with_fault)

    with pytest.raises(OSError) as caught:
        FOLIO.save_cache(AFTER, **options)

    assert caught.value is error
    assert FOLIO.load_cache(**options) == (BEFORE if existing else None)
    if existing:
        assert entry.read_bytes() == BEFORE.encode("utf-8")
    assert list(entry.parent.iterdir()) == ([entry] if existing else [])


def test_cache_readers_see_complete_replacements_from_overlapping_writers(
    tmp_path, monkeypatch
):
    options = {"cache_path": tmp_path, "source_type": "http", "http_url": HTTP_URL}
    entry = cache_entry(tmp_path, "http", HTTP_URL)
    intermediate = BEFORE.replace("avant", "zwischen")
    FOLIO.save_cache(BEFORE, **options)
    real_replace = Path.replace
    staged_paths = []
    observed = []

    def replace_while_reading(staged, destination):
        assert staged.parent == entry.parent
        assert destination == entry
        staged_paths.append(staged)
        observed.append(FOLIO.load_cache(**options))
        if len(staged_paths) == 1:
            FOLIO.save_cache(intermediate, **options)
            assert staged.read_bytes() == AFTER.encode("utf-8")
        else:
            assert staged.read_bytes() == intermediate.encode("utf-8")
        replaced = real_replace(staged, destination)
        observed.append(FOLIO.load_cache(**options))
        return replaced

    monkeypatch.setattr(Path, "replace", replace_while_reading)
    FOLIO.save_cache(AFTER, **options)

    assert len(set(staged_paths)) == 2
    assert observed == [BEFORE, BEFORE, intermediate, AFTER]
    assert list(entry.parent.iterdir()) == [entry]
