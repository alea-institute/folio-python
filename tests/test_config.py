"""FOLIOConfiguration.load_config must honour every documented setting."""

import json

import pytest

from folio.config import (
    DEFAULT_GITHUB_REPO_BRANCH,
    DEFAULT_GITHUB_REPO_NAME,
    DEFAULT_GITHUB_REPO_OWNER,
    FOLIOConfiguration,
)


@pytest.fixture
def write_config(tmp_path):
    def write(settings):
        path = tmp_path / "config.json"
        path.write_text(json.dumps(settings), encoding="utf-8")
        return path

    return write


@pytest.mark.parametrize("as_string", [True, False])
@pytest.mark.parametrize("use_cache", [True, False])
def test_every_setting_is_loaded(write_config, use_cache, as_string):
    settings = {
        "source": "http",
        "url": "https://example.org/ontology.owl",
        "repo_owner": "owner",
        "repo_name": "repo",
        "branch": "release",
        "path": "ontology.owl",
        "use_cache": use_cache,
    }
    path = write_config({"folio": settings})

    loaded = FOLIOConfiguration.load_config(str(path) if as_string else path)

    assert loaded.model_dump() == settings


@pytest.mark.parametrize("settings", [{}, {"folio": {}}])
def test_absent_settings_use_defaults(write_config, settings):
    assert FOLIOConfiguration.load_config(write_config(settings)).model_dump() == {
        "source": "github",
        "url": None,
        "repo_owner": DEFAULT_GITHUB_REPO_OWNER,
        "repo_name": DEFAULT_GITHUB_REPO_NAME,
        "branch": DEFAULT_GITHUB_REPO_BRANCH,
        "path": "FOLIO.owl",
        "use_cache": True,
    }


def test_missing_file_is_reported(tmp_path):
    with pytest.raises(FileNotFoundError):
        FOLIOConfiguration.load_config(tmp_path / "absent.json")
