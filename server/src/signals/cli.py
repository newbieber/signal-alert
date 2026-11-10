"""명령줄 인자를 읽고, HTTP 서버를 띄우거나 한 번만 본다. 바깥 출처는 여기서 고른다."""

import argparse
import asyncio

import uvicorn
from dotenv import load_dotenv
from pydantic import ValidationError

from signals.api.app import create_app
from signals.core.config import load_settings, project_root
from signals.core.database import make_engine, make_session_factory
from signals.domain.checking.measure import DEFAULT_HORIZONS
from signals.repositories.base import Notifier
from signals.repositories.console import ConsoleNotifier
from signals.repositories.slack import SlackNotifier
from signals.repositories.symbol_repo import prepare_symbols
from signals.repositories.toss import TossMarketData
from signals.services.check_service import execute_check
from signals.services.measure_service import execute_measure
from signals.services.schedule import log


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="signal",
        description="일봉 매매법 알림 HTTP 서버",
    )
    parser.add_argument("--once", action="store_true", help="서버를 띄우지 않고 지금 한 번만 본다.")
    parser.add_argument(
        "--no-notify",
        action="store_true",
        help="--once와 같이 쓴다. 슬랙에 보내지 않고 알림 본문을 터미널에만 적는다.",
    )
    parser.add_argument(
        "--measure",
        action="store_true",
        help="개발용 측정. 과거 일봉으로 조건이 처음 켜진 뒤 N일 수익률·적중률 표를 찍는다. 알림은 없다.",
    )
    parser.add_argument(
        "--horizons",
        default=",".join(str(h) for h in DEFAULT_HORIZONS),
        help="--measure에서 볼 '며칠 뒤'. 쉼표로 나눈다. 기본 5,10,20",
    )
    return parser


def parse_horizons(text: str) -> tuple[int, ...]:
    try:
        values = tuple(int(part) for part in text.split(",") if part.strip())
    except ValueError:
        raise SystemExit("--horizons는 쉼표로 나눈 양의 정수다. 예: 5,10,20") from None
    if not values or any(value < 1 for value in values):
        raise SystemExit("--horizons는 쉼표로 나눈 양의 정수다. 예: 5,10,20")
    return values


async def run_once_from_db(settings, notify: bool = True) -> None:
    engine = make_engine(settings.database_url)
    session_factory = make_session_factory(engine)
    await prepare_symbols(engine, settings.symbols_file)
    source = TossMarketData(settings.tossinvest_client_id, settings.tossinvest_client_secret)
    notifier: Notifier = SlackNotifier(settings.slack_webhook_url) if notify else ConsoleNotifier(log)
    try:
        await execute_check(session_factory, source, notifier)
    finally:
        await engine.dispose()


async def run_measure_from_db(settings, horizons: tuple[int, ...]) -> None:
    engine = make_engine(settings.database_url)
    session_factory = make_session_factory(engine)
    await prepare_symbols(engine, settings.symbols_file)
    source = TossMarketData(settings.tossinvest_client_id, settings.tossinvest_client_secret)
    try:
        await execute_measure(session_factory, source, horizons)
    finally:
        await engine.dispose()


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    root = project_root()
    load_dotenv(root / ".env")
    try:
        settings = load_settings(root)
    except (ValueError, OSError, ValidationError) as error:
        log(str(error))
        raise SystemExit(1) from None

    if args.measure:
        asyncio.run(run_measure_from_db(settings, parse_horizons(args.horizons)))
        return
    if args.once:
        asyncio.run(run_once_from_db(settings, notify=not args.no_notify))
        return
    if args.no_notify:
        log("--no-notify는 --once와 같이 쓴다.")
        raise SystemExit(2)
    uvicorn.run(create_app(settings), host="127.0.0.1", port=settings.port)
