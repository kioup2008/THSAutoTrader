from unittest.mock import MagicMock

import pytest

from src.service.position_service import PositionService
from src.controller.automation_controller import AutomationController


@pytest.fixture
def controller(monkeypatch):
    monkeypatch.setattr(PositionService, "_ocr_warmed_up", True)
    ctrl = AutomationController()
    ctrl.model = MagicMock()
    ctrl.window_service = MagicMock()
    ctrl.position_service = MagicMock()
    ctrl.trading_service = MagicMock()
    ctrl.logger = MagicMock()
    return ctrl


def test_handle_activate_window_success(controller):
    controller.model.get_target_app.return_value = "app.exe"
    controller.window_service.activate_window.return_value = 4242
    assert controller.handle_activate_window() == 4242
    controller.window_service.activate_window.assert_called_once_with("app.exe")


def test_handle_activate_window_reraises(controller):
    controller.window_service.activate_window.side_effect = RuntimeError("boom")
    with pytest.raises(RuntimeError):
        controller.handle_activate_window()
    assert controller.logger.add_log.called


def test_handle_send_key_activates_first(controller):
    controller.window_service.activate_window.return_value = 1
    controller.handle_send_key("F5")
    controller.window_service.send_key.assert_called_once_with("F5")


def test_handle_click_swallows_errors(controller):
    controller.window_service.click_element.side_effect = RuntimeError("x")
    # Should not raise
    controller.handle_click()
    assert controller.logger.add_log.called


def test_get_position_delegates(controller):
    controller.window_service.activate_window.return_value = 1
    controller.position_service.get_position.return_value = ["pos"]
    assert controller.get_position() == ["pos"]


def test_get_balance_delegates(controller):
    controller.window_service.activate_window.return_value = 1
    controller.position_service.get_balance.return_value = {"a": 1}
    assert controller.get_balance() == {"a": 1}


def test_get_today_trades_delegates(controller):
    controller.window_service.activate_window.return_value = 1
    controller.position_service.get_today_trades.return_value = ["t"]
    assert controller.get_today_trades() == ["t"]


def test_handle_cancel_all_orders_delegates(controller):
    controller.trading_service.cancel_all_orders.return_value = True
    assert controller.handle_cancel_all_orders("X") is True
    controller.trading_service.cancel_all_orders.assert_called_once_with("X")


def test_handle_cancel_all_orders_reraises(controller):
    controller.trading_service.cancel_all_orders.side_effect = RuntimeError("fail")
    with pytest.raises(RuntimeError):
        controller.handle_cancel_all_orders("A")


def test_get_current_page(controller):
    controller.window_service.activate_window.return_value = 99
    controller.window_service.get_window_info.return_value = {"title": "THS"}
    assert controller.get_current_page() == {"title": "THS"}
    controller.window_service.get_window_info.assert_called_once_with(99)


def test_get_current_page_reraises(controller):
    controller.window_service.activate_window.side_effect = RuntimeError("no")
    with pytest.raises(RuntimeError):
        controller.get_current_page()
