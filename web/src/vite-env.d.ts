/// <reference types="vite/client" />

/** 빌드할 때 만드는 라이선스 목록 (`vite.config.ts`의 ossLicenses 플러그인, ADR-0043). */
declare module "virtual:oss-licenses" {
  const licenses: import("./ossLicenses").OssLicense[];
  export default licenses;
}

interface ImportMetaEnv {
  readonly VITE_GOOGLE_CLIENT_ID?: string;
  readonly VITE_SERVER_URL?: string;
}
