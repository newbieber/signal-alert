import { useCallback, useEffect, useState } from "react";

/** 이 웹 안에서 옮겨 온 화면인지 표시한다. 뒤로 가기가 사이트 밖으로 나가는지 알려고 쓴다. */
const inAppState = { inApp: true };

/**
 * 지금 주소의 경로와, 주소를 바꾸는 함수 (History API, ADR-0033).
 *
 * `go`는 브라우저 이력에 쌓아서 뒤로 가기가 직전 화면으로 돌아간다. 로그인 상태 때문에 자동으로 보낼 때는
 * `replace`를 써서, 뒤로 갔을 때 다시 튕기지 않게 한다.
 */
export function usePath(): [string, (path: string, options?: { replace?: boolean }) => void] {
  const [path, setPath] = useState(window.location.pathname);

  useEffect(() => {
    const onPop = () => setPath(window.location.pathname);
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  const go = useCallback((next: string, options?: { replace?: boolean }) => {
    if (next === window.location.pathname) {
      return;
    }
    if (options?.replace) {
      window.history.replaceState(window.history.state, "", next);
    } else {
      window.history.pushState(inAppState, "", next);
    }
    setPath(next);
    window.scrollTo(0, 0);
  }, []);

  return [path, go];
}

/** 직전 화면이 이 웹 안이면 뒤로 가고, 밖에서 바로 들어왔으면 `fallback`으로 간다. */
export function goBack(go: (path: string) => void, fallback: string): void {
  if ((window.history.state as { inApp?: boolean } | null)?.inApp) {
    window.history.back();
  } else {
    go(fallback);
  }
}
