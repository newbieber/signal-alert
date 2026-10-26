"""프레임워크에 기대지 않는 종목."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Symbol:
    code: str
