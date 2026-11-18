import asyncio
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from signals.adapters.db.alert_request_repo import alert_request_repositories
from signals.adapters.db.stock_repo import stock_repositories
from signals.adapters.db.tables import create_tables
from signals.api.app import create_app
from signals.core.config import Settings
from signals.core.database import make_engine, make_session_factory
from signals.domain.stocks.listing import ListedStock
from signals.services.alert_request_service import add_alert

NOW = datetime(2026, 11, 18, tzinfo=UTC)
SOXL = ListedStock("SOXL", "디렉시온 반도체 3배", "AMEX", "ETF", False, "US25459W4583")


async def _seed_soxl_alert(url: str) -> None:
    """SOXL을 종목 목록에 넣고 알림 요청을 하나 건다."""
    engine = make_engine(url)
    await create_tables(engine)
    factory = make_session_factory(engine)
    async with stock_repositories(factory)() as repository:
        await repository.sync_exchange("AMEX", [SOXL], NOW)
        await repository.commit()
    await add_alert(alert_request_repositories(factory), "SOXL", NOW)
    await engine.dispose()


def _settings(tmp_path: Path) -> Settings:
    url = "sqlite+aiosqlite:///" + (tmp_path / "signal.db").as_posix()
    asyncio.run(_seed_soxl_alert(url))
    return Settings(
        slack_webhook_url="https://example.invalid",
        tossinvest_client_id="id",
        tossinvest_client_secret="secret",
        database_url=url,
    )


async def _skip_schedule(stop, run):
    return None


def test_health_lists_symbols_that_have_alert_requests(tmp_path, monkeypatch):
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

    async def fake_execute(alert_requests, source, notifier):
        return ["SOXL 오늘 봉 2026-10-22 가격 95.60 USD (마감 전)"]

    monkeypatch.setattr("signals.services.check_service.execute_check", fake_execute)
    app = create_app(_settings(tmp_path))
    with TestClient(app) as client:
        response = client.post("/checks")
    assert response.status_code == 200
    assert "오늘 봉" in response.json()["lines"][0]


def test_server_does_not_start_on_a_database_without_migrations(tmp_path, monkeypatch):
    monkeypatch.setattr("signals.api.app.schedule_loop", _skip_schedule)
    from signals.adapters.db.schema import SchemaOutOfDate

    settings = Settings(
        slack_webhook_url="https://example.invalid",
        tossinvest_client_id="id",
        tossinvest_client_secret="secret",
        database_url="sqlite+aiosqlite:///" + (tmp_path / "empty.db").as_posix(),
    )
    with pytest.raises(SchemaOutOfDate):
        with TestClient(create_app(settings)):
            pass
