from unittest.mock import MagicMock

import pytest

from src.service import flask_service as flask_module
from src.service.flask_service import FlaskApp


@pytest.fixture
def controller():
    return MagicMock()


@pytest.fixture
def client(controller, monkeypatch):
    # Avoid real sleeping between simulated GUI actions.
    monkeypatch.setattr(flask_module.time, "sleep", lambda *a, **k: None)
    app = FlaskApp(controller=controller)
    app.window_service = MagicMock()
    app.app.config.update(TESTING=True)
    test_client = app.app.test_client()
    test_client.flask_app = app  # expose for assertions
    return test_client


def test_health(client):
    resp = client.get("/health")
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["status"] == "success"
    assert "timestamp" in body


def test_balance_success(client, controller):
    controller.get_balance.return_value = {"可用金额": "100"}
    resp = client.get("/balance")
    assert resp.status_code == 200
    assert resp.get_json()["data"] == {"可用金额": "100"}


def test_balance_error(client, controller):
    controller.get_balance.side_effect = RuntimeError("no window")
    resp = client.get("/balance")
    assert resp.status_code == 500
    assert resp.get_json()["status"] == "error"


def test_position_success(client, controller):
    controller.get_position.return_value = [{"code": "1"}]
    resp = client.get("/position")
    assert resp.get_json()["data"] == [{"code": "1"}]


def test_position_error(client, controller):
    controller.get_position.side_effect = RuntimeError("x")
    assert client.get("/position").status_code == 500


def test_today_trades_success(client, controller):
    controller.get_today_trades.return_value = []
    assert client.get("/today_trades").get_json()["status"] == "success"


def test_today_trades_error(client, controller):
    controller.get_today_trades.side_effect = RuntimeError("x")
    assert client.get("/today_trades").status_code == 500


def test_current_page_success(client, controller):
    controller.get_current_page.return_value = {"title": "THS"}
    assert client.get("/current_page").get_json()["data"] == {"title": "THS"}


def test_current_page_error(client, controller):
    controller.get_current_page.side_effect = RuntimeError("x")
    assert client.get("/current_page").status_code == 500


def test_click_missing_params(client):
    resp = client.get("/click")
    assert resp.status_code == 400


def test_click_invalid_params(client):
    resp = client.get("/click?x=abc&y=10")
    assert resp.status_code == 400


def test_click_success(client, controller):
    resp = client.get("/click?x=100&y=200")
    assert resp.status_code == 200
    controller.handle_activate_window.assert_called_once()


def test_send_key(client):
    resp = client.get("/send_key?key=F5")
    assert resp.get_json()["status"] == "success"
    client.flask_app.window_service.send_key.assert_called_once_with("F5")


def test_xiadan_missing_code(client):
    assert client.get("/xiadan?status=1").get_json()["message"] == "code不能为空"


def test_xiadan_missing_status(client):
    body = client.get("/xiadan?code=600000").get_json()
    assert "status不能为空" in body["message"]


def test_xiadan_buy(client):
    ws = client.flask_app.window_service
    resp = client.get("/xiadan?code=600000&status=1")
    assert resp.get_json()["status"] == "success"
    sent = ws.send_key.call_args[0][0]
    assert sent == "600000 ENTER 21 ENTER"


def test_xiadan_sell(client):
    ws = client.flask_app.window_service
    client.get("/xiadan?code=600000&status=2")
    assert ws.send_key.call_args[0][0] == "600000 ENTER 23 ENTER"


def test_xiadan_with_amount(client):
    ws = client.flask_app.window_service
    window = MagicMock()
    ws.get_target_window.return_value = window
    client.get("/xiadan?code=600000&status=1&amount=100")
    ws.input_text_to_element.assert_called_once_with(window, 1034, "100")


def test_cancel_all_orders_invalid_type(client):
    resp = client.get("/cancel_all_orders?type=Z")
    assert resp.status_code == 400


def test_cancel_all_orders_success(client, controller):
    controller.handle_cancel_all_orders.return_value = True
    resp = client.get("/cancel_all_orders?type=X")
    body = resp.get_json()
    assert body["status"] == "success"
    assert body["data"]["operation"] == "撤买"
    assert body["data"]["type"] == "X"


def test_cancel_all_orders_default_type(client, controller):
    controller.handle_cancel_all_orders.return_value = True
    body = client.get("/cancel_all_orders").get_json()
    assert body["data"]["type"] == "A"


def test_cancel_all_orders_failure(client, controller):
    controller.handle_cancel_all_orders.return_value = False
    body = client.get("/cancel_all_orders?type=C").get_json()
    assert body["status"] == "error"


def test_confirm_order_invalid_position_value(client):
    resp = client.get("/confirm_order?position=9")
    assert resp.status_code == 400


def test_confirm_order_non_numeric_position(client):
    resp = client.get("/confirm_order?position=abc")
    assert resp.status_code == 400


def test_confirm_order_no_window(client):
    client.flask_app.window_service.get_target_window.return_value = None
    resp = client.get("/confirm_order")
    assert resp.status_code == 500
    assert "未找到下单确认弹窗" in resp.get_json()["message"]


def test_confirm_order_no_available_element(client):
    ws = client.flask_app.window_service
    ws.get_target_window.return_value = MagicMock()
    ws.find_element_in_window.return_value = None
    resp = client.get("/confirm_order")
    assert resp.status_code == 500
    assert "未找到可用数量元素" in resp.get_json()["message"]


def test_confirm_order_zero_available(client):
    ws = client.flask_app.window_service
    ws.get_target_window.return_value = MagicMock()
    el = MagicMock()
    el.window_text.return_value = "0"
    ws.find_element_in_window.return_value = el
    resp = client.get("/confirm_order")
    assert resp.status_code == 400
    assert "可用数量为0" in resp.get_json()["message"]


def test_confirm_order_full_position(client):
    ws = client.flask_app.window_service
    ws.get_target_window.return_value = MagicMock()
    el = MagicMock()
    el.window_text.return_value = "10000"
    ws.find_element_in_window.return_value = el
    body = client.get("/confirm_order").get_json()
    assert body["status"] == "success"
    assert body["data"]["available_amount"] == 10000
    assert body["data"]["order_amount"] == 10000
    assert body["data"]["position"] is None


def test_confirm_order_with_position(client):
    ws = client.flask_app.window_service
    ws.get_target_window.return_value = MagicMock()
    el = MagicMock()
    el.window_text.return_value = "10000"
    ws.find_element_in_window.return_value = el
    body = client.get("/confirm_order?position=2").get_json()
    assert body["status"] == "success"
    # 10000 // 2 // 100 * 100 = 5000
    assert body["data"]["order_amount"] == 5000
    assert body["data"]["position"] == 2


def test_confirm_order_amount_below_100(client):
    ws = client.flask_app.window_service
    ws.get_target_window.return_value = MagicMock()
    el = MagicMock()
    el.window_text.return_value = "100"
    ws.find_element_in_window.return_value = el
    # 100 // 4 // 100 * 100 = 0 -> below 100 股
    resp = client.get("/confirm_order?position=4")
    assert resp.status_code == 400
    assert "小于100股" in resp.get_json()["message"]


def test_confirm_order_bad_amount_format(client):
    ws = client.flask_app.window_service
    ws.get_target_window.return_value = MagicMock()
    el = MagicMock()
    el.window_text.return_value = "abc"
    ws.find_element_in_window.return_value = el
    resp = client.get("/confirm_order")
    assert resp.status_code == 500
    assert "可用数量格式错误" in resp.get_json()["message"]


def test_proxy_stats(client):
    resp = client.get("/proxy/stats")
    body = resp.get_json()
    assert body["status"] == "success"
    assert "total_requests" in body["data"]


def test_add_route_registers_handler(client):
    app = client.flask_app
    app.add_route("/echo", lambda data: {"echoed": True})
    resp = app.app.test_client().get("/echo")
    assert resp.get_json() == {"echoed": True}
