from unittest.mock import MagicMock

import pytest

from src.service.trading_service import TradingService


@pytest.fixture
def service():
    svc = TradingService()
    svc.window_service = MagicMock()
    svc.model = MagicMock()
    svc.logger = MagicMock()
    svc.model.get_trading_app.return_value = "C:\\ths\\xiadan.exe"
    svc.window_service.get_target_window.return_value = MagicMock()
    return svc


@pytest.mark.parametrize(
    "cancel_type,expected_id",
    [("A", 30001), ("X", 30002), ("C", 30003), (None, 30001), ("unknown", 30001)],
)
def test_cancel_all_orders_control_id(service, cancel_type, expected_id):
    assert service.cancel_all_orders(cancel_type) is True

    window = service.window_service.get_target_window.return_value
    service.window_service.click_element.assert_called_once_with(window, expected_id)


def test_cancel_all_orders_activates_and_refreshes(service):
    service.cancel_all_orders("A")

    service.window_service.activate_window.assert_called_once_with("C:\\ths\\xiadan.exe")
    sent_keys = [c.args[0] for c in service.window_service.send_key.call_args_list]
    assert "F5" in sent_keys
    assert "F3" in sent_keys


def test_cancel_all_orders_raises_and_logs_on_failure(service):
    service.window_service.activate_window.side_effect = RuntimeError("no window")

    with pytest.raises(Exception) as exc:
        service.cancel_all_orders("A")

    assert "撤单操作失败" in str(exc.value)
    assert service.logger.add_log.called
