/**
 * 웹 페이지의 보안 헤더 (ADR-0042). React를 모르는 순수 함수만 둔다. 빌드 설정(vite.config.ts)이 가져다 쓴다.
 *
 * CSP는 이 페이지가 어디에서 무엇을 불러와도 되는지를 브라우저에 알려 준다. 남이 끼워 넣은 스크립트가 돌지 못하게 해서,
 * 탭에 둔 로그인 토큰을 훔쳐 가는 일(XSS)을 막는다.
 */

const LOCAL_SERVER = "http://127.0.0.1:8010";

/** 서버 주소에서 출처(프로토콜, 호스트, 포트)만 뽑는다. 비었거나 주소가 아니면 로컬 서버다. */
export function serverOrigin(serverUrl: string | undefined): string {
  try {
    return new URL(serverUrl || LOCAL_SERVER).origin;
  } catch {
    return LOCAL_SERVER;
  }
}

/**
 * 허용하는 것.
 *
 * - 우리 것: 같은 출처의 스크립트, 스타일, 그림, 글꼴.
 * - 서버: API를 부를 주소 하나.
 * - 구글 로그인: 구글이 안내하는 네 가지 주소 (스크립트, 스타일, 틀, 통신).
 *
 * 인라인 스크립트와 eval은 허용하지 않는다 (`unsafe-inline`, `unsafe-eval`을 넣지 않는다).
 */
export function directives(serverUrl: string | undefined): Record<string, string[]> {
  return {
    "default-src": ["'self'"],
    "script-src": ["'self'", "https://accounts.google.com/gsi/client"],
    "style-src": ["'self'", "https://accounts.google.com/gsi/style"],
    "img-src": ["'self'", "data:"],
    "font-src": ["'self'"],
    "connect-src": ["'self'", serverOrigin(serverUrl), "https://accounts.google.com/gsi/"],
    "frame-src": ["https://accounts.google.com/gsi/"],
    "object-src": ["'none'"],
    "base-uri": ["'self'"],
    "form-action": ["'self'"],
  };
}

function join(rules: Record<string, string[]>): string {
  return Object.entries(rules)
    .map(([name, values]) => `${name} ${values.join(" ")}`)
    .join("; ");
}

/** 페이지의 `<meta>`에 넣는 CSP. `frame-ancestors`는 meta에서 듣지 않아 뺀다. */
export function metaPolicy(serverUrl: string | undefined): string {
  return join(directives(serverUrl));
}

/** 웹을 내보내는 서버가 응답 헤더로 붙여야 하는 것. `vite preview`에도 같은 값을 건다. */
export function securityHeaders(serverUrl: string | undefined): Record<string, string> {
  return {
    "Content-Security-Policy": join({ ...directives(serverUrl), "frame-ancestors": ["'none'"] }),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
  };
}
