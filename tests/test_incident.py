"""incident(): page on change, stay quiet on repeats. Replays 2026-09-22, when
the Trader heartbeat paged every 30 minutes for the same two red checks."""

from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import importlib  # noqa: E402

incident_mod = importlib.import_module("pharos.incident")
from pharos.push import Result  # noqa: E402

T0 = datetime(2026, 9, 22, 14, 30)
UPDATE = {"update age": "last score write 1179 min ago"}
BACKUP = {"backup age": "last successful backup 329 h ago"}
POST = {"post market": "no successful run for today"}


@pytest.fixture
def sent(tmp_path, monkeypatch):
    monkeypatch.setenv("PHAROS_STATE_DIR", str(tmp_path))
    calls = []

    def fake_send(title, message, **kw):
        calls.append({"title": title, "message": message, "priority": kw.get("priority")})
        return Result("sent", "{}")

    monkeypatch.setattr(incident_mod, "send", fake_send)
    return calls


def run(problems, minutes):
    return incident_mod.incident("heartbeat", problems, source="trader", noun="health check",
                                 now=T0 + timedelta(minutes=minutes))


def test_replay_of_2026_09_22(sent):
    run({**UPDATE, **BACKUP}, 0)          # 14:30 two red -> page
    for m in (30, 60, 90):                # 15:00-16:00 same two -> quiet
        assert run({**UPDATE, **BACKUP}, m) is None
    run(BACKUP, 120)                      # 16:30 update age cleared -> quiet update
    run({**BACKUP, **POST}, 150)          # 17:00 post market joins -> page
    for m in range(180, 420, 30):         # 17:30-20:30 unchanged -> quiet
        assert run({**BACKUP, **POST}, m) is None

    assert [c["priority"] for c in sent] == [1, -1, 1]
    assert sent[0]["title"] == "⚠ 2 health checks failing"
    assert sent[1]["title"] == "⚠ 1 health check failing"
    assert "✅ update age fixed" in sent[1]["message"]
    assert sent[2]["message"].splitlines() == [
        "backup age · last successful backup 329 h ago",
        "post market · no successful run for today",
    ]


def test_failed_send_retries_next_run(tmp_path, monkeypatch):
    monkeypatch.setenv("PHAROS_STATE_DIR", str(tmp_path))
    statuses = iter(["failed", "sent"])
    monkeypatch.setattr(incident_mod, "send", lambda *a, **k: Result(next(statuses), ""))
    assert run(BACKUP, 0).status == "failed"
    assert run(BACKUP, 30).status == "sent"   # not suppressed: the first page never left
    assert run(BACKUP, 60) is None
