"""명령줄 인자를 읽고, HTTP 서버를 띄우거나 한 번만 본다. 바깥 출처는 여기서 고른다."""

import argparse
import asyncio

import uvicorn
from dotenv import load_dotenv
from pydantic import ValidationError

from signals.api.app import create_app
from signals.core.config import load_settings, project_root
from signals.core.database import make_engine, make_session_factory
from signals.repositories.slack import SlackNotifier
from signals.repositories.symbol_repo import prepare_symbols
from signals.repositories.toss import TossMarketData
from signals.services.check_service import execute_check
from signals.services.schedule import log


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="signal",
        description="일봉 매매법 알림 HTTP 서버",
    )
    parser.add_argument("--once", action="store_true", help="서버를 띄우지 않고 지금 한 번만 본다.")
    return parser


async def run_once_from_db(settings) -> None:
    engine = make_engine(settings.database_url)
    session_factory = make_session_factory(engine)
    await prepare_symbols(engine, settings.symbols_file)
    source = TossMarketData(settings.tossinvest_client_id, settings.tossinvest_client_secret)
    notifier = SlackNotifier(settings.slack_webhook_url)
    try:
        await execute_check(session_factory, source, notifier)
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

    if args.once:
        asyncio.run(run_once_from_db(settings))
        return
    uvicorn.run(create_app(settings), host="127.0.0.1", port=settings.port)
