from datetime import time
from pathlib import Path

import pytest

from hujimoto.cli import build_parser
from hujimoto.services import schedule as runner_main
from hujimoto.core.config import Settings


def test_once_flag():
    assert build_parser().parse_args(["--once"]).once is True
    assert build_parser().parse_args([]).once is False


def test_unknown_flag_stops():
    with pytest.raises(SystemExit):
        build_parser().parse_args(["--onse"])


def test_schedule_waits_before_checking(monkeypatch):
    import asyncio

    settings = Settings(
        slack_webhook_url="https://example.invalid",
        tossinvest_client_id="id",
        tossinvest_client_secret="secret",
        run_at=time(7, 10),
        symbols_file=Path("symbols.txt"),
        database_url="sqlite+aiosqlite:///:memory:",
    )
    runs: list[str] = []
    waited: list[float] = []

    async def fake_wait_for(awaitable, timeout):
        waited.append(timeout)
        awaitable.close()
        return None

    async def run():
        runs.append("run")

    monkeypatch.setattr(runner_main.asyncio, "wait_for", fake_wait_for)
    monkeypatch.setattr(runner_main, "log", lambda message: None)

    asyncio.run(runner_main.schedule_loop(settings, asyncio.Event(), run))

    assert runs == []
    assert len(waited) == 1
    assert 0 <= waited[0] <= 24 * 60 * 60
