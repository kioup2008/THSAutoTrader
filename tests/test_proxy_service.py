from unittest.mock import MagicMock

import pytest
import requests
from flask import Flask

from src.service.proxy_service import ProxyService


@pytest.fixture
def app_ctx():
    """jsonify() requires an active application context."""
    app = Flask(__name__)
    with app.app_context():
        yield app


@pytest.fixture
def service():
    svc = ProxyService(cache_ttl=10)
    # Replace the real network session with a mock.
    svc.session = MagicMock()
    return svc


def make_request(method="GET", query_string=b"", headers=None, data=b""):
    req = MagicMock()
    req.method = method
    req.query_string = query_string
    req.headers = headers or [("Host", "localhost"), ("Accept", "*/*")]
    req.get_data.return_value = data
    return req


def make_response(content=b"ok", status=200, headers=None, history=None):
    resp = MagicMock()
    resp.content = content
    resp.status_code = status
    resp.headers = headers or {"Content-Type": "application/json"}
    resp.history = history if history is not None else []
    return resp


def test_get_cache_key():
    svc = ProxyService()
    assert svc._get_cache_key("https://x/y", "GET") == "GET:https://x/y"


def test_cache_set_and_get():
    svc = ProxyService(cache_ttl=10)
    svc._set_to_cache("k", {"content": b"v"})
    assert svc._get_from_cache("k") == {"content": b"v"}
    # cache hit counter incremented
    assert svc.stats["cache_hits"] == 1


def test_cache_expiry(monkeypatch):
    svc = ProxyService(cache_ttl=0)  # everything is immediately stale
    svc._set_to_cache("k", {"content": b"v"})
    assert svc._get_from_cache("k") is None
    # expired entry was purged
    assert "k" not in svc.response_cache


def test_cache_eviction_over_limit():
    svc = ProxyService()
    for i in range(1001):
        svc._set_to_cache(f"k{i}", {"content": i})
    # once >1000, half are dropped
    assert len(svc.response_cache) <= 1000


def test_clear_cache():
    svc = ProxyService()
    svc._set_to_cache("k", {"content": b"v"})
    svc.clear_cache()
    assert svc.response_cache == {}


def test_get_stats_hit_rate():
    svc = ProxyService(cache_ttl=10)
    svc.stats["total_requests"] = 4
    svc.stats["cache_hits"] = 1
    stats = svc.get_stats()
    assert stats["cache_hit_rate"] == "25.00%"
    assert stats["cache_size"] == 0
    assert stats["cache_ttl_seconds"] == 10


def test_get_stats_zero_requests():
    svc = ProxyService()
    assert svc.get_stats()["cache_hit_rate"] == "0%"


def test_proxy_request_success_and_caches(service, app_ctx):
    service.session.request.return_value = make_response(content=b"payload", status=200)
    req = make_request()

    resp = service.proxy_request("example.com/api", req)

    assert resp.status_code == 200
    assert resp.get_data() == b"payload"
    assert service.stats["total_requests"] == 1
    # a GET 200 response is cached
    assert service._get_from_cache("GET:https://example.com/api") is not None


def test_proxy_request_builds_url_with_query(service, app_ctx):
    service.session.request.return_value = make_response()
    req = make_request(query_string=b"a=1&b=2")

    service.proxy_request("example.com/api", req)

    called_url = service.session.request.call_args.kwargs["url"]
    assert called_url == "https://example.com/api?a=1&b=2"


def test_proxy_request_cache_hit_short_circuits(service, app_ctx):
    service._set_to_cache(
        "GET:https://example.com/api",
        {"content": b"cached", "status": 200, "headers": {}},
    )
    req = make_request()

    resp = service.proxy_request("example.com/api", req)

    assert resp.get_data() == b"cached"
    # cached branch must not hit the network
    service.session.request.assert_not_called()


def test_proxy_request_excludes_hop_by_hop_headers(service, app_ctx):
    service.session.request.return_value = make_response()
    req = make_request(headers=[("Host", "h"), ("Content-Length", "5"), ("X-Keep", "1")])

    service.proxy_request("example.com/api", req)

    sent_headers = service.session.request.call_args.kwargs["headers"]
    assert "X-Keep" in sent_headers
    assert "Host" not in sent_headers
    assert "Content-Length" not in sent_headers


def test_proxy_request_error_status_counts_failure(service, app_ctx):
    service.session.request.return_value = make_response(status=500)
    resp = service.proxy_request("example.com/api", make_request())
    assert resp.status_code == 500
    assert service.stats["failed_requests"] == 1


def test_proxy_request_counts_retries(service, app_ctx):
    service.session.request.return_value = make_response(history=[MagicMock()])
    service.proxy_request("example.com/api", make_request())
    assert service.stats["retried_requests"] == 1


def test_proxy_request_timeout(service, app_ctx):
    service.session.request.side_effect = requests.exceptions.Timeout()
    body, status = service.proxy_request("example.com/api", make_request())
    assert status == 504
    assert service.stats["failed_requests"] == 1


def test_proxy_request_connection_error(service, app_ctx):
    service.session.request.side_effect = requests.exceptions.ConnectionError("no route")
    body, status = service.proxy_request("example.com/api", make_request())
    assert status == 502


def test_proxy_request_generic_request_exception(service, app_ctx):
    service.session.request.side_effect = requests.exceptions.RequestException("bad")
    body, status = service.proxy_request("example.com/api", make_request())
    assert status == 502


def test_proxy_request_unexpected_exception(service, app_ctx):
    service.session.request.side_effect = ValueError("weird")
    body, status = service.proxy_request("example.com/api", make_request())
    assert status == 500


def test_close_closes_session(service):
    service.close()
    service.session.close.assert_called_once()
