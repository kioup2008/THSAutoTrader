import re
from unittest.mock import MagicMock

import pytest

from src.util.logger import Logger


@pytest.fixture(autouse=True)
def _logs_in_tmp(tmp_path, monkeypatch):
    """Keep the ``app.log`` file the logger creates inside a temp dir."""
    monkeypatch.chdir(tmp_path)


def test_singleton_identity():
    assert Logger() is Logger()
    assert Logger.get_instance() is Logger()


def test_add_log_caches_message():
    logger = Logger()
    logger.add_log("hello")
    assert "hello" in logger.log_cache


def test_cache_is_bounded():
    logger = Logger()
    for i in range(Logger.MAX_CACHE_SIZE + 50):
        logger.add_log(f"msg-{i}")
    assert len(logger.log_cache) == Logger.MAX_CACHE_SIZE
    # oldest entries were evicted
    assert "msg-0" not in logger.log_cache
    assert f"msg-{Logger.MAX_CACHE_SIZE + 49}" in logger.log_cache


def test_add_log_writes_to_ui_when_bound():
    logger = Logger()
    widget = MagicMock()
    logger.bind_ui(widget)
    logger.add_log("live message")
    # config called to toggle editable state, insert writes the text
    assert widget.insert.called
    written = widget.insert.call_args[0][1]
    assert "live message" in written


def test_bind_ui_replays_cached_logs():
    logger = Logger()
    logger.add_log("first")
    logger.add_log("second")

    widget = MagicMock()
    logger.bind_ui(widget)

    replayed = "".join(call.args[1] for call in widget.insert.call_args_list)
    assert "first" in replayed
    assert "second" in replayed


def test_write_to_ui_swallows_exceptions(capsys):
    logger = Logger()
    widget = MagicMock()
    widget.config.side_effect = RuntimeError("widget destroyed")
    logger.ui_handler = widget
    # should not raise
    logger.add_log("boom")
    captured = capsys.readouterr()
    assert "UI日志写入失败" in captured.out


def test_timestamp_format():
    logger = Logger()
    ts = logger._timestamp()
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", ts)
