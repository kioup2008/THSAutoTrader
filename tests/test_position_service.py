from unittest.mock import MagicMock

import pytest

from src.service import position_service as ps_module
from src.service.position_service import PositionService


@pytest.fixture
def service(monkeypatch):
    # Skip the background OCR warm-up thread for deterministic tests.
    monkeypatch.setattr(PositionService, "_ocr_warmed_up", True)
    svc = PositionService()
    svc.window_service = MagicMock()
    svc.model = MagicMock()
    svc.logger = MagicMock()
    return svc


def test_clean_digits(service):
    assert service._clean_digits("a1b2c3") == "123"
    assert service._clean_digits("no digits") == ""
    assert service._clean_digits("100 股") == "100"


def test_format_hold_data_parses_rows(service):
    table = "证券代码\t证券名称\t股票余额\n002229\t鸿博股份\t3300\n600000\t浦发银行\t100"
    result = service._format_hold_data(table)
    assert result == [
        {"证券代码": "002229", "证券名称": "鸿博股份", "股票余额": "3300"},
        {"证券代码": "600000", "证券名称": "浦发银行", "股票余额": "100"},
    ]


def test_format_hold_data_skips_mismatched_rows(service):
    table = "a\tb\tc\n1\t2\t3\n4\t5"  # second row has too few columns
    result = service._format_hold_data(table)
    assert result == [{"a": "1", "b": "2", "c": "3"}]


def test_format_hold_data_empty(service):
    assert service._format_hold_data("") == []
    assert service._format_hold_data("only header") == []


def test_get_captcha_image_path(service, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    service.model.get_cache_dir.return_value = "cache/"
    path = service._get_captcha_image_path()
    assert path.endswith("image.png")
    assert (tmp_path / "cache").is_dir()


def test_click_button_found(service):
    button = MagicMock()
    service.window_service.find_element_in_window.return_value = button
    assert service._click_button(MagicMock(), 1) is True
    button.click.assert_called_once()


def test_click_button_missing(service):
    service.window_service.find_element_in_window.return_value = None
    assert service._click_button(MagicMock(), 1) is False


def test_verify_captcha_input_success_when_no_input_box(service):
    service.window_service.find_element_in_window.return_value = None
    assert service._verify_captcha_input(MagicMock()) is True


def test_verify_captcha_input_failure_when_box_present(service):
    service.window_service.find_element_in_window.return_value = MagicMock()
    assert service._verify_captcha_input(MagicMock()) is False


def test_get_clipboard_data_formats(service):
    service.window_service.get_clipboard.return_value = "code\tname\n1\tfoo"
    assert service._get_clipboard_data() == [{"code": "1", "name": "foo"}]


def test_recognize_image_with_ocr_success(service, monkeypatch):
    monkeypatch.setattr(ps_module.Image, "open", lambda p: object())
    monkeypatch.setattr(ps_module.pytesseract, "image_to_string", lambda *a, **k: "12 3x")
    assert service._recognize_image_with_ocr("x.png") == "123"


def test_recognize_image_with_ocr_failure_returns_empty(service, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("cannot open")

    monkeypatch.setattr(ps_module.Image, "open", boom)
    assert service._recognize_image_with_ocr("x.png") == ""


def test_get_position_raises_when_activate_fails(service):
    service.model.get_trading_app.return_value = "x"
    service.window_service.activate_window.side_effect = RuntimeError("closed")
    with pytest.raises(Exception) as exc:
        service.get_position()
    assert "激活窗口失败" in str(exc.value)


def test_get_position_no_window(service):
    service.window_service.get_target_window.return_value = None
    with pytest.raises(Exception) as exc:
        service.get_position()
    assert "未找到交易窗口" in str(exc.value)


def test_get_position_no_captcha_returns_clipboard(service):
    window = MagicMock()
    service.window_service.get_target_window.return_value = window
    # No captcha image element -> read clipboard directly.
    service.window_service.find_element_in_window.return_value = None
    service.window_service.get_clipboard.return_value = "code\tname\n1\tfoo"

    result = service.get_position()
    assert result == [{"code": "1", "name": "foo"}]


def test_get_balance_maps_fields(service):
    window = MagicMock()
    service.window_service.get_target_window.return_value = window

    def make_el(cid, text):
        el = MagicMock()
        el.control_id.return_value = cid
        el.window_text.return_value = text
        return el

    service.window_service.find_element_in_window.return_value = [
        make_el(1012, "59459.35"),
        make_el(1016, "59459.35"),
    ]

    result = service.get_balance()
    assert result["资金余额"] == "59459.35"
    assert result["可用金额"] == "59459.35"
    # a field with no matching element resolves to None
    assert result["总资产"] is None
