"""환경 변수를 읽는다. 검증은 Pydantic v2에 맡긴다."""

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore", populate_by_name=True)

    # 시세 출처. 어댑터가 있는 값만 고를 수 있게 한다 (ADR-0016). KIS 어댑터가 생기면 "kis"를 추가한다.
    market_data_source: Literal["toss"] = Field(default="toss", validation_alias="SIGNAL_MARKET_DATA")
    slack_webhook_url: str = Field(validation_alias="SLACK_WEBHOOK_URL")
    tossinvest_client_id: str = Field(validation_alias="TOSSINVEST_CLIENT_ID")
    tossinvest_client_secret: str = Field(validation_alias="TOSSINVEST_CLIENT_SECRET")
    port: int = Field(default=8010, validation_alias="SIGNAL_PORT")
    database_url: str = Field(
        default="sqlite+aiosqlite:///signal.db",
        validation_alias="SIGNAL_DATABASE_URL",
    )
    # 알림 큐 (ADR-0019). 로컬은 compose.yaml의 Kafka. 기본 포트 9092와 겹치지 않게 9094.
    kafka_bootstrap: str = Field(default="127.0.0.1:9094", validation_alias="SIGNAL_KAFKA_BOOTSTRAP")
    # 조회 수 세기 (ADR-0025). 비어 있으면 세지 않는다.
    redis_url: str = Field(default="", validation_alias="SIGNAL_REDIS_URL")
    google_client_id: str = Field(default="", validation_alias="GOOGLE_CLIENT_ID")
    google_client_secret: str = Field(default="", validation_alias="GOOGLE_CLIENT_SECRET")
    privacy_contact: str = Field(default="", validation_alias="SIGNAL_PRIVACY_CONTACT")
    # 문의를 받는 메일 주소 (ADR-0038). 비우면 SIGNAL_PRIVACY_CONTACT를 쓴다.
    support_contact: str = Field(default="", validation_alias="SIGNAL_SUPPORT_CONTACT")
    # 브라우저에서 이 서버를 불러도 되는 웹 주소(쉼표로 나눔). 기본값은 로컬 Vite 개발 서버다.
    # 환경마다 주소가 달라서 코드가 아니라 설정에 둔다. `*`는 받지 않는다 (cors_origin_list).
    cors_origins: str = Field(
        default="http://127.0.0.1:5173,http://localhost:5173",
        validation_alias="SIGNAL_CORS_ORIGINS",
    )

    # 앱 버전 정책 (ADR-0036). 최소 지원 버전보다 낮은 앱은 업데이트 안내만 보인다.
    # 기본값 0.0.0은 "막지 않는다", "알리지 않는다"는 뜻이다. 값만 바꾸고 서버를 다시 띄우면 적용된다.
    android_min_version: str = Field(default="0.0.0", validation_alias="SIGNAL_ANDROID_MIN_VERSION")
    android_latest_version: str = Field(default="0.0.0", validation_alias="SIGNAL_ANDROID_LATEST_VERSION")
    android_store_url: str = Field(default="", validation_alias="SIGNAL_ANDROID_STORE_URL")
    ios_min_version: str = Field(default="0.0.0", validation_alias="SIGNAL_IOS_MIN_VERSION")
    ios_latest_version: str = Field(default="0.0.0", validation_alias="SIGNAL_IOS_LATEST_VERSION")
    ios_store_url: str = Field(default="", validation_alias="SIGNAL_IOS_STORE_URL")

    # 요청 횟수 제한 (ADR-0040). 한 주소가 1분에 부를 수 있는 횟수. 0이면 제한하지 않는다.
    rate_limit: int = Field(default=120, ge=0, validation_alias="SIGNAL_RATE_LIMIT")
    # 로그인·가입은 따로 훨씬 적게 둔다.
    auth_rate_limit: int = Field(default=10, ge=0, validation_alias="SIGNAL_AUTH_RATE_LIMIT")
    # 서버 앞에 프록시(로드 밸런서)를 두면 모든 요청이 프록시 주소에서 온 것처럼 보인다. 그때 프록시가 원래 주소를
    # 적어 주는 헤더 이름을 넣는다 (보통 X-Forwarded-For). 프록시가 없는데 넣으면 보낸 쪽이 주소를 속일 수 있다.
    client_ip_header: str = Field(default="", validation_alias="SIGNAL_CLIENT_IP_HEADER")

    # HTTPS로만 오라는 헤더(HSTS)를 붙일지 (ADR-0042). HTTPS로 서비스할 때만 켠다.
    # HTTP로 띄운 채 켜도 브라우저가 무시하지만, 켠 채 HTTPS 인증서가 깨지면 1년 동안 접속할 수 없게 된다.
    hsts: bool = Field(default=False, validation_alias="SIGNAL_HSTS")

    @property
    def cors_origin_list(self) -> list[str]:
        """허용할 출처 목록. 빈 칸과 `*`는 뺀다. 모든 출처를 여는 설정은 실수로도 켜지지 않게 한다."""
        origins = [item.strip().rstrip("/") for item in self.cors_origins.split(",")]
        return [item for item in origins if item and item != "*"]


def project_root() -> Path:
    here = Path(__file__).resolve()
    for folder in here.parents:
        if (folder / "pyproject.toml").is_file():
            return folder
    return Path.cwd()


def resolve_database_url(url: str, root: Path) -> str:
    prefix = "sqlite+aiosqlite:///"
    if not url.startswith(prefix):
        return url
    location = url[len(prefix) :]
    if location in ("", ":memory:"):
        return url
    path = Path(location)
    if not path.is_absolute():
        path = (root / path).resolve()
    return prefix + path.as_posix()


def load_settings(root: Path) -> Settings:
    env_file = root / ".env"
    settings = Settings(_env_file=env_file if env_file.is_file() else None)
    return settings.model_copy(update={"database_url": resolve_database_url(settings.database_url, root)})
