"""바꾼 수치 확인 (domain/checking/settings.py, ADR-0028).

후지모토의 실제 선언과, 비율·선택지·켜기끄기를 쓰는 미너비니식 선언으로 확인한다.
"""

from signals.domain.checking.chart.fujimoto import SYSTEM as FUJIMOTO
from signals.domain.checking.settings import Problem, check_overrides
from signals.domain.checking.system import Kind, LessThan, Parameter


def _fujimoto(overrides):
    return check_overrides(FUJIMOTO.parameters, FUJIMOTO.rules, overrides)


def test_values_inside_the_rules_pass_and_nothing_changed_passes():
    assert _fujimoto({}) == []
    assert _fujimoto({"rsi_buy": 25, "rsi_sell": 75.5, "macd_fast": 8, "sequence_window": 10}) == []


def test_unknown_keys_wrong_types_and_out_of_range_values_are_each_reported():
    problems = _fujimoto({"rsi_buy": 150, "rsi_period": 2.5, "macd_signal": "9", "tenkan": True, "volume": 3})
    assert problems == [
        Problem("rsi_buy", "RSI 매수, 이 값 이하은(는) 1~99 사이여야 합니다."),
        Problem("rsi_period", "RSI 기간은(는) 정수여야 합니다."),
        Problem("macd_signal", "MACD 시그널은(는) 숫자여야 합니다."),
        Problem("tenkan", "일목 전환선은(는) 숫자여야 합니다."),  # true는 숫자가 아니다
        Problem("volume", "알 수 없는 수치입니다: volume"),
    ]


def test_relations_use_defaults_for_values_the_user_did_not_change():
    """빠른 선만 30으로 바꿔도 느린 선 기본값 26과 비교해야 한다 (바꾼 값만 저장하므로)."""
    assert _fujimoto({"macd_fast": 30}) == [
        Problem("macd_fast", "MACD 빠른 선(30일)은(는) MACD 느린 선(26일)보다 작아야 합니다.")
    ]
    assert _fujimoto({"rsi_buy": 80}) == [
        Problem("rsi_buy", "RSI 매수, 이 값 이하(80)은(는) RSI 매도, 이 값 이상(70)보다 작아야 합니다.")
    ]
    # 둘 다 바꿔서 관계가 맞으면 통과
    assert _fujimoto({"macd_fast": 30, "macd_slow": 60}) == []
    # 사슬: 전환선 < 기준선 < 선행스팬 B
    assert [p.key for p in _fujimoto({"kijun": 60})] == ["kijun"]  # 60 ≥ 선행스팬 B 52


def test_integral_floats_count_as_integers():
    assert _fujimoto({"rsi_period": 14.0}) == []


MINERVINI_LIKE = (
    Parameter("short_ma", "단기선", 50, minimum=10, maximum=100, kind=Kind.INTEGER, unit="일"),
    Parameter("mid_ma", "중기선", 150, minimum=50, maximum=200, kind=Kind.INTEGER, unit="일"),
    Parameter("stop_loss", "손절", 0.08, minimum=0.01, maximum=0.10, kind=Kind.RATIO),
    Parameter("basis", "돌파 판정 기준", "close", kind=Kind.CHOICE, choices=(("close", "종가"), ("high", "장중 고가"))),
    Parameter("ma_break_exit", "50일선 이탈 매도", True, kind=Kind.TOGGLE),
)
MINERVINI_RULES = (LessThan("short_ma", "mid_ma"),)


def test_ratio_choice_and_toggle_kinds():
    check = lambda o: check_overrides(MINERVINI_LIKE, MINERVINI_RULES, o)  # noqa: E731
    assert check({"stop_loss": 0.07, "basis": "high", "ma_break_exit": False}) == []
    assert check({"stop_loss": 0.15}) == [Problem("stop_loss", "손절은(는) 1%~10% 사이여야 합니다.")]
    assert check({"basis": "open"}) == [Problem("basis", "돌파 판정 기준은(는) 종가, 장중 고가 중 하나여야 합니다.")]
    assert check({"ma_break_exit": 1}) == [
        Problem("ma_break_exit", "50일선 이탈 매도은(는) 켜기·끄기 값이어야 합니다.")
    ]
    assert check({"short_ma": 160}) == [Problem("short_ma", "단기선은(는) 10일~100일 사이여야 합니다.")]
    assert check({"mid_ma": 50, "short_ma": 60}) == [
        Problem("short_ma", "단기선(60일)은(는) 중기선(50일)보다 작아야 합니다.")
    ]
