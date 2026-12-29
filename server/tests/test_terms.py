"""이용약관과 가입할 때의 동의 (ADR-0041)."""

import json

from signals.domain.accounts.membership import TERMS_REQUIRED
from signals.domain.accounts.terms import TERMS_VERSION, terms_document
from tests.test_accounts import FakeGoogle, _client, _login, _signup


def _text(document: dict) -> str:
    return json.dumps(document, ensure_ascii=False)


def test_terms_say_what_the_service_does_not_do():
    text = _text(terms_document(""))
    assert "주문을 내지 않습니다" in text
    assert "권하지 않습니다" in text
    assert "수익을 약속하지 않습니다" in text
    assert "앞날을 보장하지 않습니다" in text
    assert "투자 자문이나 투자 권유가 아닙니다" in text


def test_terms_do_not_waive_liability_for_intent_or_gross_negligence():
    # 고의·중과실 책임까지 없앤 약관 조항은 효력이 없다. 면책 조항 바로 뒤에 이 문장이 있어야 한다.
    text = _text(terms_document(""))
    assert "고의나 중대한 과실" in text
    assert text.index("책임지지 않습니다") < text.index("고의나 중대한 과실")


def test_terms_give_notice_periods_for_changes_and_let_members_leave():
    text = _text(terms_document(""))
    assert "시행 7일 전" in text
    assert "시행 30일 전" in text
    assert "탈퇴할 수 있습니다" in text
    assert "회원에게 유리한 쪽" in text


def test_terms_have_numbered_articles_in_order_and_the_effective_date():
    document = terms_document("")
    titles = [article["title"] for article in document["articles"]]
    numbered = [title for title in titles if title.startswith("제")]
    assert [title.split("조")[0] for title in numbered] == [f"제{n}" for n in range(1, len(numbered) + 1)]
    assert titles[-1] == "부칙"
    assert document["version"] == TERMS_VERSION
    assert TERMS_VERSION in document["articles"][-1]["paragraphs"][0]
    assert all(article["paragraphs"] for article in document["articles"])


def test_terms_show_the_contact_when_there_is_one():
    assert "help@signal.example" in _text(terms_document("help@signal.example"))
    assert "공지와 도움말" in _text(terms_document(""))


def test_terms_have_no_exclamation_or_sales_words():
    text = _text(terms_document(""))
    for word in ("!", "추천합니다", "기회", "보장합니다"):
        assert word not in text


def test_terms_endpoint_is_public_and_uses_the_support_contact(tmp_path, monkeypatch):
    with _client(tmp_path, monkeypatch, support_contact="help@signal.example") as client:
        response = client.get("/v1/terms")
    assert response.status_code == 200
    assert response.json()["version"] == TERMS_VERSION
    assert "help@signal.example" in response.text


def test_signup_without_agreeing_is_rejected_before_google(tmp_path, monkeypatch):
    google = FakeGoogle()
    with _client(tmp_path, monkeypatch, google) as client:
        response = client.post("/v1/accounts/signup", json=_signup(terms_agreed=False, credential="do-not-call"))
    assert response.status_code == 400
    assert response.json()["detail"] == TERMS_REQUIRED
    assert google.calls == []


def test_signup_request_must_say_whether_the_terms_were_agreed(tmp_path, monkeypatch):
    body = _signup()
    del body["terms_agreed"]
    with _client(tmp_path, monkeypatch) as client:
        assert client.post("/v1/accounts/signup", json=body).status_code == 422


def test_agreed_version_and_time_are_stored_and_shown_to_the_member(tmp_path, monkeypatch):
    with _client(tmp_path, monkeypatch) as client:
        joined = client.post("/v1/accounts/signup", json=_signup()).json()
        headers = {"Authorization": f"Bearer {joined['token']}"}
        viewed = client.get("/v1/accounts/me", headers=headers).json()
        # 정정이나 처리정지처럼 회원을 고쳐 돌려주는 응답에서도 동의 기록이 빠지지 않는다.
        corrected = client.patch("/v1/accounts/me", headers=headers, json={"marketing_opt_in": True}).json()
        again = client.post("/v1/accounts/login", json=_login()).json()["member"]
    for member in (joined["member"], viewed, corrected, again):
        assert member["terms_version"] == TERMS_VERSION
        assert member["terms_agreed_at"].endswith("Z")
    # 저장은 초 단위다(가입 응답은 저장하기 전의 값이라 더 잘게 나온다). 같은 순간인지만 본다.
    assert viewed["terms_agreed_at"][:19] == joined["member"]["terms_agreed_at"][:19]
    assert viewed["terms_agreed_at"] == corrected["terms_agreed_at"] == again["terms_agreed_at"]
