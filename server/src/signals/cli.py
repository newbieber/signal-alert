"""명령줄 인자를 읽어 HTTP 서버를 띄우거나 검사·측정·종목 목록 받기·일봉 백필·알림 요청 넣고 빼기를 한 번만 돌린다. 외부 연동 구현체는 여기(조립 지점)서 고른다.

매일 검사의 입구는 `--once` 하나다 (ADR-0019). 로컬 스케줄러(`--schedule`)도, 수동 실행·다시 돌리기도 이것을 부른다.
같은 시장·거래일 검사는 check_runs가 한 번만 진행시킨다.
알림은 검사 → alerts(outbox) → 릴레이 → Kafka → 소비자(`--consume`) → 슬랙 순서로 간다.
"""

import argparse
import asyncio
import signal
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from datetime import UTC, datetime, timedelta

import uvicorn
from dotenv import load_dotenv
from pydantic import ValidationError
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from signals.adapters.cache.redis_views import RedisViewCounter
from signals.adapters.db.account_repo import SqlAlchemyAccountRepository
from signals.adapters.db.alert_request_repo import SqlAlchemyAlertRequests, alert_request_repositories
from signals.adapters.db.candle_repo import SqlAlchemyStoredDaily, candle_repositories
from signals.adapters.db.check_run_repo import SqlAlchemyAlertOutbox, SqlAlchemyCheckRuns
from signals.adapters.db.notice_repo import notice_repositories
from signals.adapters.db.schema import SchemaOutOfDate, ensure_schema_current
from signals.adapters.db.stock_repo import stock_repositories
from signals.adapters.db.usage_repo import SqlAlchemyUsageReader
from signals.adapters.market_data import build_market_data, build_stock_list
from signals.adapters.notify.console import ConsoleNotifier
from signals.adapters.notify.slack import SlackNotifier
from signals.adapters.queue.kafka import KafkaAlertPublisher, KafkaAlertQueue, ensure_topic
from signals.api.app import create_app
from signals.core.config import load_settings, project_root
from signals.core.database import make_engine, make_session_factory
from signals.domain.checking.market import SEOUL
from signals.domain.checking.measure import DEFAULT_HORIZONS
from signals.domain.support.notice import NoticeRejected
from signals.services.account_service import AccountService
from signals.services.alert_request_service import AlertRequestRejected, add_alert, remove_alert
from signals.services.candle_service import backfill_daily, collect_daily, refresh_daily
from signals.services.check_service import by_symbol, execute_check, execute_daily_check
from signals.services.consumer_service import consume_alerts
from signals.services.measure_service import execute_measure
from signals.services.ports import QueueError
from signals.services.relay_service import relay_alerts
from signals.services.schedule import CHECK_AT, log, schedule_loop
from signals.services.stock_service import sync_stocks
from signals.services.support_service import add_notice, all_notices, remove_notice
from signals.services.usage_service import DEFAULT_DAYS, usage_report
from signals.services.view_service import flush_views


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="signal",
        description="일봉 매매법 알림 HTTP 서버",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="매일 검사를 지금 한 번 돌린다. 같은 시장·거래일 검사가 이미 돌았으면 건너뛴다.",
    )
    parser.add_argument(
        "--no-notify",
        action="store_true",
        help="--once와 같이 쓴다. 미리 보기: 슬랙에 보내지 않고 알림 본문을 터미널에만 적으며, 실행 기록도 남기지 않는다.",
    )
    parser.add_argument(
        "--flush-views",
        action="store_true",
        help="Redis에 쌓인 종목 상세 조회 수를 stocks.view_count에 더한다 (ADR-0025). --once도 이 일을 한다.",
    )
    parser.add_argument(
        "--relay",
        action="store_true",
        help="alerts에 남은, 큐에 안 넣은 알림만 Kafka에 넣는다. --once도 검사가 끝나면 이 일을 한다.",
    )
    parser.add_argument(
        "--consume",
        action="store_true",
        help="소비자. Kafka에서 알림을 읽어 슬랙에 보낸다. 끌 때까지 돈다. API 서버·스케줄러와 따로 띄운다.",
    )
    parser.add_argument(
        "--schedule",
        action="store_true",
        help=f"로컬 스케줄러. 매일 {CHECK_AT:%H:%M} 한국시간에 --once와 같은 검사를 돌린다. API 서버와 따로 띄운다.",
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
    parser.add_argument(
        "--sync-stocks",
        action="store_true",
        help="거래소별 상장 종목 목록을 받아 종목 목록(stocks)을 새로 맞춘다. 검색이 이 목록을 찾는다.",
    )
    parser.add_argument(
        "--add-alert",
        metavar="SYMBOL",
        help="이 종목을 매일 검사에 넣는다 (알림 요청). 종목 목록에 있어야 한다. 예: 005930, SOXL",
    )
    parser.add_argument("--remove-alert", metavar="SYMBOL", help="이 종목을 매일 검사에서 뺀다.")
    parser.add_argument(
        "--backfill",
        nargs="*",
        metavar="SYMBOL",
        help="일봉 5년치를 daily_candles에 채운다 (ADR-0023). 종목을 안 주면 알림 요청 종목과, 차트로 처음 열어 덜 채운 종목. "
        "끊겨도 다시 돌리면 이어 받고, 다 받은 종목은 건너뛴다.",
    )
    parser.add_argument(
        "--collect",
        nargs="*",
        metavar="SYMBOL",
        help="일봉 매일 수집: 최신 쪽부터 받아 저장된 가장 최신 거래일과 겹칠 때까지 채운다 (ADR-0023). "
        "종목을 안 주면 알림 요청이 있는 종목 전부.",
    )
    parser.add_argument("--notices", action="store_true", help="공지 목록을 번호와 함께 본다 (ADR-0038).")
    parser.add_argument(
        "--add-notice",
        metavar="TITLE",
        help='공지를 넣는다. 앱에 바로 보인다. --body로 본문을, --until로 끝나는 날을 준다. 예: --add-notice "점검 안내" --body "..."',
    )
    parser.add_argument("--body", default="", help="--add-notice의 본문.")
    parser.add_argument(
        "--until",
        metavar="YYYY-MM-DD",
        help="--add-notice가 보이는 마지막 날 (한국 날짜, 그날 끝까지). 안 주면 --remove-notice로 뺄 때까지 보인다.",
    )
    parser.add_argument("--remove-notice", type=int, metavar="ID", help="그 번호의 공지를 뺀다.")
    parser.add_argument(
        "--usage",
        action="store_true",
        help="사용 지표: 최근 기간의 가입, 로그인, 내 수치 저장, 종목 조회, 알림, 검사 건수를 센다 (ADR-0037). "
        "이미 있는 데이터를 세기만 하고 회원을 알아볼 수 있는 값은 출력하지 않는다.",
    )
    parser.add_argument("--days", type=int, default=DEFAULT_DAYS, help="--usage가 볼 기간(일). 기본 30, 최대 365.")
    return parser


def parse_horizons(text: str) -> tuple[int, ...]:
    try:
        values = tuple(int(part) for part in text.split(",") if part.strip())
    except ValueError:
        raise SystemExit("--horizons는 쉼표로 나눈 양의 정수다. 예: 5,10,20") from None
    if not values or any(value < 1 for value in values):
        raise SystemExit("--horizons는 쉼표로 나눈 양의 정수다. 예: 5,10,20")
    return values


@asynccontextmanager
async def open_database(settings) -> AsyncIterator[async_sessionmaker]:
    """DB가 최신 마이그레이션까지 적용됐는지 확인하고 세션 팩토리를 준다. 끝나면 연결을 닫는다.

    테이블은 만들지 않는다. 버전이 다르면 SchemaOutOfDate를 던진다 (`uv run alembic upgrade head`).
    """
    engine = make_engine(settings.database_url)
    try:
        await ensure_schema_current(engine)
        yield make_session_factory(engine)
    finally:
        await engine.dispose()


@contextmanager
def open_publisher(settings) -> Iterator[KafkaAlertPublisher]:
    """토픽을 준비하고 넣는 쪽을 준다. 끝나면 남은 메시지를 내보낸다. Kafka에 닿지 않으면 QueueError."""
    ensure_topic(settings.kafka_bootstrap)
    publisher = KafkaAlertPublisher(settings.kafka_bootstrap)
    try:
        yield publisher
    finally:
        publisher.close()


async def run_daily_check(settings) -> bool:
    """매일 검사 한 번 + 릴레이. 검사가 실패로 기록한 시장이 없고 큐에 넣기도 실패하지 않았으면 True.

    Kafka가 꺼져 있어도 검사는 돌고 알림은 alerts에 남는다. 큐에 넣기만 실패로 끝나고, 다음 --relay가 넣는다.
    """
    source = build_market_data(settings)
    async with open_database(settings) as session_factory:

        async def refresh(symbols: list[str], now: datetime) -> set[str]:
            # 종목을 먼저 다 찾고 세션을 닫는다. 토스를 기다리는 동안 DB 연결을 붙잡지 않는다 (ADR-0020).
            async with alert_request_repositories(session_factory)() as repository:
                found = {symbol: await repository.stock_by_symbol(symbol) for symbol in symbols}

            async def find_stock(symbol: str):
                return found.get(symbol)

            return await refresh_daily(
                symbols, find_stock, source, candle_repositories(session_factory), now, log, asyncio.sleep
            )

        # 판정은 수집한 뒤 저장한 일봉으로 한다 (ADR-0023). 미리 보기(--no-notify)는 DB에 쓰지 않으므로 토스를 바로 읽는다.
        report = await execute_daily_check(
            SqlAlchemyAlertRequests(session_factory),
            SqlAlchemyCheckRuns(session_factory),
            SqlAlchemyStoredDaily(session_factory),
            refresh=refresh,
        )
        # 조회 수 옮기기는 검사 결과와 상관없다. 실패해도 로그만 남긴다 (ADR-0025).
        await _flush_views(settings, session_factory)
        # 만료된 로그인 세션을 치운다 (ADR-0039). 검사 결과와 상관없다.
        async with session_factory() as session:
            purged = await AccountService(SqlAlchemyAccountRepository(session)).purge_expired_sessions()
        if purged:
            log(f"만료된 로그인 세션 {purged}개를 지웠습니다.")
        try:
            with open_publisher(settings) as publisher:
                relayed = await relay_alerts(SqlAlchemyAlertOutbox(session_factory), publisher)
        except QueueError as error:
            log(f"{error}. 알림은 alerts에 남았습니다. Kafka를 켠 뒤 --relay로 넣으세요: docker compose up -d")
            return False
    return not report.failed_markets and not relayed.failed


async def _flush_views(settings, session_factory) -> None:
    if not settings.redis_url:
        return
    counter = RedisViewCounter(settings.redis_url)
    try:
        await flush_views(counter, stock_repositories(session_factory), datetime.now(UTC).date(), log)
    finally:
        await counter.close()


async def run_flush_views(settings) -> None:
    if not settings.redis_url:
        log("SIGNAL_REDIS_URL이 비어 있어 조회 수를 세지 않습니다.")
        return
    async with open_database(settings) as session_factory:
        await _flush_views(settings, session_factory)


def parse_until(text: str | None) -> datetime | None:
    """`--until`의 한국 날짜를 그 다음 날 0시(한국 시각)의 순간으로 바꾼다. 그날 끝까지 보인다는 뜻이다."""
    if text is None:
        return None
    try:
        day = datetime.strptime(text, "%Y-%m-%d").replace(tzinfo=SEOUL)
    except ValueError as error:
        raise NoticeRejected(f"--until은 2026-12-31 모양이어야 합니다: {text}") from error
    return (day + timedelta(days=1)).astimezone(UTC)


async def run_notices(settings, add: str | None, body: str, until: str | None, remove: int | None) -> None:
    async with open_database(settings) as session_factory:
        repositories = notice_repositories(session_factory)
        now = datetime.now(UTC)
        try:
            if add is not None:
                notice_id = await add_notice(repositories, add, body, now, parse_until(until))
                log(f"공지 {notice_id}번을 넣었습니다. 앱에 바로 보입니다.")
            if remove is not None:
                removed = await remove_notice(repositories, remove)
                log(f"공지 {remove}번을 뺐습니다." if removed else f"공지 {remove}번이 없습니다.")
        except NoticeRejected as error:
            log(str(error))
            raise SystemExit(2) from error
        for notice in await all_notices(repositories):
            state = "보이는 중" if notice.is_active(now) else "끝남"
            until_text = (
                "빼기 전까지" if notice.ends_at is None else f"{notice.ends_at.astimezone(SEOUL):%Y-%m-%d %H:%M} 전까지"
            )
            print(f"{notice.id:>4}  {state}  {until_text}  {notice.title}")


async def run_usage(settings, days: int) -> None:
    async with open_database(settings) as session_factory:
        try:
            lines = await usage_report(SqlAlchemyUsageReader(session_factory), days, datetime.now(UTC))
        except ValueError as error:
            log(str(error))
            raise SystemExit(2) from error
    for line in lines:
        print(line)


async def run_relay(settings) -> bool:
    async with open_database(settings) as session_factory:
        with open_publisher(settings) as publisher:
            relayed = await relay_alerts(SqlAlchemyAlertOutbox(session_factory), publisher)
    if not relayed.published and not relayed.failed:
        log("큐에 넣을 알림이 없습니다.")
    return not relayed.failed


async def run_consumer(settings) -> None:
    """끌 때까지 Kafka에서 알림을 읽어 슬랙에 보낸다. Ctrl+C나 SIGTERM으로 끈다.

    끌 때는 소비자 그룹에서 나간다고 알리고(close) 끝낸다. 알리지 않고 죽으면 Kafka는 세션 타임아웃(기본 45초)이
    지날 때까지 죽은 소비자에게 파티션을 쥐여 두어, 다시 켠 소비자가 그동안 아무것도 못 읽는다(2026-11-19 실측 45초).
    컨테이너를 내릴 때 오는 신호가 SIGTERM이라 배포 때마다 이 일이 생긴다.
    """
    ensure_topic(settings.kafka_bootstrap)
    queue = KafkaAlertQueue(settings.kafka_bootstrap)
    stop = asyncio.Event()
    try:
        # SIGTERM이면 지금 메시지까지 끝내고 멈춘다. Windows는 이 방식을 지원하지 않아 Ctrl+C로만 끈다.
        asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, stop.set)
    except (NotImplementedError, AttributeError):
        pass
    try:
        async with open_database(settings) as session_factory:
            log(f"소비자 시작. Kafka({settings.kafka_bootstrap})에서 알림을 읽어 슬랙에 보냅니다.")
            await consume_alerts(
                queue,
                SqlAlchemyAlertOutbox(session_factory),
                SlackNotifier(settings.slack_webhook_url),
                stop,
            )
    finally:
        queue.close()
    log("소비자 종료.")


async def run_preview(settings) -> None:
    async with open_database(settings) as session_factory:
        log("미리 보기: 알림을 보내지 않고 실행 기록도 남기지 않습니다.")
        await execute_check(SqlAlchemyAlertRequests(session_factory), build_market_data(settings), ConsoleNotifier(log))


async def run_scheduler(settings) -> None:
    """매일 CHECK_AT에 매일 검사를 돌린다. 한 번 실패해도 스케줄러는 멈추지 않고 다음 날을 기다린다."""

    async def run() -> None:
        try:
            await run_daily_check(settings)
        except Exception as error:  # noqa: BLE001  실패는 check_runs에 failed로 남았다. 스케줄러는 계속 돈다
            log(f"매일 검사 실패: {error!r}")

    log(f"스케줄러 시작. 매일 {CHECK_AT:%H:%M} 한국시간에 검사합니다.")
    await schedule_loop(asyncio.Event(), run)


async def run_measure_from_requests(settings, horizons: tuple[int, ...]) -> None:
    source = build_market_data(settings)
    async with open_database(settings) as session_factory:
        await execute_measure(SqlAlchemyAlertRequests(session_factory), source, horizons)


async def run_sync_stocks(settings) -> None:
    async with open_database(settings) as session_factory:
        await sync_stocks(build_stock_list(settings), stock_repositories(session_factory), datetime.now(UTC), log)


async def run_candles(settings, symbols: list[str], collect: bool) -> bool:
    """일봉 백필(collect=False) 또는 매일 수집(collect=True). 끝까지 갔으면 True.

    429가 계속돼 멈췄거나 실패한 종목이 있으면 False (다시 돌리면 이어 받는다).
    """
    async with open_database(settings) as session_factory:
        if not symbols:
            symbols = list(by_symbol(await SqlAlchemyAlertRequests(session_factory).list_requests()))
            if not collect:
                # 차트로 처음 연 종목: 최신 쪽만 있고 완료 기록이 없다. 따로 적지 않고 데이터에서 찾는다 (ADR-0023).
                async with candle_repositories(session_factory)() as repo:
                    pending = await repo.unfinished_backfills("1d")
                symbols += [stock.symbol for stock in pending if stock.symbol not in symbols]
        stocks = []
        async with alert_request_repositories(session_factory)() as repository:
            for symbol in symbols:
                stock = await repository.stock_by_symbol(symbol)
                if stock is None:
                    log(f"{symbol}: 종목 목록에 없어 건너뜀 (--sync-stocks 먼저)")
                    continue
                stocks.append(stock)
        name = "매일 수집" if collect else "백필"
        log(f"{name} 대상 {len(stocks)}종목")
        run = collect_daily if collect else backfill_daily
        report = await run(
            stocks,
            build_market_data(settings),
            candle_repositories(session_factory),
            datetime.now(UTC),
            log,
            asyncio.sleep,
        )
    log(
        f"{name}: 끝남 {report.completed}, 이미 끝나 있음 {report.skipped}, 실패 {report.failed}, "
        f"요청 {report.requests}번, 넣은 봉 {report.candles}" + (", 429로 멈춤" if report.stopped else "")
    )
    return not report.stopped and report.failed == 0


async def run_change_alert(settings, add: str | None, remove: str | None) -> None:
    async with open_database(settings) as session_factory:
        repositories = alert_request_repositories(session_factory)
        if add is not None:
            try:
                added = await add_alert(repositories, add, datetime.now(UTC))
            except AlertRequestRejected as error:
                log(str(error))
                raise SystemExit(1) from None
            log(f"{add} 넣음: {', '.join(added)}" if added else f"{add}: 이미 알림 요청이 있습니다.")
        if remove is not None:
            removed = await remove_alert(repositories, remove)
            log(f"{remove} 뺌: {removed}개" if removed else f"{remove}: 알림 요청이 없습니다.")
        symbols = by_symbol(await SqlAlchemyAlertRequests(session_factory).list_requests())
        log(f"지금 알림 요청: {', '.join(symbols) or '없음'}")


def is_connection_failure(error: BaseException) -> bool:
    """DB 서버에 닿지 못한 실패인지 본다. 테이블이 없다 같은 SQL 오류와 구분한다.

    드라이버는 소켓 오류(OSError)를 감싸서 올리므로 원인 사슬에 OSError가 있으면 연결 실패로 본다.
    """
    seen: BaseException | None = error
    while seen is not None:
        if isinstance(seen, OSError):
            return True
        seen = seen.__cause__ or seen.__context__
    return False


def database_place(url: str) -> str:
    """로그에 적을 DB 위치. 비밀번호는 적지 않는다."""
    parsed = make_url(url)
    if parsed.get_backend_name() == "sqlite":
        return f"SQLite {parsed.database or '메모리'}"
    return f"{parsed.host}:{parsed.port or 3306}"


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    root = project_root()
    load_dotenv(root / ".env")
    try:
        settings = load_settings(root)
    except (ValueError, OSError, ValidationError) as error:
        log(str(error))
        raise SystemExit(1) from None

    try:
        run_command(args, settings)
    except SchemaOutOfDate as error:
        log(str(error))
        raise SystemExit(1) from None
    except QueueError as error:
        log(f"{error}. Kafka가 켜져 있는지 확인하세요: docker compose up -d")
        raise SystemExit(1) from None
    except DBAPIError as error:
        if not is_connection_failure(error):
            raise
        log(
            f"DB({database_place(settings.database_url)})에 연결할 수 없습니다. DB가 켜져 있는지 확인하세요: docker compose up -d"
        )
        raise SystemExit(1) from None


def run_command(args: argparse.Namespace, settings) -> None:
    if args.add_alert or args.remove_alert:
        asyncio.run(run_change_alert(settings, args.add_alert, args.remove_alert))
        return
    if args.sync_stocks:
        asyncio.run(run_sync_stocks(settings))
        return
    if args.notices or args.add_notice is not None or args.remove_notice is not None:
        asyncio.run(run_notices(settings, args.add_notice, args.body, args.until, args.remove_notice))
        return
    if args.usage:
        asyncio.run(run_usage(settings, args.days))
        return
    if args.flush_views:
        asyncio.run(run_flush_views(settings))
        return
    if args.backfill is not None or args.collect is not None:
        collect = args.collect is not None
        if not asyncio.run(run_candles(settings, args.collect if collect else args.backfill, collect)):
            raise SystemExit(1)
        return
    if args.measure:
        asyncio.run(run_measure_from_requests(settings, parse_horizons(args.horizons)))
        return
    if args.once and args.no_notify:
        asyncio.run(run_preview(settings))
        return
    if args.once:
        if not asyncio.run(run_daily_check(settings)):
            raise SystemExit(1)
        return
    if args.relay:
        if not asyncio.run(run_relay(settings)):
            raise SystemExit(1)
        return
    if args.consume:
        try:
            asyncio.run(run_consumer(settings))
        except KeyboardInterrupt:
            log("소비자 종료.")
        return
    if args.schedule:
        try:
            asyncio.run(run_scheduler(settings))
        except KeyboardInterrupt:
            log("스케줄러 종료.")
        return
    if args.no_notify:
        log("--no-notify는 --once와 같이 쓴다.")
        raise SystemExit(2)
    uvicorn.run(create_app(settings), host="127.0.0.1", port=settings.port)
