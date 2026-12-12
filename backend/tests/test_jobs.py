"""The background job loop starts with the app and can be switched off."""
import asyncio
import time

from fastapi.testclient import TestClient

from app import jobs
from app.config import settings
from app.main import app


def test_job_runs_at_startup(monkeypatch):
    calls = []
    monkeypatch.setattr(jobs, "run_recurring_job", lambda: calls.append(1) or 0)

    with TestClient(app):                      # "with" runs the lifespan (startup + shutdown)
        for _ in range(50):
            if calls:
                break
            time.sleep(0.02)
    assert calls == [1]


def test_job_can_be_switched_off(monkeypatch):
    calls = []
    monkeypatch.setattr(jobs, "run_recurring_job", lambda: calls.append(1) or 0)
    monkeypatch.setattr(settings, "recurring_check_hours", 0)
    with TestClient(app):
        pass
    assert calls == []


def test_a_failing_run_does_not_stop_the_loop(monkeypatch, caplog):
    def boom():
        raise RuntimeError("database down")

    monkeypatch.setattr(jobs, "run_recurring_job", boom)

    async def one_round():
        task = asyncio.create_task(jobs.recurring_loop(1))
        await asyncio.sleep(0.05)
        assert not task.done()                 # still alive, waiting for the next round
        task.cancel()

    asyncio.run(one_round())
    assert "Recurring job failed" in caplog.text
