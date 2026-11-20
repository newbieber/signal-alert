"""내 수치 API (ADR-0028). 선언은 로그인 없이, 내 설정은 로그인해야 읽고 쓴다 (ADR-0026)."""

from fastapi.testclient import TestClient

from signals.api.app import create_app
from tests.test_accounts import FakeGoogle, _settings, _signup


def _client(tmp_path) -> TestClient:
    return TestClient(create_app(_settings(tmp_path), identity_source=FakeGoogle()))


def _token(client: TestClient, credential: str = "person-a") -> dict:
    token = client.post("/v1/accounts/signup", json=_signup(credential=credential)).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_methods_list_declarations_without_login(tmp_path):
    with _client(tmp_path) as client:
        body = client.get("/v1/methods").json()

    keys = [scope["key"] for scope in body["scopes"]]
    assert keys == ["fujimoto", "account"]
    fujimoto = body["scopes"][0]
    rsi_buy = next(p for p in fujimoto["parameters"] if p["key"] == "rsi_buy")
    assert rsi_buy == {
        "key": "rsi_buy",
        "name": "RSI 매수, 이 값 이하",
        "kind": "number",
        "unit": "",
        "default": 30,
        "minimum": 1,
        "maximum": 99,
        "choices": [],
    }
    assert {"smaller": "macd_fast", "larger": "macd_slow"} in fujimoto["rules"]
    assert [c["key"] for c in fujimoto["conditions"]][:2] == ["rsi_buy", "rsi_sell"]
    risk = next(p for p in body["scopes"][1]["parameters"] if p["key"] == "risk_pct")
    assert (risk["kind"], risk["default"]) == ("ratio", 0.01)


def test_my_settings_need_login(tmp_path):
    with _client(tmp_path) as client:
        assert client.get("/v1/me/settings/fujimoto").status_code == 401
        assert client.put("/v1/me/settings/fujimoto", json={"overrides": {}}).status_code == 401


def test_first_read_is_all_defaults_then_only_changed_values_are_kept(tmp_path):
    with _client(tmp_path) as client:
        auth = _token(client)
        first = client.get("/v1/me/settings/fujimoto", headers=auth).json()
        saved = client.put(
            "/v1/me/settings/fujimoto",
            headers=auth,
            json={"overrides": {"rsi_buy": 25, "rsi_sell": 70}, "alerts": ["rsi_buy", "macd_buy"]},
        )
        again = client.get("/v1/me/settings/fujimoto", headers=auth).json()

    assert first["overrides"] == {} and first["alerts"] is None and first["updated_at"] is None
    assert first["values"]["rsi_buy"] == 30
    assert saved.status_code == 200
    assert again["overrides"] == {"rsi_buy": 25}  # 기본값과 같은 70은 빼고 저장
    assert again["values"]["rsi_buy"] == 25 and again["values"]["rsi_sell"] == 70
    assert again["alerts"] == ["rsi_buy", "macd_buy"]
    assert again["updated_at"].endswith("Z")


def test_rejected_values_come_back_as_sentences_per_field(tmp_path):
    with _client(tmp_path) as client:
        auth = _token(client)
        bad = client.put(
            "/v1/me/settings/fujimoto", headers=auth, json={"overrides": {"macd_fast": 30, "tenkan": True}}
        )
        relation = client.put("/v1/me/settings/fujimoto", headers=auth, json={"overrides": {"macd_fast": 30}})
        alerts = client.put("/v1/me/settings/fujimoto", headers=auth, json={"alerts": ["buy_everything"]})
        unknown = client.put("/v1/me/settings/darvas", headers=auth, json={"overrides": {}})

    assert bad.status_code == 422
    assert bad.json()["problems"] == [{"key": "tenkan", "message": "일목 전환선은(는) 숫자여야 합니다."}]
    assert relation.json() == {
        "detail": "MACD 빠른 선(30일)은(는) MACD 느린 선(26일)보다 작아야 합니다.",
        "problems": [{"key": "macd_fast", "message": "MACD 빠른 선(30일)은(는) MACD 느린 선(26일)보다 작아야 합니다."}],
    }
    assert alerts.json()["detail"] == "알 수 없는 조건입니다: buy_everything"
    assert unknown.status_code == 404  # 판정 규칙이 아직 없는 매매법은 저장할 것이 없다


def test_account_values_are_saved_in_the_same_table_and_settings_are_per_member(tmp_path):
    with _client(tmp_path) as client:
        mine, yours = _token(client, "person-a"), _token(client, "person-b")
        client.put(
            "/v1/me/settings/account", headers=mine, json={"overrides": {"account_krw": 30000000, "risk_pct": 0.02}}
        )
        no_alerts = client.put("/v1/me/settings/account", headers=mine, json={"alerts": ["rsi_buy"]})
        mine_body = client.get("/v1/me/settings/account", headers=mine).json()
        yours_body = client.get("/v1/me/settings/account", headers=yours).json()

    assert mine_body["values"] == {"account_krw": 30000000, "account_usd": 0, "risk_pct": 0.02}
    assert no_alerts.json()["detail"] == "계좌와 위험에는 알림 받을 조건이 없습니다."
    assert yours_body["overrides"] == {}  # 남의 설정은 보이지 않는다


def test_my_page_shows_only_what_was_saved_with_names(tmp_path):
    """열람은 저장한 그대로를 보인다. 기본값은 회원의 정보가 아니라서 넣지 않는다 (면접 노트 Q14)."""
    with _client(tmp_path) as client:
        mine, yours = _token(client, "person-a"), _token(client, "person-b")
        before = client.get("/v1/accounts/me", headers=mine).json()
        client.put("/v1/me/settings/fujimoto", headers=mine, json={"overrides": {"rsi_buy": 25}, "alerts": ["rsi_buy"]})
        client.put("/v1/me/settings/account", headers=mine, json={"overrides": {"risk_pct": 0.02}})
        after = client.get("/v1/accounts/me", headers=mine).json()
        yours_body = client.get("/v1/accounts/me", headers=yours).json()

    assert before["settings"] == []
    fujimoto, account = after["settings"]  # 매매법 목록 순서 (fujimoto, account)
    assert fujimoto["scope"] == "fujimoto" and fujimoto["name"] == "후지모토 시게루"
    assert fujimoto["overrides"] == [{"key": "rsi_buy", "name": "RSI 매수, 이 값 이하", "value": 25, "text": "25"}]
    assert fujimoto["alerts"] == [{"key": "rsi_buy", "name": "RSI 매수"}]
    assert fujimoto["updated_at"].endswith("Z")
    assert account["overrides"] == [{"key": "risk_pct", "name": "거래당 위험", "value": 0.02, "text": "2%"}]
    assert fujimoto["has_conditions"] is True
    assert (account["has_conditions"], account["alerts"]) == (False, None)
    assert yours_body["settings"] == []  # 남의 설정은 보이지 않는다
