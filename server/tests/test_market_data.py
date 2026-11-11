"""시세 출처는 설정 값 하나로 고르고, 어댑터가 없는 값이면 서버가 뜨기 전에 막는다."""

import pytest
from pydantic import ValidationError

from signals.adapters.market_data import build_market_data
from signals.adapters.market_data.toss import TossMarketData
from signals.core.config import Settings


def _settings(**overrides) -> Settings:
    values = {
        "slack_webhook_url": "https://example.invalid",
        "tossinvest_client_id": "id",
        "tossinvest_client_secret": "secret",
    }
    return Settings(**(values | overrides))


def test_default_source_is_toss(monkeypatch):
    monkeypatch.delenv("SIGNAL_MARKET_DATA", raising=False)
    assert isinstance(build_market_data(_settings()), TossMarketData)


def test_source_from_environment(monkeypatch):
    monkeypatch.setenv("SIGNAL_MARKET_DATA", "toss")
    assert isinstance(build_market_data(_settings()), TossMarketData)


@pytest.mark.parametrize("value", ["kis", "koscom", "TOSS", ""])
def test_source_without_adapter_is_rejected(monkeypatch, value):
    monkeypatch.setenv("SIGNAL_MARKET_DATA", value)
    with pytest.raises(ValidationError):
        _settings()
