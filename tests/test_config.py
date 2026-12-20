import pytest

from reelbarrow.config import Settings


def test_dry_run_unless_set_to_false(monkeypatch):
    monkeypatch.delenv("REELBARROW_DRY_RUN", raising=False)
    assert Settings().dry_run is True
    monkeypatch.setenv("REELBARROW_DRY_RUN", "false")
    assert Settings().dry_run is False


@pytest.mark.parametrize(
    "name", ["TMDB_TOKEN", "FANART_KEY", "PLEX_URL", "PLEX_TOKEN", "PLEX_PATHS"]
)
def test_a_variable_compose_passes_on_empty_is_unset(monkeypatch, name):
    monkeypatch.setenv(f"REELBARROW_{name}", "")
    assert not getattr(Settings(), name.lower())


def test_the_folders_are_set_by_their_dir_variables(monkeypatch, tmp_path):
    """A setting says folder; its environment variable keeps `_DIR`, which
    the deployment sets. Renamed, the case folder would quietly be unset:
    no case kept, and every filed unit planned gone."""
    monkeypatch.setenv("REELBARROW_CASE_DIR", str(tmp_path / "cases"))
    monkeypatch.setenv("REELBARROW_MANIFEST_DIR", str(tmp_path / "manifests"))
    settings = Settings()
    assert settings.case_folder == tmp_path / "cases"
    assert settings.manifest_folder == tmp_path / "manifests"
    monkeypatch.setenv("REELBARROW_CASE_DIR", "")
    assert Settings().case_folder is None


def test_plex_paths_are_json(monkeypatch):
    monkeypatch.setenv("REELBARROW_PLEX_PATHS", '{"movies": "/data/movies"}')
    assert Settings().plex_paths == {"movies": "/data/movies"}


def test_the_tmdb_token_is_kept_out_of_reprs(monkeypatch):
    monkeypatch.setenv("REELBARROW_TMDB_TOKEN", "eyJ-secret")
    settings = Settings()
    assert settings.tmdb_token is not None
    assert settings.tmdb_token.get_secret_value() == "eyJ-secret"
    assert "eyJ-secret" not in repr(settings)
