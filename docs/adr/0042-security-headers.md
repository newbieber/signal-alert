# ADR-0042: 서버 응답과 웹 페이지에 보안 헤더를 붙인다

- 상태: 결정됨 (2026-12-29, 사용자가 "보편적인 기준으로" 정하라고 함)
- 날짜: 2026-12-29
- 관련: [docs/dev-checklist/items/05-security.md](../dev-checklist/items/05-security.md) 5-4, [ADR-0039](0039-session-expiry.md) (세션), [ADR-0040](0040-rate-limit.md) (요청 횟수 제한), [ADR-0033](0033-web-routes.md) (웹 주소)

## 맥락

웹은 로그인 토큰을 탭의 저장소(`sessionStorage`)에 둔다. 페이지에 남의 스크립트가 한 줄이라도 끼어들면 그 토큰을 읽어 갈 수 있다(XSS). React가 글을 그릴 때 알아서 무해하게 바꿔 주지만, 그것 하나에만 기대고 있었다. 서버 응답에도 브라우저에게 "이렇게만 다뤄라"고 알려 주는 헤더가 없었다.

## 결정

기준은 OWASP가 권하는 보안 헤더 목록이다. 서버(API)와 웹(페이지)은 성격이 달라 따로 정한다.

### 서버 (API)

모든 응답에 붙인다. 404, 422, 429, 브라우저의 확인 요청(`OPTIONS`)에도 붙는다 (`api/security_headers.py`).

| 헤더 | 값 | 뜻 |
| --- | --- | --- |
| `Content-Security-Policy` | `default-src 'none'; frame-ancestors 'none'` | JSON만 주므로 아무것도 불러오지 못하게 한다. 응답이 문서로 열려도 스크립트가 돌지 않는다 |
| `X-Content-Type-Options` | `nosniff` | 응답의 종류를 브라우저가 내용을 보고 짐작하지 못하게 한다 |
| `X-Frame-Options` | `DENY` | 다른 사이트의 틀 안에 넣지 못하게 한다 (옛 브라우저용) |
| `Referrer-Policy` | `no-referrer` | 어디서 왔는지 알리지 않는다 |
| `Cache-Control` | `no-store` | **로그인한 요청의 응답에만.** 그 회원의 정보를 브라우저나 중간 서버가 저장해 두지 못하게 한다 |
| `Strict-Transport-Security` | `max-age=31536000; includeSubDomains` | **`SIGNAL_HSTS=true`일 때만.** 한 번 HTTPS로 온 브라우저가 1년 동안 HTTPS로만 온다 |

- API 문서 화면(`/docs`, `/redoc`, `/openapi.json`)에는 CSP를 붙이지 않는다. 밖에서 스크립트를 불러오는 화면이라 붙이면 깨진다. 나머지 헤더는 붙는다.
- HSTS는 기본이 꺼짐이다. HTTP로 띄운 동안에는 뜻이 없고, 켠 채로 인증서가 깨지면 1년 동안 접속할 수 없게 된다. HTTPS로 서비스하기 시작할 때 켠다.
- 이미 붙어 있는 헤더는 덮어쓰지 않는다.

### 웹 (페이지)

| 무엇 | 어디서 불러와도 되나 |
| --- | --- |
| 스크립트 | 같은 출처, 구글 로그인 스크립트 (`https://accounts.google.com/gsi/client`) |
| 스타일 | 같은 출처, 구글 로그인 스타일 |
| 통신(API 호출) | 같은 출처, **설정한 서버 한 곳**(`VITE_SERVER_URL`), 구글 로그인 |
| 그림 | 같은 출처, `data:` |
| 틀(iframe) | 구글 로그인 |
| 플러그인(`object`) | 없음 |

- **인라인 스크립트와 `eval`을 허용하지 않는다.** `unsafe-inline`, `unsafe-eval`을 넣지 않았다. 페이지에 스크립트가 끼어들어도 돌지 않는다.
- 규칙은 `web/src/csp.ts` 한 곳에 있다. 빌드할 때 페이지의 `<meta>`에 넣는다(`vite.config.ts`). 웹을 내보내는 서버가 헤더를 붙이지 못해도 페이지가 스스로 지킨다.
- 구글 로그인에 허용한 네 주소는 구글이 안내하는 값이다.
- 개발 서버(`npm run dev`)에는 넣지 않는다. Vite가 바뀐 코드를 바로 반영하려고 인라인 스크립트를 쓴다.

**웹을 내보내는 서버가 응답 헤더로 붙여야 하는 것**이 따로 있다. `<meta>`로는 안 되는 것들이다. `web/src/csp.ts`의 `securityHeaders()`가 그 목록이고, `npm run preview`는 이 값을 그대로 붙인다.

| 헤더 | 값 |
| --- | --- |
| `Content-Security-Policy` | 위 규칙 + `frame-ancestors 'none'` |
| `X-Frame-Options` | `DENY` |
| `X-Content-Type-Options` | `nosniff` |
| `Referrer-Policy` | `strict-origin-when-cross-origin` |
| `Permissions-Policy` | `camera=(), microphone=(), geolocation=()` |
| `Strict-Transport-Security` | `max-age=31536000; includeSubDomains` (HTTPS일 때) |

## 점검 목록 5-4의 공격별 정리

| 공격 | 어디서 막나 |
| --- | --- |
| SQL 삽입 | 쿼리를 SQLAlchemy로 만들고 값은 바인딩한다. 문자열을 이어 붙이지 않는다 |
| XSS | React가 글을 그릴 때 무해하게 바꾼다. HTML을 그대로 넣는 곳이 없다. 그 위에 이 ADR의 CSP |
| CSRF | 쿠키로 로그인하지 않는다. 토큰을 `Authorization` 헤더로 보내므로 다른 사이트가 대신 보낼 수 없다 |
| 남의 데이터 접근 | 내 정보와 내 수치 API가 로그인한 회원의 것만 다룬다. 주소에 회원 번호를 받지 않는다 |
| 무차별 대입, 과다 요청 | 요청 횟수 제한 ([ADR-0040](0040-rate-limit.md)) |
| 열린 리다이렉트 | 로그인 뒤 돌아갈 주소를 서버가 정한 값 하나(`postmessage`)만 받는다. 앱은 앱 안의 경로만 받는다 |
| 서버 쪽 요청 위조(SSRF) | 사용자가 준 주소로 서버가 요청하지 않는다. 시세, 구글, 슬랙의 주소는 코드와 설정에 있다 |
| 다른 사이트의 틀에 넣기 | `X-Frame-Options`, `frame-ancestors` |

## 알고 가는 것

- **구글 로그인이 이 CSP 아래에서 되는지 확인하지 못했다.** 구글 클라이언트 설정이 있어야 눌러 볼 수 있다. 허용한 주소는 구글의 안내를 따랐지만, 실제로 눌러 봐야 한다. 수동 점검표에 넣었다.
- **웹을 내보내는 서버의 헤더는 배포할 때 설정해야 한다.** 그 전에는 `<meta>`의 CSP만 적용된다. 틀에 넣는 것을 막는 `frame-ancestors`와 `X-Frame-Options`는 `<meta>`로는 안 된다.
- API 문서 화면을 운영에서도 열어 둘지는 정하지 않았다. 닫는 것이 보통이다.
- CSP를 어긴 시도를 모아 보는 기능(report)은 넣지 않았다. 받을 곳이 없다.

## 확인한 것 (2026-12-29)

- 서버 테스트 7개: 200·404·422·401·429와 확인 요청 응답에 모두 붙는지, API 문서 화면이 그대로 열리는지, HSTS가 기본은 꺼짐이고 켜면 붙는지, 로그인한 요청에만 `no-store`가 붙는지, CORS 헤더와 같이 있는지.
- 웹 테스트 6개: 인라인·eval·모든 출처를 허용하지 않는지, API는 설정한 서버 한 곳인지, `<meta>`와 응답 헤더의 차이.
- 빌드한 웹과 임시 서버를 띄워 실제 브라우저로 확인했다.
  - 화면이 뜨고 스타일이 적용된다.
  - 허용한 서버에서 이용약관 14개 조항을 받아 온다.
  - 페이지에 끼워 넣은 인라인 스크립트가 **실행되지 않는다.**
  - 다른 곳으로 보내는 요청(`fetch`)과 그림 불러오기가 **막힌다.**
- 임시 서버의 응답과 `npm run preview`의 응답에 헤더가 붙은 것을 직접 확인했다.

**아직 확인하지 못한 것**: 구글 로그인, 배포한 서버에서의 헤더.

## 다시 볼 때

- 구글 로그인을 실제로 눌러 볼 때. 막히면 브라우저 콘솔에 나오는 주소를 `csp.ts`에 더한다.
- 배포 환경을 정할 때. 웹 서버에 헤더를 설정하고, HTTPS가 되면 `SIGNAL_HSTS`를 켠다. API 문서 화면을 닫을지 정한다.
- 웹에 차트나 다른 외부 자원을 넣을 때. 필요한 출처만 `csp.ts`에 더한다.
- 광고나 분석 도구를 넣을 때. 허용할 출처가 크게 늘어난다.
