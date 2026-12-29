import { useEffect, useState } from "react";
import AccountHome from "./AccountHome";
import AuthScreen from "./AuthScreen";
import Licenses from "./Licenses";
import NotFound from "./NotFound";
import PrivacyPolicy from "./PrivacyPolicy";
import { hiddenFromSearch, matchRoute, pageTitle, pathFor, redirectFor } from "./routes";
import Terms from "./Terms";
import { goBack, usePath } from "./usePath";
import { useSession } from "./useSession";

/** 주소에 맞는 화면을 고른다 (ADR-0033). 로그인 상태와 맞지 않는 주소면 맞는 화면으로 보낸다. */
export default function App() {
  const [path, go] = usePath();
  const session = useSession();
  // 로그인이 끝나 로그인 화면으로 보낼 때 그 이유. 로그인 화면이 한 번 보여 준다.
  const [signedOutReason, setSignedOutReason] = useState("");
  const route = matchRoute(path);
  const signedIn = session.member !== null;
  const redirect = session.ready ? redirectFor(route, signedIn) : null;

  useEffect(() => {
    document.title = pageTitle(route);
    let robots = document.querySelector<HTMLMetaElement>('meta[name="robots"]');
    if (hiddenFromSearch(route)) {
      if (!robots) {
        robots = document.createElement("meta");
        robots.name = "robots";
        document.head.append(robots);
      }
      robots.content = "noindex";
    } else {
      robots?.remove();
    }
  }, [route]);

  useEffect(() => {
    if (redirect) {
      go(redirect, { replace: true });
    }
  }, [redirect, go]);

  if (route === "privacy") {
    return <PrivacyPolicy onBack={() => goBack(go, pathFor(signedIn ? "account" : "login"))} />;
  }
  if (route === "terms") {
    return <Terms onBack={() => goBack(go, pathFor(signedIn ? "account" : "signup"))} />;
  }
  if (route === "licenses") {
    return <Licenses onBack={() => goBack(go, pathFor(signedIn ? "account" : "login"))} />;
  }
  if (route === "notFound") {
    return <NotFound onHome={() => go(pathFor("login"))} />;
  }
  if (!session.ready || redirect) {
    return (
      <main>
        <p className="where">웹</p>
        <h1>{route === "account" ? "내 정보" : route === "signup" ? "회원가입" : "로그인"}</h1>
      </main>
    );
  }
  if (route === "account" && session.member) {
    return (
      <AccountHome
        token={session.token}
        member={session.member}
        onMember={session.setMember}
        onLeave={session.leave}
        onSignedOut={(reason) => {
          setSignedOutReason(reason);
          session.leave();
        }}
        onPolicy={() => go(pathFor("privacy"))}
        onTerms={() => go(pathFor("terms"))}
        onLicenses={() => go(pathFor("licenses"))}
      />
    );
  }
  return (
    <AuthScreen
      mode={route === "signup" ? "signup" : "login"}
      onMode={(mode) => go(pathFor(mode))}
      onEnter={(token, member) => {
        setSignedOutReason("");
        session.enter(token, member);
      }}
      initialNotice={signedOutReason}
      onPolicy={() => go(pathFor("privacy"))}
      onTerms={() => go(pathFor("terms"))}
      onLicenses={() => go(pathFor("licenses"))}
    />
  );
}
