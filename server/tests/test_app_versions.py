"""앱 버전 판정과 `/v1/app-versions/{platform}` (ADR-0036)."""

import pytest
from fastapi.testclient import TestClient

from signals.api.app import create_app
from signals.domain.releases.versions import InvalidVersion, Update, decide_update, parse_version
from tests.test_http import _settings


def _decide(current: str, minimum: str, latest: str) -> Update:
    return decide_update(parse_version(current), parse_version(minimum), parse_version(latest))


def test_below_minimum_is_required_even_by_one_patch():
    assert _decide("1.2.2", "1.2.3", "1.5.0") is Update.REQUIRED
    assert _decide("0.9.9", "1.0.0", "1.0.0") is Update.REQUIRED


def test_at_or_above_minimum_but_below_latest_is_recommended():
    assert _decide("1.2.3", "1.2.3", "1.5.0") is Update.RECOMMENDED
    assert _decide("1.4.9", "1.2.3", "1.5.0") is Update.RECOMMENDED


def test_latest_or_newer_needs_no_update():
    assert _decide("1.5.0", "1.2.3", "1.5.0") is Update.NONE
    assert _decide("2.0.0", "1.2.3", "1.5.0") is Update.NONE


def test_versions_compare_as_numbers_not_text():
    assert _decide("1.10.0", "1.9.0", "1.10.0") is Update.NONE
    assert _decide("1.9.0", "1.10.0", "1.10.0") is Update.REQUIRED


def test_build_number_is_ignored():
    assert parse_version("1.2.3+45") == parse_version("1.2.3")


def test_default_policy_blocks_and_recommends_nothing():
    assert _decide("0.0.1", "0.0.0", "0.0.0") is Update.NONE


def test_minimum_above_latest_still_blocks():
    assert _decide("1.0.0", "2.0.0", "1.5.0") is Update.REQUIRED


@pytest.mark.parametrize("text", ["", "1.2", "1.2.3.4", "v1.2.3", "1.2.x", "1.2.3-beta", "99999.0.0"])
def test_malformed_versions_are_rejected(text):
    with pytest.raises(InvalidVersion):
        parse_version(text)


def _client(tmp_path, **update) -> TestClient:
    return TestClient(create_app(_settings(tmp_path).model_copy(update=update)))


def test_endpoint_tells_each_platform_its_own_policy_without_login(tmp_path):
    policy = {
        "android_min_version": "1.2.0",
        "android_latest_version": "1.4.0",
        "android_store_url": "https://play.example/signal",
        "ios_min_version": "1.0.0",
        "ios_latest_version": "1.1.0",
    }
    with _client(tmp_path, **policy) as client:
        android = client.get("/v1/app-versions/android", params={"current": "1.1.9+7"}).json()
        ios = client.get("/v1/app-versions/ios", params={"current": "1.1.0"}).json()
    assert android == {
        "platform": "android",
        "update": "required",
        "minimum_version": "1.2.0",
        "latest_version": "1.4.0",
        "store_url": "https://play.example/signal",
    }
    assert ios["update"] == "none"
    assert ios["store_url"] == ""


def test_endpoint_with_no_policy_set_never_asks_for_an_update(tmp_path):
    with _client(tmp_path) as client:
        body = client.get("/v1/app-versions/android", params={"current": "1.0.0"}).json()
    assert body["update"] == "none"


def test_endpoint_rejects_a_malformed_version_and_an_unknown_platform(tmp_path):
    with _client(tmp_path) as client:
        bad_version = client.get("/v1/app-versions/android", params={"current": "one"})
        missing = client.get("/v1/app-versions/android")
        bad_platform = client.get("/v1/app-versions/windows", params={"current": "1.0.0"})
    assert bad_version.status_code == 422
    assert "1.2.3 모양" in bad_version.json()["detail"]
    assert missing.status_code == 422
    assert bad_platform.status_code == 422


def test_server_does_not_start_with_a_malformed_policy_version(tmp_path):
    with pytest.raises(InvalidVersion):
        create_app(_settings(tmp_path).model_copy(update={"ios_min_version": "latest"}))
