/**
 * 웹에 묶여 나가는 라이브러리의 라이선스 목록을 만든다 (ADR-0043).
 *
 * `package.json`의 `dependencies`에서 시작해 그 라이브러리가 쓰는 것까지 따라가며 `node_modules`에서 읽는다.
 * 빌드할 때만 쓰는 것(`devDependencies`)은 브라우저로 나가지 않으므로 넣지 않는다.
 * 빌드 때 돌아가는 코드라 Node의 파일 기능을 쓴다. 화면 코드는 이 파일을 직접 import하지 않는다.
 */
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";

export type OssLicense = {
  name: string;
  version: string;
  /** SPDX 표기. 예: MIT */
  license: string;
  /** 라이선스 전문. 저작권 고지가 여기 들어 있다. */
  text: string;
};

/** 가져다 쓰면 우리 코드의 공개 의무가 생길 수 있는 계열. 목록에 있으면 빌드를 멈춘다. */
const COPYLEFT = /\b[AL]?GPL\b/i;

const LICENSE_FILE = /^(licen[sc]e|copying|notice)(\.|-|$)/i;

type Manifest = {
  name?: string;
  version?: string;
  license?: unknown;
  dependencies?: Record<string, string>;
  optionalDependencies?: Record<string, string>;
};

function readManifest(dir: string): Manifest {
  return JSON.parse(readFileSync(join(dir, "package.json"), "utf8")) as Manifest;
}

/** Node가 찾는 것과 같은 순서로, 쓰는 쪽 폴더에서 위로 올라가며 `node_modules/<name>`을 찾는다. */
function findPackage(name: string, from: string): string | null {
  let dir = from;
  for (;;) {
    const candidate = join(dir, "node_modules", name);
    if (existsSync(join(candidate, "package.json"))) {
      return candidate;
    }
    const parent = dirname(dir);
    if (parent === dir) {
      return null;
    }
    dir = parent;
  }
}

function readLicenseText(dir: string): string {
  const files = readdirSync(dir)
    .filter((file) => LICENSE_FILE.test(file))
    .sort();
  return files
    .map((file) => readFileSync(join(dir, file), "utf8").trim())
    .join("\n\n")
    .trim();
}

/**
 * `root`(웹 폴더)의 실행 의존성 전체를 이름순으로 돌려준다.
 *
 * 라이선스를 알 수 없거나 전문 파일이 없거나 GPL 계열이면 던진다. 고지 없이 내보내는 것보다 빌드가 멈추는 편이 낫다.
 */
export function collectLicenses(root: string): OssLicense[] {
  const found = new Map<string, OssLicense>();
  const visit = (name: string, from: string, optional: boolean) => {
    const dir = findPackage(name, from);
    if (dir === null) {
      if (optional) {
        return;
      }
      throw new Error(`라이선스 목록: ${name}을 node_modules에서 찾지 못했습니다. npm ci를 먼저 실행하세요.`);
    }
    const manifest = readManifest(dir);
    const version = manifest.version ?? "";
    const key = `${name}@${version}`;
    if (found.has(key)) {
      return;
    }
    const license = typeof manifest.license === "string" ? manifest.license.trim() : "";
    if (!license) {
      throw new Error(`라이선스 목록: ${key}의 package.json에 license가 없습니다. 직접 확인해야 합니다.`);
    }
    if (COPYLEFT.test(license)) {
      throw new Error(`라이선스 목록: ${key}는 ${license}입니다. GPL 계열은 쓰기 전에 확인해야 합니다 (ADR-0043).`);
    }
    const text = readLicenseText(dir);
    if (!text) {
      throw new Error(`라이선스 목록: ${key}에 라이선스 전문 파일이 없습니다. 직접 확인해야 합니다.`);
    }
    found.set(key, { name, version, license, text });
    for (const dependency of Object.keys(manifest.dependencies ?? {})) {
      visit(dependency, dir, false);
    }
    for (const dependency of Object.keys(manifest.optionalDependencies ?? {})) {
      visit(dependency, dir, true);
    }
  };
  for (const name of Object.keys(readManifest(root).dependencies ?? {})) {
    visit(name, root, false);
  }
  return [...found.values()].sort((a, b) => a.name.localeCompare(b.name) || a.version.localeCompare(b.version));
}
