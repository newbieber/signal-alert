import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  // 지원할 브라우저 범위 (ADR-0035). Vite 기본값과 같지만, Vite를 올릴 때 조용히 바뀌지 않게 적어 둔다.
  build: { target: "baseline-widely-available" },
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
  },
});
