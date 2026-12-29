import assert from "node:assert/strict";
import { test } from "node:test";
import { directives, metaPolicy, securityHeaders, serverOrigin } from "./csp.ts";

test("서버 주소에서 출처만 쓰고, 비었거나 틀리면 로컬 서버다", () => {
  assert.equal(serverOrigin("https://api.signal.example/v1/"), "https://api.signal.example");
  assert.equal(serverOrigin("http://127.0.0.1:8019"), "http://127.0.0.1:8019");
  assert.equal(serverOrigin(""), "http://127.0.0.1:8010");
  assert.equal(serverOrigin(undefined), "http://127.0.0.1:8010");
  assert.equal(serverOrigin("주소 아님"), "http://127.0.0.1:8010");
});

test("인라인 스크립트, eval, 모든 출처를 허용하지 않는다", () => {
  const policy = securityHeaders("https://api.signal.example")["Content-Security-Policy"];
  assert.ok(!policy.includes("unsafe-inline"));
  assert.ok(!policy.includes("unsafe-eval"));
  assert.ok(!policy.includes("*"));
  assert.ok(policy.includes("object-src 'none'"));
  assert.ok(policy.includes("base-uri 'self'"));
});

test("API는 설정한 서버 한 곳만 부를 수 있다", () => {
  const connect = directives("https://api.signal.example")["connect-src"];
  assert.deepEqual(connect, ["'self'", "https://api.signal.example", "https://accounts.google.com/gsi/"]);
});

test("스크립트는 우리 것과 구글 로그인 스크립트만 불러온다", () => {
  assert.deepEqual(directives("")["script-src"], ["'self'", "https://accounts.google.com/gsi/client"]);
});

test("meta에는 frame-ancestors를 넣지 않고, 응답 헤더에는 넣는다", () => {
  assert.ok(!metaPolicy("").includes("frame-ancestors"));
  assert.ok(securityHeaders("")["Content-Security-Policy"].includes("frame-ancestors 'none'"));
});

test("응답 헤더에는 CSP 말고도 네 가지가 더 있다", () => {
  const headers = securityHeaders("");
  assert.equal(headers["X-Content-Type-Options"], "nosniff");
  assert.equal(headers["X-Frame-Options"], "DENY");
  assert.equal(headers["Referrer-Policy"], "strict-origin-when-cross-origin");
  assert.equal(headers["Permissions-Policy"], "camera=(), microphone=(), geolocation=()");
});
