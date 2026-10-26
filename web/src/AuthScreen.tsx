import { useEffect, useState } from "react";
import AccountHome from "./AccountHome";
import {
  clearToken,
  login,
  saveToken,
  savedToken,
  signup,
  viewMember,
  type Member,
} from "./accountApi";
import { requestGoogleCode, webRedirectUri } from "./googleAuth";
import PrivacyPolicy from "./PrivacyPolicy";
import { buttonLabel, deviceLocale, labels, loginProviders, regionFromLocale } from "./loginProviders";

type Mode = "login" | "signup";

type Props = {
  locale?: string;
  iphone?: boolean;
};

const googleClientId = import.meta.env.VITE_GOOGLE_CLIENT_ID ?? "";

export default function AuthScreen({
  locale = deviceLocale(),
  iphone = /iPhone|iPad/.test(navigator.userAgent),
}: Props) {
  const [mode, setMode] = useState<Mode>("login");
  const [notice, setNotice] = useState("");
  const [showPolicy, setShowPolicy] = useState(false);
  const [ageAffirmed, setAgeAffirmed] = useState(false);
  const [marketing, setMarketing] = useState(false);
  const [chinaAccepted, setChinaAccepted] = useState(false);
  const [busy, setBusy] = useState(false);
  const [token, setToken] = useState("");
  const [member, setMember] = useState<Member | null>(null);
  const [ready, setReady] = useState(savedToken() === "");
  const region = regionFromLocale(locale);
  const buttons = loginProviders(locale, iphone);
  const verb = mode === "login" ? "로그인" : "가입";

  useEffect(() => {
    const stored = savedToken();
    if (!stored) {
      return;
    }
    let gone = false;
    viewMember(stored)
      .then((next) => {
        if (gone) {
          return;
        }
        setToken(stored);
        setMember(next);
      })
      .catch(() => {
        clearToken();
      })
      .finally(() => {
        if (!gone) {
          setReady(true);
        }
      });
    return () => {
      gone = true;
    };
  }, []);

  function leave() {
    clearToken();
    setToken("");
    setMember(null);
    setNotice("");
    setMode("login");
  }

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
              marketingOptIn: marketing,
              region,
              chinaNoticeAccepted: chinaAccepted,
            })
          : await login(credential, webRedirectUri);
      saveToken(session.token);
      setToken(session.token);
      setMember(session.member);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "로그인에 실패했습니다.");
    } finally {
      setBusy(false);
    }
  }

  if (!ready) {
    return (
      <main>
        <p className="where">웹</p>
        <h1>로그인</h1>
      </main>
    );
  }

  if (showPolicy) {
    return <PrivacyPolicy onBack={() => setShowPolicy(false)} />;
  }

  if (token && member) {
    return (
      <AccountHome
        token={token}
        member={member}
        onMember={setMember}
        onLeave={leave}
        onPolicy={() => setShowPolicy(true)}
      />
    );
  }

  return (
    <main>
      <p className="where">웹</p>
      <h1>{mode === "login" ? "로그인" : "회원가입"}</h1>
      {mode === "login" ? (
        <p className="note">가입할 때 쓴 소셜 계정으로 들어옵니다. 비밀번호 칸은 없습니다.</p>
      ) : (
        <p className="note">
          비밀번호는 만들지 않습니다. 공급자 이름과 그 공급자가 준 번호로 사람을 구분합니다.
        </p>
      )}
      <p className="note">만 14세 미만은 가입할 수 없습니다.</p>
      {region === "CN" ? (
        <p className="note">
          처리 전 고지: 로그인 식별을 위해 공급자가 준 번호와 확인된 이메일을 이 서버의 데이터베이스에
          저장합니다. 민감정보는 받지 않습니다. 서버를 실행하는 컴퓨터가 중국 밖에 있으면 정보가 중국 밖에
          저장됩니다.
        </p>
      ) : null}
      {mode === "signup" ? (
        <>
          <label className="choice">
            <input
              type="checkbox"
              checked={ageAffirmed}
              onChange={(event) => setAgeAffirmed(event.target.checked)}
            />
            <span>만 14세 이상입니다.</span>
          </label>
          <label className="choice">
            <input
              type="checkbox"
              checked={marketing}
              onChange={(event) => setMarketing(event.target.checked)}
            />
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
        <button type="button" className="text-link" onClick={() => setShowPolicy(true)}>
          개인정보 처리방침
        </button>
      </div>
      <div className="auth-actions">
        {buttons.map((provider) => (
          <button
            key={provider}
            type="button"
            className="provider"
            disabled={busy}
            onClick={() => choose(provider)}
          >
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
              setMode("signup");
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
              setMode("login");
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
