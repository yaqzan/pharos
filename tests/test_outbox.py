"""Outbox: a push that fails at the network level is held and delivered late.
Runs against a real local HTTP server standing in for Pushover."""

from __future__ import annotations

import json
import os
import shutil
import socket
import sys
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pharos  # noqa: E402
from pharos import outbox  # noqa: E402


class FakePushover:
    def __init__(self):
        self.requests = []
        self.code = 200
        server = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802
                body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode("utf-8")
                server.requests.append({k: v[0] for k, v in urllib.parse.parse_qs(body).items()})
                payload = b'{"status":1,"request":"fake"}' if server.code == 200 else b'{"status":0}'
                self.send_response(server.code)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *a):
                pass

        self.httpd = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}/1/messages.json"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()


def dead_url():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()   # nothing listens here now: connection refused = a transport failure
    return f"http://127.0.0.1:{port}/1/messages.json"


@pytest.fixture
def env(tmp_path, monkeypatch):
    cfg = tmp_path / "config.json"
    cfg.write_text(json.dumps({"pushover": {"user_key": "u-test", "app_token": "t-test"}}), encoding="utf-8")
    monkeypatch.setenv("PHAROS_CONFIG", str(cfg))
    monkeypatch.setenv("PHAROS_LOG", str(tmp_path / "pushes.jsonl"))
    monkeypatch.setenv("PHAROS_STATE_DIR", str(tmp_path / "state"))
    shutil.copy(ROOT / "policy.json", tmp_path / "policy.json")   # never this computer's policy.local.json
    monkeypatch.setenv("PHAROS_POLICY", str(tmp_path / "policy.json"))
    fake = FakePushover()
    yield fake, monkeypatch, tmp_path
    fake.close()


def held_lines():
    p = outbox.path()
    return [json.loads(l) for l in open(p, encoding="utf-8")] if os.path.exists(p) else []


def test_network_failure_is_held_then_delivered_late(env):
    fake, mp, _ = env
    mp.setenv("PHAROS_ENDPOINT", dead_url())
    r = pharos.send("Trader session down", "Last online 25m ago", source="trader", hold=True)
    assert r.status == "failed" and r.response.startswith("held for retry")
    assert len(held_lines()) == 1
    # network back: the next send delivers the held one first, with its original time
    mp.setenv("PHAROS_ENDPOINT", fake.url)
    held_at = held_lines()[0]["queued_at"]
    r2 = pharos.send("Trader session back", "Down for 3m", source="trader")
    assert r2.status == "sent"
    assert [q["title"] for q in fake.requests] == ["\U0001F6E0 Trader session down", "\U0001F6E0 Trader session back"]
    assert fake.requests[0]["message"].startswith("Last online 25m ago\nHeld ")
    assert fake.requests[0]["timestamp"] == str(int(held_at))
    assert held_lines() == []
    ledger = pharos.recent(10)
    assert any(e["status"] == "sent" and e["detail"].startswith("held") for e in ledger)
