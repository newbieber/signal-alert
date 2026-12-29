"""앱 버전 비교와 업데이트 판정. 순수 함수만 둔다."""

import re
from dataclasses import dataclass
from enum import StrEnum

# pubspec.yaml의 version과 같은 모양: 1.2.3 또는 1.2.3+45. 빌드 번호(+ 뒤)는 스토어가 쓰는 값이라 비교하지 않는다.
_VERSION = re.compile(r"(\d{1,4})\.(\d{1,4})\.(\d{1,4})(?:\+\d{1,9})?")


class InvalidVersion(ValueError):
    pass


@dataclass(frozen=True, order=True)
class AppVersion:
    major: int
    minor: int
    patch: int

    def __str__(self) -> str:
        return f"{self.major}.{self.minor}.{self.patch}"


class Update(StrEnum):
    REQUIRED = "required"  # 최소 지원 버전보다 낮다. 앱은 업데이트 안내만 보인다.
    RECOMMENDED = "recommended"  # 쓸 수는 있지만 더 새 버전이 있다. 닫을 수 있는 안내를 보인다.
    NONE = "none"


def parse_version(text: str) -> AppVersion:
    found = _VERSION.fullmatch(text.strip())
    if found is None:
        raise InvalidVersion(f"버전은 1.2.3 모양이어야 합니다: {text!r}")
    return AppVersion(int(found[1]), int(found[2]), int(found[3]))


def decide_update(current: AppVersion, minimum: AppVersion, latest: AppVersion) -> Update:
    """최소 지원 버전보다 낮으면 required, 최신 버전보다 낮으면 recommended, 아니면 none.

    최소 지원 버전이 최신 버전보다 높게 잘못 설정돼 있어도 required가 먼저다. 막아야 할 버전을 놓치는 쪽보다 낫다.
    """
    if current < minimum:
        return Update.REQUIRED
    if current < latest:
        return Update.RECOMMENDED
    return Update.NONE


@dataclass(frozen=True)
class ReleasePolicy:
    """한 플랫폼의 버전 정책. 값은 설정(.env)에서 온다."""

    minimum: AppVersion
    latest: AppVersion
    store_url: str

    def advise(self, current: AppVersion) -> Update:
        return decide_update(current, self.minimum, self.latest)
