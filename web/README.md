# signal 웹

브라우저에서 쓰는 화면이다. 첫 화면은 로그인·회원가입이고 비밀번호 칸은 없으며, 로그인 버튼 순서는 기기 지역을 따른다. 화면은 React와 TypeScript로 만들고 개발 서버는 Vite를 쓴다. 구글 가입은 서버 `http://127.0.0.1:8010` 의 `/v1/accounts`를 호출한다.

명령은 Windows PowerShell과 Mac이 같다. `web` 폴더에서 실행한다.

```
npm install
npm run dev
```

주소는 `http://127.0.0.1:5173` 이다.

구글 버튼이 실제로 동작하려면 `.env.example`을 복사해 `web/.env`를 만들고 `VITE_GOOGLE_CLIENT_ID`를 넣는다. 시크릿은 서버 `.env`에만 둔다. 서버 주소가 로컬이 아니면 `VITE_SERVER_URL`에 넣고, 서버 `.env`의 `SIGNAL_CORS_ORIGINS`에 이 웹의 주소를 더한다. 명령은 Windows PowerShell과 Mac이 같다.

## 시각 주고받기

서버로 시각을 보내거나 받는 기능을 만들 때는 [컨벤션 7-1](../docs/conventions.md#7-1-시각-주고받기-앱웹--서버)을 따른다. 순간은 `toISOString()`(UTC)으로 보내고, 화면에 보일 때만 `Intl.DateTimeFormat`으로 바꾼다.

## 커밋 전 확인

포맷·린트는 Biome, 타입 검사는 `tsc`다 (설정 `biome.json`, 고른 이유 [ADR-0008](../docs/adr/0008-conventions.md)). 명령은 공통이다.

```text
npm run format
npm run check
npm run typecheck
```
