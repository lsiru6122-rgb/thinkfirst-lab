import asyncio
import os
import time
from uuid import uuid4

import pytest
from redis import Redis
from redis.exceptions import ConnectionError as RedisConnectionError
from test_api import new_session, new_student, run

from app.errors import AppError
from app.services.tutor_state import GateState, RedisGate

pytestmark = pytest.mark.anyio
REDIS_URL = os.environ.get("THINKFIRST_TEST_REDIS_URL", "")


async def operation(client, headers, session, mode, request_id=None, **fields):
    return await client.post(
        f"/api/sessions/{session}/{mode}", headers=headers, json={"request_id": request_id or str(uuid4()), **fields},
    )


async def test_tutor_unavailable_keeps_the_run_and_initial_stage(client):
    headers = await new_student(client)
    session = await new_session(client, headers)
    result = await run(client, headers, session, "def broken(")
    assert result.status_code == 200
    hint = await operation(client, headers, session, "hint", run_id=result.json()["run_id"])
    assert hint.status_code == 503 and hint.json()["code"] == "TUTOR_UNAVAILABLE"
    current = await client.get(f"/api/sessions/{session}/tutor", headers=headers)
    assert current.json()["stage"] == "L1" and current.json()["hint"] is None
    history = await client.get(f"/api/sessions/{session}/history", headers=headers)
    assert len(history.json()["events"]) == 1 and history.json()["learning_events"] == []


def test_redis_transition_connection_failure_is_a_retryable_service_error(monkeypatch):
    gate = RedisGate("")

    def disconnected(**_kwargs):
        raise RedisConnectionError("test connection interrupted")

    monkeypatch.setattr(gate, "transition", disconnected)
    with pytest.raises(AppError) as failure:
        gate.apply("fixture", GateState(verified=True), "advance", 0)
    assert (failure.value.status_code, failure.value.code) == (503, "TUTOR_UNAVAILABLE")


@pytest.mark.skipif(not REDIS_URL, reason="requires isolated Redis integration server")
async def test_tutor_cooldown_replay_and_atomic_advance_survive_restart(open_client):
    async with open_client(redis_url=REDIS_URL) as client:
        owner = await new_student(client)
        other = await new_student(client)
        session = await new_session(client, owner)
        path = f"/api/sessions/{session}/tutor"
        evidence = await run(client, owner, session, "def broken(")
        run_id = evidence.json()["run_id"]
        assert (await operation(client, owner, session, "advance", version=0)).status_code == 409
        key = str(uuid4())
        response = await operation(client, owner, session, "hint", request_id=key, run_id=run_id)
        assert response.status_code == 200, response.text
        initial = response.json()
        assert initial["stage"] == "L1" and initial["source"] == "rules"
        assert {"answer", "expected", "actual"}.isdisjoint(initial["hint"])
        assert (await operation(client, owner, session, "hint", request_id=key, run_id=run_id)).json() == initial
        assert (await operation(client, other, session, "hint", run_id=run_id)).status_code == 403
        wrong_key = str(uuid4())
        predicted = {"prediction_id": initial["prediction_id"]}
        wrong = await operation(client, owner, session, "verify", wrong_key, **predicted, answer="-1")
        assert wrong.json()["correct"] is False and wrong.json()["stage"] == "L1"
        deadline = wrong.json()["cooldown_until"]
        assert 13_000 < deadline - time.time() * 1000 <= 15_000
        assert (await operation(client, owner, session, "verify", wrong_key, **predicted, answer="-1")).json() == wrong.json()
        assert (await operation(client, owner, session, "verify", **predicted, answer="0")).status_code == 429
        assert (await operation(client, owner, session, "advance", version=wrong.json()["version"])).status_code == 409

    # Remove only the ephemeral Redis key for this test. The SQLite snapshot is durable.
    with Redis.from_url(REDIS_URL) as redis:
        redis.delete(f"thinkfirst:tutor:{session}")
    async with open_client(redis_url=REDIS_URL) as restarted:
        assert (await restarted.get(path, headers=owner)).json()["cooldown_until"] == deadline
        assert (await operation(restarted, owner, session, "verify", **predicted, answer="0")).status_code == 429
        await asyncio.sleep(max(0, deadline / 1000 - time.time()) + 0.15)
        verified = await operation(restarted, owner, session, "verify", **predicted, answer="0")
        assert verified.json()["can_advance"] and verified.json()["stage"] == "L1"
        version = verified.json()["version"]
        async with open_client() as unavailable:
            halted = await operation(unavailable, owner, session, "advance", version=version)
            assert halted.status_code == 503 and halted.json()["code"] == "TUTOR_UNAVAILABLE"
            state = (await unavailable.get(path, headers=owner)).json()
            assert state["version"] == version and state["stage"] == "L1" and state["verified"]

        concurrent = await asyncio.gather(*[operation(restarted, owner, session, "advance", version=version) for _ in range(2)])
        assert sorted(result.status_code for result in concurrent) == [200, 409]
        assert (await restarted.get(path, headers=owner)).json()["stage"] == "L2"
        assert (await operation(restarted, owner, session, "verify", **predicted, answer="0")).status_code == 409
        history = await restarted.get(f"/api/sessions/{session}/history", headers=owner)
        events = history.json()["learning_events"]
        assert [event["kind"] for event in events] == ["advance", "verify", "verify", "hint"]
        assert [event["first_attempt"] for event in events if event["kind"] == "verify"] == [False, True]
        assert (await restarted.get(path, headers=other)).status_code == 403
