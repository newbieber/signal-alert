import pytest

from signals.cli import build_parser, database_place, main, parse_horizons
from signals.services import schedule as runner_main


def test_once_flag():
    assert build_parser().parse_args(["--once"]).once is True
    assert build_parser().parse_args([]).once is False


def test_no_notify_flag():
    args = build_parser().parse_args(["--once", "--no-notify"])
    assert args.once is True and args.no_notify is True
    assert build_parser().parse_args([]).no_notify is False


def test_schedule_flag():
    assert build_parser().parse_args(["--schedule"]).schedule is True
    assert build_parser().parse_args([]).schedule is False


def test_measure_flag_and_horizons():
    args = build_parser().parse_args(["--measure"])
    assert args.measure is True
    assert parse_horizons(args.horizons) == (5, 10, 20)
    assert parse_horizons("3, 7") == (3, 7)
    with pytest.raises(SystemExit):
        parse_horizons("5,a")
    with pytest.raises(SystemExit):
        parse_horizons("0")


def test_alert_flags_take_a_symbol():
    args = build_parser().parse_args(["--add-alert", "005930"])
    assert args.add_alert == "005930" and args.remove_alert is None
    assert build_parser().parse_args(["--remove-alert", "SOXL"]).remove_alert == "SOXL"


def test_unknown_flag_stops():
    with pytest.raises(SystemExit):
        build_parser().parse_args(["--onse"])


def test_schedule_waits_before_checking(monkeypatch):
    import asyncio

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

    asyncio.run(runner_main.schedule_loop(asyncio.Event(), run))

    assert runs == []
    assert len(waited) == 1
    assert 0 <= waited[0] <= 24 * 60 * 60


def test_unreachable_database_is_one_line_not_a_traceback(monkeypatch, capsys):
    # 아무것도 듣지 않는 포트. 연결이 바로 거절된다.
    monkeypatch.setenv("SIGNAL_DATABASE_URL", "mysql+aiomysql://signal:secret@127.0.0.1:1/signal")
    monkeypatch.setenv("SLACK_WEBHOOK_URL", "https://example.invalid")
    monkeypatch.setenv("TOSSINVEST_CLIENT_ID", "id")
    monkeypatch.setenv("TOSSINVEST_CLIENT_SECRET", "secret")
    with pytest.raises(SystemExit) as stopped:
        main(["--add-alert", "SOXL"])
    assert stopped.value.code == 1
    out = capsys.readouterr().out.strip().splitlines()
    assert len(out) == 1
    assert "DB(127.0.0.1:1)에 연결할 수 없습니다" in out[0]
    assert "secret" not in out[0]


def test_database_place_hides_password():
    assert (
        database_place("mysql+aiomysql://signal:signalpass@127.0.0.1:3307/signal?charset=utf8mb4") == "127.0.0.1:3307"
    )
    assert database_place("sqlite+aiosqlite:///signal.db") == "SQLite signal.db"


def test_database_without_migrations_is_one_line(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("SIGNAL_DATABASE_URL", "sqlite+aiosqlite:///" + (tmp_path / "empty.db").as_posix())
    monkeypatch.setenv("SLACK_WEBHOOK_URL", "https://example.invalid")
    monkeypatch.setenv("TOSSINVEST_CLIENT_ID", "id")
    monkeypatch.setenv("TOSSINVEST_CLIENT_SECRET", "secret")
    with pytest.raises(SystemExit) as stopped:
        main(["--add-alert", "SOXL"])
    assert stopped.value.code == 1
    out = capsys.readouterr().out.strip().splitlines()
    assert len(out) == 1
    assert "uv run alembic upgrade head" in out[0]
