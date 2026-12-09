import sqlite3
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
import requests


@pytest.fixture
def client(live_server):
    base, db_path = live_server

    class Client:
        def post(self, path, data, key=None):
            headers = {"Idempotency-Key": key} if key else {}
            return requests.post(base + path, json=data, headers=headers, timeout=5)

        def agent(self, name="agent-a"):
            response = self.post("/api/agents", {"id": name})
            assert response.status_code == 201, response.text
            return response.json()

        def call(self, caller="+12025550101", key=None):
            response = self.post(
                "/api/calls", {"caller": caller}, key or str(uuid.uuid4())
            )
            assert response.status_code == 201, response.text
            return response.json()

        def action(self, call, action):
            return self.post(f"/api/calls/{call['id']}/{action}", {})

        def state(self):
            response = requests.get(base + "/api/state", timeout=5)
            assert response.status_code == 200
            return response.json()

    result = Client()
    result.base, result.db_path = base, db_path
    return result


def assert_call_contract(call):
    assert set(call) == {"seq", "id", "caller", "status", "agent_id", "idempotency_key"}
    assert isinstance(call["seq"], int) and call["seq"] > 0
    assert str(uuid.UUID(call["id"])) == call["id"]
    assert call["status"] in {"queued", "ringing", "active", "ended"}
    if call["status"] in {"ringing", "active"}:
        assert isinstance(call["agent_id"], str)


def test_health_and_empty_state(client):
    response = requests.get(client.base + "/api/health", timeout=5)
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert client.state() == {"agents": [], "calls": []}


def test_incoming_call_without_agents_waits(client):
    call = client.call()
    assert_call_contract(call)
    assert call["status"] == "queued"
    assert call["agent_id"] is None


def test_adding_agent_dispatches_waiting_call(client):
    call = client.call()
    agent = client.agent()
    assert agent["state"] == "busy"
    assert client.state()["calls"][0]["id"] == call["id"]
    assert client.state()["calls"][0]["status"] == "ringing"


def test_call_lifecycle_and_sql_consistency(client):
    client.agent()
    call = client.call()
    assert_call_contract(call)
    assert call["status"] == "ringing"
    assert call["agent_id"] == "agent-a"
    answered = client.action(call, "answer")
    assert answered.status_code == 200
    assert answered.json()["status"] == "active"
    ended = client.action(call, "end")
    assert ended.status_code == 200
    assert ended.json()["status"] == "ended"
    with sqlite3.connect(client.db_path) as db:
        assert db.execute(
            "SELECT state FROM agents WHERE id=?", ("agent-a",)
        ).fetchone() == ("available",)
        assert db.execute(
            "SELECT status,agent_id FROM calls WHERE id=?", (call["id"],)
        ).fetchone() == ("ended", "agent-a")
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_fifo_routes_oldest_waiting_call(client):
    client.agent()
    first = client.call()
    second = client.call("+12025550102")
    third = client.call("+12025550103")
    assert client.action(first, "end").status_code == 200
    calls = {call["id"]: call for call in client.state()["calls"]}
    assert calls[second["id"]]["status"] == "ringing"
    assert calls[third["id"]]["status"] == "queued"


def test_cancelled_waiting_call_is_skipped(client):
    client.agent()
    first = client.call()
    cancelled = client.call("+12025550102")
    next_call = client.call("+12025550103")
    assert client.action(cancelled, "end").status_code == 200
    assert client.state()["agents"][0]["state"] == "busy"
    assert client.action(first, "end").status_code == 200
    calls = {call["id"]: call for call in client.state()["calls"]}
    assert calls[next_call["id"]]["status"] == "ringing"
    assert calls[cancelled["id"]]["status"] == "ended"


def test_retried_end_does_not_free_agent_for_another_live_call(client):
    client.agent()
    first, second, third = client.call(), client.call(), client.call()
    assert client.action(first, "end").status_code == 200
    assert client.action(first, "end").status_code == 200
    state = client.state()
    assert state["agents"][0]["state"] == "busy"
    calls = {call["id"]: call for call in state["calls"]}
    assert calls[second["id"]]["status"] == "ringing"
    assert calls[third["id"]]["status"] == "queued"


def test_idempotent_incoming_retry_creates_one_call(client):
    first = client.call(key="retry-key")
    retried = client.post("/api/calls", {"caller": "+12025550101"}, "retry-key")
    assert retried.status_code == 200
    assert retried.json()["id"] == first["id"]
    assert len(client.state()["calls"]) == 1


def test_reused_idempotency_key_with_new_payload_conflicts(client):
    client.call(key="retry-key")
    response = client.post("/api/calls", {"caller": "+12025550102"}, "retry-key")
    assert response.status_code == 409
    assert len(client.state()["calls"]) == 1


def test_simultaneous_incoming_calls_cannot_share_one_agent(client):
    client.agent()
    ready = threading.Barrier(2)

    def make_call(caller):
        ready.wait(timeout=5)
        return client.call(caller)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(make_call, ["+12025550101", "+12025550102"]))
    assert sorted(call["status"] for call in results) == ["queued", "ringing"]
    with sqlite3.connect(client.db_path) as db:
        live = db.execute(
            "SELECT agent_id,COUNT(*) FROM calls WHERE status IN ('ringing','active') GROUP BY agent_id"
        ).fetchall()
        assert live == [("agent-a", 1)]


def test_available_agents_are_used_in_round_robin_order(client):
    client.agent("agent-a")
    client.agent("agent-b")
    assigned = []
    for _ in range(4):
        call = client.call()
        assigned.append(call["agent_id"])
        assert client.action(call, "end").status_code == 200
    assert assigned == ["agent-a", "agent-b", "agent-a", "agent-b"]


@pytest.mark.parametrize("caller", ["", "123", "abc1234567", "+1234567890123456", None])
def test_invalid_caller_is_rejected_without_creating_data(client, caller):
    response = client.post("/api/calls", {"caller": caller}, "input-test")
    assert response.status_code == 400
    assert "error" in response.json()
    assert client.state()["calls"] == []


def test_idempotency_key_is_required(client):
    response = client.post("/api/calls", {"caller": "+12025550101"})
    assert response.status_code == 400
    assert client.state()["calls"] == []


def test_queued_call_cannot_be_answered(client):
    response = client.action(client.call(), "answer")
    assert response.status_code == 409
    assert client.state()["calls"][0]["status"] == "queued"


def test_ended_call_cannot_be_answered(client):
    client.agent()
    call = client.call()
    assert client.action(call, "end").status_code == 200
    assert client.action(call, "answer").status_code == 409


def test_answer_retry_is_idempotent(client):
    client.agent()
    call = client.call()
    assert client.action(call, "answer").status_code == 200
    assert client.action(call, "answer").json()["status"] == "active"
    assert len(client.state()["calls"]) == 1


def test_unknown_call_returns_404(client):
    response = client.post("/api/calls/missing/end", {})
    assert response.status_code == 404


def test_duplicate_agent_returns_409(client):
    client.agent()
    response = client.post("/api/agents", {"id": "agent-a"})
    assert response.status_code == 409
    assert len(client.state()["agents"]) == 1


@pytest.mark.parametrize("payload", ["{", "[]"])
def test_invalid_json_body_is_rejected(client, payload):
    response = requests.post(
        client.base + "/api/calls",
        data=payload,
        headers={"Content-Type": "application/json"},
        timeout=5,
    )
    assert response.status_code == 400
    assert client.state()["calls"] == []


def test_unsupported_content_type_returns_415(client):
    response = requests.post(
        client.base + "/api/calls", data="caller=1234567", timeout=5
    )
    assert response.status_code == 415


def test_oversized_body_returns_413(client):
    response = requests.post(
        client.base + "/api/calls",
        data="x" * 16385,
        headers={"Content-Type": "application/json"},
        timeout=5,
    )
    assert response.status_code == 413
