# signal 웹

브라우저에서 쓰는 화면이다. 첫 화면은 로그인·회원가입이고 비밀번호 칸은 없으며, 로그인 버튼 순서는 기기 지역을 따른다. 화면은 React와 TypeScript로 만들고 개발 서버는 Vite를 쓴다. 구글 가입은 서버 `http://127.0.0.1:8010` 의 `/v1/accounts`를 호출한다.

명령은 Windows PowerShell과 Mac이 같다. `web` 폴더에서 실행한다.

```
npm install
npm run dev
```

주소는 `http://127.0.0.1:5173` 이다.

구글 버튼이 실제로 동작하려면 `.env.example`을 복사해 `web/.env`를 만들고 `VITE_GOOGLE_CLIENT_ID`를 넣는다. 시크릿은 서버 `.env`에만 둔다. 서버 주소가 로컬이 아니면 `VITE_SERVER_URL`에 넣고, 서버 `.env`의 `SIGNAL_CORS_ORIGINS`에 이 웹의 주소를 더한다. 명령은 Windows PowerShell과 Mac이 같다.

## 지원 범위

주요 브라우저 모두에 들어온 지 30개월이 지난 기능만 쓴다 (Baseline Widely Available, [ADR-0035](../docs/adr/0035-support-range.md)). `vite.config.ts`의 `build.target`에 적혀 있다.

## 주소

화면마다 주소가 있다 ([ADR-0033](../docs/adr/0033-web-routes.md)). 규칙은 `src/routes.ts`에 있다.

| 주소 | 화면 |
| --- | --- |
| `/` | 로그인. 로그인했으면 `/account`로 간다 |
| `/signup` | 회원가입 |
| `/account` | 내 정보. 로그인하지 않았으면 `/`로 간다 |
| `/privacy` | 개인정보 처리방침. 로그인 없이 보인다 |
| `/terms` | 이용약관. 본문은 서버에서 받는다. 로그인 없이 보인다 |
| `/licenses` | 오픈소스 라이선스. 로그인 없이 보인다 |
| 그 밖 | 찾을 수 없는 주소 |

배포할 서버는 모든 경로에 `index.html`을 주어야 새로 고침이 된다.

## 오픈소스 라이선스

`/licenses`의 목록은 빌드할 때 `node_modules`에서 만든다 ([ADR-0043](../docs/adr/0043-open-source-licenses.md)). 손으로 적는 곳이 없다. 규칙은 `src/ossLicenses.ts`에 있다.

- `dependencies`에 라이브러리를 더하면 다음 빌드부터 목록에 들어간다. `devDependencies`는 브라우저로 나가지 않으므로 들어가지 않는다.
- 라이선스 표기나 전문이 없거나 GPL 계열이면 **빌드가 멈춘다.** 그 라이브러리를 직접 확인한 뒤 ADR-0043을 고친다.

## 보안 헤더

빌드하면 페이지의 `<head>`에 CSP가 들어간다 ([ADR-0042](../docs/adr/0042-security-headers.md)). 규칙은 `src/csp.ts`에 있다. 스크립트는 같은 출처와 구글 로그인만, API 호출은 `VITE_SERVER_URL`의 서버 한 곳만 허용한다. 인라인 스크립트는 돌지 않는다.

- 외부 자원(글꼴, 그림, 스크립트)을 새로 쓰면 `src/csp.ts`에 그 출처를 더해야 한다. 안 더하면 브라우저가 막고 콘솔에 이유가 나온다.
- 개발 서버(`npm run dev`)에는 CSP가 없다. 빌드한 결과는 `npm run preview`로 확인한다.
- **웹을 내보내는 서버는 `securityHeaders()`가 돌려주는 헤더를 응답에 붙여야 한다.** 다른 사이트의 틀에 넣는 것을 막는 헤더는 `<meta>`로는 안 된다. `npm run preview`는 이미 붙인다.

## 시각 주고받기

서버로 시각을 보내거나 받는 기능을 만들 때는 [컨벤션 7-1](../docs/conventions.md#7-1-시각-주고받기-앱웹--서버)을 따른다. 순간은 `toISOString()`(UTC)으로 보내고, 화면에 보일 때만 `Intl.DateTimeFormat`으로 바꾼다.

## 커밋 전 확인

포맷·린트는 Biome, 타입 검사는 `tsc`다 (설정 `biome.json`, 고른 이유 [ADR-0008](../docs/adr/0008-conventions.md)). 명령은 공통이다.

```text
npm run format
npm run check
npm run typecheck
npm test
```

테스트는 Node에 들어 있는 `node:test`로 돌린다. 지금은 주소 규칙(`src/routes.test.ts`) 8개와 CSP 규칙(`src/csp.test.ts`) 6개다.
