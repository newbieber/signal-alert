import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv, type Plugin } from "vite";
import { metaPolicy, securityHeaders } from "./src/csp.ts";
import { collectLicenses } from "./src/ossLicenses.ts";

/**
 * 빌드한 페이지의 `<head>` 맨 앞에 CSP를 넣는다 (ADR-0042).
 *
 * 웹을 내보내는 서버가 헤더를 붙이지 못해도 페이지가 스스로 지키게 하려는 것이다.
 * 개발 서버(`npm run dev`)에는 넣지 않는다. Vite가 바뀐 코드를 바로 반영하려고 인라인 스크립트를 쓰기 때문이다.
 */
function cspMeta(policy: string): Plugin {
  return {
    name: "signal-csp-meta",
    apply: "build",
    transformIndexHtml: () => [
      { tag: "meta", attrs: { "http-equiv": "Content-Security-Policy", content: policy }, injectTo: "head-prepend" },
    ],
  };
}

/**
 * 화면이 `virtual:oss-licenses`로 가져다 쓰는 라이선스 목록을 만든다 (ADR-0043).
 *
 * 손으로 적은 목록은 라이브러리를 올리거나 더할 때 어긋나므로, 빌드할 때마다 `node_modules`에서 새로 읽는다.
 */
function ossLicenses(): Plugin {
  const id = "virtual:oss-licenses";
  return {
    name: "signal-oss-licenses",
    resolveId: (source) => (source === id ? `\0${id}` : null),
    load: (resolved) =>
      resolved === `\0${id}` ? `export default ${JSON.stringify(collectLicenses(process.cwd()))};` : null,
  };
}

export default defineConfig(({ mode }) => {
  const serverUrl = loadEnv(mode, process.cwd(), "VITE_").VITE_SERVER_URL;
  return {
    plugins: [react(), ossLicenses(), cspMeta(metaPolicy(serverUrl))],
    // 지원할 브라우저 범위 (ADR-0035). Vite 기본값과 같지만, Vite를 올릴 때 조용히 바뀌지 않게 적어 둔다.
    build: { target: "baseline-widely-available" },
    server: {
      host: "127.0.0.1",
      port: 5173,
      strictPort: true,
    },
    // 빌드한 결과를 띄워 볼 때(`npm run preview`)는 배포할 서버가 붙여야 하는 헤더를 그대로 붙인다.
    preview: { headers: securityHeaders(serverUrl) },
  };
});
