import json
from unittest.mock import AsyncMock

import pytest

from src.service.signaling_server import SignalingServer, WebRTCSignalingService


def make_ws():
    ws = AsyncMock()
    return ws


@pytest.fixture
def server():
    return SignalingServer()


async def test_handle_join_registers_user(server):
    ws = make_ws()
    user_id = await server.handle_join(ws, {"room": "r1", "user": "u1"})

    assert user_id == "u1"
    assert "u1" in server.users
    assert "u1" in server.connections
    assert server.rooms["r1"] == {"u1"}
    # a brand new user is told about an (empty) room-users list
    sent = json.loads(ws.send.call_args[0][0])
    assert sent["type"] == "room-users"
    assert sent["users"] == []


async def test_handle_join_duplicate_user_rejected(server):
    ws1 = make_ws()
    await server.handle_join(ws1, {"room": "r1", "user": "u1"})

    ws2 = make_ws()
    result = await server.handle_join(ws2, {"room": "r1", "user": "u1"})

    assert result is None
    err = json.loads(ws2.send.call_args[0][0])
    assert err["type"] == "error"


async def test_handle_join_notifies_existing_users(server):
    ws1 = make_ws()
    await server.handle_join(ws1, {"room": "r1", "user": "u1"})
    ws1.send.reset_mock()

    ws2 = make_ws()
    await server.handle_join(ws2, {"room": "r1", "user": "u2"})

    # existing user u1 is notified that u2 joined
    broadcast = json.loads(ws1.send.call_args[0][0])
    assert broadcast["type"] == "user-joined"
    assert broadcast["user"] == "u2"


async def test_handle_message_forwards_to_target(server):
    ws1, ws2 = make_ws(), make_ws()
    await server.handle_join(ws1, {"room": "r1", "user": "u1"})
    await server.handle_join(ws2, {"room": "r1", "user": "u2"})
    ws2.send.reset_mock()

    await server.handle_message("u1", {"type": "offer", "target": "u2", "sdp": "x"})

    fwd = json.loads(ws2.send.call_args[0][0])
    assert fwd["type"] == "offer"
    assert fwd["from"] == "u1"
    assert fwd["sdp"] == "x"


async def test_handle_message_unknown_target_noop(server):
    ws1 = make_ws()
    await server.handle_join(ws1, {"room": "r1", "user": "u1"})
    # target does not exist; should not raise
    await server.handle_message("u1", {"type": "offer", "target": "ghost"})


async def test_handle_message_unknown_type_noop(server):
    ws1 = make_ws()
    await server.handle_join(ws1, {"room": "r1", "user": "u1"})
    await server.handle_message("u1", {"type": "banana", "target": "u1"})


async def test_handle_disconnect_removes_user_and_empty_room(server):
    ws1 = make_ws()
    await server.handle_join(ws1, {"room": "r1", "user": "u1"})

    await server.handle_disconnect("u1")

    assert "u1" not in server.users
    assert "u1" not in server.connections
    assert "r1" not in server.rooms


async def test_handle_disconnect_keeps_room_with_others(server):
    ws1, ws2 = make_ws(), make_ws()
    await server.handle_join(ws1, {"room": "r1", "user": "u1"})
    await server.handle_join(ws2, {"room": "r1", "user": "u2"})

    await server.handle_disconnect("u1")

    assert server.rooms["r1"] == {"u2"}


async def test_send_to_user_unknown_is_safe(server):
    # No connection registered; must not raise.
    await server.send_to_user("nobody", {"type": "ping"})


async def test_broadcast_excludes_user(server):
    ws1, ws2 = make_ws(), make_ws()
    await server.handle_join(ws1, {"room": "r1", "user": "u1"})
    await server.handle_join(ws2, {"room": "r1", "user": "u2"})
    ws1.send.reset_mock()
    ws2.send.reset_mock()

    await server.broadcast_to_room("r1", {"type": "hi"}, exclude_user="u1")

    ws1.send.assert_not_called()
    ws2.send.assert_called_once()


async def test_send_error(server):
    ws = make_ws()
    await server.send_error(ws, "bad")
    payload = json.loads(ws.send.call_args[0][0])
    assert payload["type"] == "error"
    assert payload["message"] == "bad"


async def test_get_stats(server):
    ws1, ws2 = make_ws(), make_ws()
    await server.handle_join(ws1, {"room": "r1", "user": "u1"})
    await server.handle_join(ws2, {"room": "r2", "user": "u2"})

    stats = server.get_stats()
    assert stats["total_users"] == 2
    assert stats["total_rooms"] == 2
    assert stats["rooms"] == {"r1": 1, "r2": 1}


def test_service_get_stats_delegates():
    service = WebRTCSignalingService()
    assert service.get_stats() == {"total_users": 0, "total_rooms": 0, "rooms": {}}
