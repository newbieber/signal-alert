"""기기 지역에 따라 로그인 버튼 순서를 정한다. 앞에 있을수록 먼저 보여 준다.

실제로 연결하는 첫 공급자는 구글이다. 카카오·네이버·라인은 구글과 애플 뒤에 둔다.
중국은 구글 로그인이 막히는 경우가 많아서 위챗을 앞에 둔다.
"""

PROVIDERS: dict[str, tuple[str, ...]] = {
    "KR": ("google", "apple", "kakao", "naver"),
    "JP": ("google", "apple", "line", "yahoo_japan"),
    "TW": ("google", "apple", "line"),
    "TH": ("google", "apple", "line"),
    "CN": ("wechat", "apple"),
}

DEFAULT: tuple[str, ...] = ("google", "apple")

LABELS: dict[str, str] = {
    "google": "Google",
    "apple": "Apple",
    "kakao": "Kakao",
    "naver": "Naver",
    "line": "LINE",
    "yahoo_japan": "Yahoo! JAPAN",
    "wechat": "WeChat",
}


def region_from_locale(locale: str) -> str:
    """`en-KR`처럼 지역이 붙어 있으면 언어가 아니라 지역을 쓴다."""
    text = locale.strip().replace("_", "-")
    if not text:
        return ""
    parts = [part for part in text.split("-") if part]
    if len(parts) >= 2 and len(parts[-1]) == 2 and parts[-1].isalpha():
        return parts[-1].upper()
    if len(parts) == 1 and len(parts[0]) == 2 and parts[0].isalpha():
        return parts[0].upper()
    return ""


def login_providers(locale: str, *, iphone: bool = False) -> tuple[str, ...]:
    region = region_from_locale(locale)
    chosen = list(PROVIDERS.get(region, DEFAULT))
    if iphone and "apple" not in chosen:
        chosen.append("apple")
    return tuple(chosen)
