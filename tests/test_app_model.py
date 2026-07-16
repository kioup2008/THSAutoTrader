import json
import os

import pytest

from src.models.app_model import AppModel


@pytest.fixture
def in_tmp_cwd(tmp_path, monkeypatch):
    """Run each test in an isolated working directory."""
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_load_config_defaults_when_missing(in_tmp_cwd):
    model = AppModel()
    assert model.get_target_app() == "D:\\同花顺软件\\同花顺\\hexin.exe"
    assert model.get_window_monitor_config() == {"enabled": True, "check_interval": 5}


def test_load_config_merges_missing_defaults(in_tmp_cwd):
    os.makedirs("config", exist_ok=True)
    with open("config/app_config.json", "w") as f:
        json.dump({"default_app_path": "C:\\custom\\hexin.exe"}, f)

    model = AppModel()
    assert model.get_target_app() == "C:\\custom\\hexin.exe"
    # window_monitor was missing and should be back-filled from defaults
    assert model.get_window_monitor_config() == {"enabled": True, "check_interval": 5}


def test_load_config_merges_missing_sub_keys(in_tmp_cwd):
    os.makedirs("config", exist_ok=True)
    with open("config/app_config.json", "w") as f:
        json.dump({"window_monitor": {"enabled": False}}, f)

    model = AppModel()
    cfg = model.get_window_monitor_config()
    assert cfg["enabled"] is False
    # missing sub-key filled from default
    assert cfg["check_interval"] == 5


def test_set_target_app_persists(in_tmp_cwd):
    model = AppModel()
    model.set_target_app("E:\\ths\\hexin.exe")

    assert model.get_target_app() == "E:\\ths\\hexin.exe"
    with open("config/app_config.json") as f:
        saved = json.load(f)
    assert saved["default_app_path"] == "E:\\ths\\hexin.exe"


def test_get_trading_app_uses_sibling_directory(in_tmp_cwd):
    model = AppModel()
    model.set_target_app(os.path.join("some", "dir", "hexin.exe"))
    assert model.get_trading_app() == os.path.join("some", "dir", "xiadan.exe")


def test_get_trading_app_none_when_no_app(in_tmp_cwd):
    model = AppModel()
    model._config["default_app_path"] = None
    assert model.get_trading_app() is None


def test_static_dir_getters(in_tmp_cwd):
    model = AppModel()
    assert model.get_cache_dir() == "cache/"
    assert model.get_tesseract_dir() == "Tesseract-OCR/"


def test_set_window_monitor_enabled_persists(in_tmp_cwd):
    model = AppModel()
    model.set_window_monitor_enabled(False)
    assert model.get_window_monitor_config()["enabled"] is False

    with open("config/app_config.json") as f:
        saved = json.load(f)
    assert saved["window_monitor"]["enabled"] is False


def test_set_window_monitor_enabled_creates_key(in_tmp_cwd):
    model = AppModel()
    del model._config["window_monitor"]
    model.set_window_monitor_enabled(True)
    assert model._config["window_monitor"] == {"enabled": True}
