import { useState } from "react";
import { login, type Member, signup } from "./accountApi";
import { requestGoogleCode, webRedirectUri } from "./googleAuth";
import { buttonLabel, deviceLocale, labels, loginProviders, regionFromLocale } from "./loginProviders";

type Mode = "login" | "signup";

type Props = {
  /** 로그인과 회원가입은 주소가 다르다 (`/`, `/signup`). 어느 쪽인지는 주소가 정한다 (ADR-0033). */
  mode: Mode;
  onMode: (mode: Mode) => void;
  onEnter: (token: string, member: Member) => void;
  onPolicy: () => void;
  onTerms: () => void;
  onLicenses: () => void;
  /** 처음 보일 안내. 세션이 만료되어 이 화면으로 왔을 때 그 이유를 보인다 (ADR-0039). */
  initialNotice?: string;
  locale?: string;
  iphone?: boolean;
};

const googleClientId = import.meta.env.VITE_GOOGLE_CLIENT_ID ?? "";

export default function AuthScreen({
  mode,
  onMode,
  onEnter,
  onPolicy,
  onTerms,
  onLicenses,
  initialNotice = "",
  locale = deviceLocale(),
  iphone = /iPhone|iPad/.test(navigator.userAgent),
}: Props) {
  const [notice, setNotice] = useState(initialNotice);
  const [ageAffirmed, setAgeAffirmed] = useState(false);
  const [termsAgreed, setTermsAgreed] = useState(false);
  const [marketing, setMarketing] = useState(false);
  const [chinaAccepted, setChinaAccepted] = useState(false);
  const [busy, setBusy] = useState(false);
  const region = regionFromLocale(locale);
  const buttons = loginProviders(locale, iphone);
  const verb = mode === "login" ? "로그인" : "가입";

  async function choose(provider: string) {
    const name = labels[provider] ?? provider;
    if (provider !== "google") {
      setNotice(`${name} 연결은 아직 없습니다. 받는 정보도 없습니다.`);
      return;
    }
    if (!googleClientId) {
      setNotice(
        "구글 로그인을 쓰려면 웹의 VITE_GOOGLE_CLIENT_ID와 서버 .env의 GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET이 필요합니다.",
      );
      return;
    }
    if (mode === "signup" && !ageAffirmed) {
      setNotice("만 14세 이상임을 확인해 주세요.");
      return;
    }
    if (mode === "signup" && !termsAgreed) {
      setNotice("이용약관을 읽고 동의해 주세요.");
      return;
    }
    if (mode === "signup" && region === "CN" && !chinaAccepted) {
      setNotice("처리 고지를 확인하고 별도로 동의해 주세요.");
      return;
    }
    setBusy(true);
    setNotice("");
    try {
      const credential = await requestGoogleCode(googleClientId);
      const session =
        mode === "signup"
          ? await signup({
              credential,
              redirectUri: webRedirectUri,
              ageAffirmed,
              termsAgreed,
              marketingOptIn: marketing,
              region,
              chinaNoticeAccepted: chinaAccepted,
            })
          : await login(credential, webRedirectUri);
      onEnter(session.token, session.member);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "로그인에 실패했습니다.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main>
      <p className="where">웹</p>
      <h1>{mode === "login" ? "로그인" : "회원가입"}</h1>
      {mode === "login" ? (
        <p className="note">가입할 때 쓴 소셜 계정으로 들어옵니다. 비밀번호 칸은 없습니다.</p>
      ) : (
        <p className="note">비밀번호는 만들지 않습니다. 공급자 이름과 그 공급자가 준 번호로 사람을 구분합니다.</p>
      )}
      <p className="note">만 14세 미만은 가입할 수 없습니다.</p>
      {region === "CN" ? (
        <p className="note">
          처리 전 고지: 로그인 식별을 위해 공급자가 준 번호와 확인된 이메일을 이 서버의 데이터베이스에 저장합니다.
          민감정보는 받지 않습니다. 서버를 실행하는 컴퓨터가 중국 밖에 있으면 정보가 중국 밖에 저장됩니다.
        </p>
      ) : null}
      {mode === "signup" ? (
        <>
          <label className="choice">
            <input type="checkbox" checked={ageAffirmed} onChange={(event) => setAgeAffirmed(event.target.checked)} />
            <span>만 14세 이상입니다.</span>
          </label>
          <label className="choice">
            <input type="checkbox" checked={termsAgreed} onChange={(event) => setTermsAgreed(event.target.checked)} />
            <span>이용약관을 읽었고 동의합니다. 동의해야 가입할 수 있습니다.</span>
          </label>
          <label className="choice">
            <input type="checkbox" checked={marketing} onChange={(event) => setMarketing(event.target.checked)} />
            <span>이벤트·홍보 안내를 받겠습니다. 거절해도 가입할 수 있습니다.</span>
          </label>
          {region === "CN" ? (
            <label className="choice">
              <input
                type="checkbox"
                checked={chinaAccepted}
                onChange={(event) => setChinaAccepted(event.target.checked)}
              />
              <span>위 고지를 확인했고, 그 처리에 동의합니다.</span>
            </label>
          ) : null}
        </>
      ) : null}
      <p className="region">지역 {region || "그 밖"}</p>
      <div className="links">
        <button type="button" className="text-link" onClick={onTerms}>
          이용약관
        </button>
        <button type="button" className="text-link" onClick={onPolicy}>
          개인정보 처리방침
        </button>
        <button type="button" className="text-link" onClick={onLicenses}>
          오픈소스 라이선스
        </button>
      </div>
      <div className="auth-actions">
        {buttons.map((provider) => (
          <button key={provider} type="button" className="provider" disabled={busy} onClick={() => choose(provider)}>
            {buttonLabel(provider, verb)}
          </button>
        ))}
      </div>
      {notice ? <p className="notice">{notice}</p> : null}
      <div className="links">
        {mode === "login" ? (
          <button
            type="button"
            className="text-link"
            onClick={() => {
              onMode("signup");
              setNotice("");
            }}
          >
            회원가입
          </button>
        ) : (
          <button
            type="button"
            className="text-link"
            onClick={() => {
              onMode("login");
              setNotice("");
            }}
          >
            로그인
          </button>
        )}
      </div>
    </main>
  );
}
