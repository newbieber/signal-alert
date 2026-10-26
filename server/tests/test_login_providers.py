from hujimoto.domain.accounts.login_providers import login_providers


def test_korea_puts_google_before_kakao():
    buttons = login_providers("ko-KR")
    assert buttons[0] == "google"
    assert buttons.index("apple") > buttons.index("google")
    assert buttons.index("kakao") > buttons.index("apple")
    assert buttons.index("naver") > buttons.index("kakao")


def test_english_language_with_korea_region_still_uses_korea():
    assert login_providers("en-KR")[0] == "google"
    assert "kakao" in login_providers("en-KR")


def test_united_states_is_google_then_apple():
    assert login_providers("en-US") == ("google", "apple")


def test_japan_puts_google_before_line():
    buttons = login_providers("ja-JP")
    assert buttons[0] == "google"
    assert buttons.index("line") > buttons.index("google")


def test_china_starts_with_wechat():
    assert login_providers("zh-CN") == ("wechat", "apple")


def test_iphone_keeps_apple_without_moving_it_ahead_of_google():
    assert login_providers("ko-KR", iphone=True)[0] == "google"
