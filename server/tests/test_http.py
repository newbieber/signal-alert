from datetime import time
from pathlib import Path

from fastapi.testclient import TestClient

from signals.api.app import create_app
from signals.core.config import Settings


def _settings(tmp_path: Path) -> Settings:
    symbols = tmp_path / "symbols.txt"
    symbols.write_text("SOXL\n", encoding="utf-8")
    return Settings(
        slack_webhook_url="https://example.invalid",
        tossinvest_client_id="id",
        tossinvest_client_secret="secret",
        run_at=time(7, 10),
        symbols_file=symbols,
        database_url="sqlite+aiosqlite:///:memory:",
    )


async def _skip_schedule(settings, stop, run):
    return None


def test_health_lists_symbols_from_the_database(tmp_path, monkeypatch):
    monkeypatch.setattr("signals.api.app.schedule_loop", _skip_schedule)
    app = create_app(_settings(tmp_path))
    with TestClient(app) as client:
        body = client.get("/").json()
    assert body["status"] == "ok"
    assert body["symbols"] == ["SOXL"]
    assert body["run_at"] == {"local_time": "07:10", "time_zone": "Asia/Seoul"}
    assert body["next_run"].endswith("22:10:00Z")  # 한국 07:10 = 전날 22:10 UTC


def test_browser_on_5173_may_read_health(tmp_path, monkeypatch):
    monkeypatch.setattr("signals.api.app.schedule_loop", _skip_schedule)
    app = create_app(_settings(tmp_path))
    with TestClient(app) as client:
        response = client.get("/", headers={"Origin": "http://127.0.0.1:5173"})
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"


def test_post_checks_runs_the_task(tmp_path, monkeypatch):
    monkeypatch.setattr("signals.api.app.schedule_loop", _skip_schedule)

    async def fake_execute(session_factory, source, notifier):
        return ["SOXL 오늘 봉 2026-10-22 가격 95.60 USD (마감 전)"]

    monkeypatch.setattr("signals.services.check_service.execute_check", fake_execute)
    app = create_app(_settings(tmp_path))
    with TestClient(app) as client:
        response = client.post("/checks")
    assert response.status_code == 200
    assert "오늘 봉" in response.json()["lines"][0]
