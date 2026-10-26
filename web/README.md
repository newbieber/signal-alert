# hujimoto 웹

브라우저 화면이다. 첫 화면은 로그인과 회원가입이다. 비밀번호 칸은 없다. 버튼 순서는 기기 지역을 따른다. 화면은 React와 TypeScript로 그리고, 개발 서버는 Vite다. 구글 가입은 서버 `http://127.0.0.1:8010` 의 `/v1/accounts`를 부른다.

명령은 Windows PowerShell과 Mac이 같다. `web` 폴더에서 실행한다.

```
npm install
npm run dev
```

주소는 `http://127.0.0.1:5173` 이다.

구글 버튼이 실제로 열리려면 `web/.env`에 `VITE_GOOGLE_CLIENT_ID`를 넣는다. `.env.example`을 복사한다. 시크릿은 서버 `.env`에만 둔다. 명령은 Windows PowerShell과 Mac이 같다.
