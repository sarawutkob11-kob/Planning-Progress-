"""Round 22 T78: [connector] in config.toml (optional; no credentials kept). Fictional values only."""

from __future__ import annotations

import dataclasses

import pytest

from uat_tracker.config import Config, ConnectorConfig, ConnectorMapping, load_config

BASE = '[storage]\ndata_dir = "{d}"\n'


def write(tmp_path, body: str = ""):
    p = tmp_path / "config.toml"
    # body first: a top-level key written after [storage] would land inside that table
    p.write_text(body + "\n" + BASE.format(d=(tmp_path / "data").as_posix()), encoding="utf-8")
    return p


def test_no_section_means_defaults(tmp_path):
    cfg = load_config(write(tmp_path))
    assert cfg.connector == ConnectorConfig()
    assert cfg.connector.connector_path is None and cfg.connector.mappings == ()


def test_config_default_field():
    assert Config(excel_path=None, data_dir=None).connector == ConnectorConfig()


def test_path_expands_env_var(tmp_path, monkeypatch):
    monkeypatch.setenv("PP_TEST_DIR", str(tmp_path))
    cfg = load_config(write(tmp_path, '[connector]\nconnector_path = "%PP_TEST_DIR%/Tool/Connector.exe"\n'))
    assert cfg.connector.connector_path == tmp_path / "Tool" / "Connector.exe"


def test_blank_path_is_none(tmp_path):
    cfg = load_config(write(tmp_path, '[connector]\nconnector_path = "   "\n'))
    assert cfg.connector.connector_path is None


def test_mapping_values_kept_exactly(tmp_path):
    cfg = load_config(write(tmp_path, """
[[connector.mapping]]
application  = "App-A"
profile_name = " UAT-Profile "
group_name   = "UAT  Checks"
script_name  = "Check App-A "
"""))
    (m,) = cfg.connector.mappings
    assert m == ConnectorMapping("App-A", " UAT-Profile ", "UAT  Checks", "Check App-A ")
    assert m.complete


@pytest.mark.parametrize("body", [
    'profile_name = "UAT-Profile"\ngroup_name = "UAT Checks"\n',                 # script missing
    'profile_name = "UAT-Profile"\ngroup_name = "UAT Checks"\nscript_name = "  "\n',
    'profile_name = "UAT-Profile"\ngroup_name = 3\nscript_name = "Check App-A"\n',
])
def test_incomplete_entry_loads_without_error(tmp_path, body):
    cfg = load_config(write(tmp_path, '[[connector.mapping]]\napplication = "App-A"\n' + body))
    (m,) = cfg.connector.mappings
    assert not m.complete


def test_extra_keys_are_ignored(tmp_path):
    cfg = load_config(write(tmp_path, """
[connector]
password = "secret-x"
host = "db.example.test"

[[connector.mapping]]
application  = "App-A"
profile_name = "UAT-Profile"
group_name   = "UAT Checks"
script_name  = "Check App-A"
password     = "secret-y"
host         = "db.example.test"
"""))
    names = {f.name for f in dataclasses.fields(ConnectorMapping)} | {f.name for f in dataclasses.fields(ConnectorConfig)}
    assert not names & {"password", "host", "port", "user", "dsn"}
    text = repr(cfg.connector)
    assert "secret" not in text and "db.example.test" not in text


@pytest.mark.parametrize("body", [
    'connector = "x"\n',
    '[connector]\nconnector_path = 5\n',
    '[connector]\nmapping = "App-A"\n',
    '[connector]\nmapping = ["App-A"]\n',
    '[[connector.mapping]]\nprofile_name = "UAT-Profile"\n',
    '[[connector.mapping]]\napplication = "  "\n',
    '[[connector.mapping]]\napplication = 7\n',
    '[[connector.mapping]]\napplication = "App-A"\n[[connector.mapping]]\napplication = " app-a "\n',
    '[[connector.mapping]]\napplication = "App  A"\n[[connector.mapping]]\napplication = "app a"\n',
])
def test_bad_structure_is_a_clear_error(tmp_path, body):
    with pytest.raises(ValueError, match=r"\[connector\]"):
        load_config(write(tmp_path, body))


def test_project_config_keeps_connector(tmp_path):
    from uat_tracker.services.projects import project_config
    cfg = load_config(write(tmp_path, """
[[connector.mapping]]
application  = "App-A"
profile_name = "UAT-Profile"
group_name   = "UAT Checks"
script_name  = "Check App-A"
"""))
    proj = project_config(cfg, {"id": "p1", "name": "Project One", "excel_path": str(tmp_path / "a.xlsx")})
    assert proj.connector == cfg.connector
