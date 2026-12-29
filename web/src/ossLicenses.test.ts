import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { collectLicenses } from "./ossLicenses.ts";

type Fake = { license?: string; text?: string; dependencies?: Record<string, string>; file?: string };

/** 임시 폴더에 가짜 프로젝트를 만든다. 키가 `a/node_modules/b`면 a 안에 겹쳐 설치된 b다. */
function project(
  dependencies: Record<string, string>,
  packages: Record<string, Fake>,
  dev: Record<string, string> = {},
) {
  const root = mkdtempSync(join(tmpdir(), "oss-"));
  writeFileSync(join(root, "package.json"), JSON.stringify({ name: "web", dependencies, devDependencies: dev }));
  for (const [path, fake] of Object.entries(packages)) {
    const dir = join(root, "node_modules", path);
    mkdirSync(dir, { recursive: true });
    const name = path.split("node_modules/").at(-1);
    writeFileSync(
      join(dir, "package.json"),
      JSON.stringify({ name, version: "1.0.0", license: fake.license, dependencies: fake.dependencies }),
    );
    if (fake.text !== undefined) {
      writeFileSync(join(dir, fake.file ?? "LICENSE"), fake.text);
    }
  }
  return root;
}

test("실행 의존성과 그것이 쓰는 것까지 이름순으로 모으고, 빌드 도구는 넣지 않는다", () => {
  const root = project(
    { b: "^1", a: "^1" },
    {
      a: { license: "MIT", text: "Copyright a" },
      b: { license: "Apache-2.0", text: "Copyright b", dependencies: { c: "^1" } },
      c: { license: "BSD-3-Clause", text: "Copyright c", file: "LICENSE.md" },
      tool: { license: "MIT", text: "Copyright tool" },
    },
    { tool: "^1" },
  );
  const list = collectLicenses(root);
  assert.deepEqual(
    list.map((item) => item.name),
    ["a", "b", "c"],
  );
  assert.deepEqual(list[2], { name: "c", version: "1.0.0", license: "BSD-3-Clause", text: "Copyright c" });
});

test("같은 것을 두 곳에서 써도 한 번만 넣고, 겹쳐 설치된 것도 찾는다", () => {
  const root = project(
    { a: "^1", b: "^1" },
    {
      a: { license: "MIT", text: "a", dependencies: { shared: "^1", inner: "^1" } },
      b: { license: "MIT", text: "b", dependencies: { shared: "^1" } },
      shared: { license: "ISC", text: "shared" },
      "a/node_modules/inner": { license: "MIT", text: "inner" },
    },
  );
  assert.deepEqual(
    collectLicenses(root).map((item) => item.name),
    ["a", "b", "inner", "shared"],
  );
});

test("라이선스 표기나 전문이 없으면 던진다", () => {
  assert.throws(() => collectLicenses(project({ a: "^1" }, { a: { text: "a" } })), /license가 없습니다/);
  assert.throws(() => collectLicenses(project({ a: "^1" }, { a: { license: "MIT" } })), /전문 파일이 없습니다/);
  assert.throws(() => collectLicenses(project({ a: "^1" }, {})), /찾지 못했습니다/);
});

test("GPL 계열이 끼어 있으면 던진다", () => {
  for (const license of ["GPL-3.0-only", "AGPL-3.0", "LGPL-2.1", "(MIT OR GPL-2.0)"]) {
    assert.throws(() => collectLicenses(project({ a: "^1" }, { a: { license, text: "a" } })), /GPL 계열/);
  }
});

test("지금 웹의 실제 의존성에서 목록이 만들어진다", () => {
  const list = collectLicenses(join(dirname(fileURLToPath(import.meta.url)), ".."));
  const names = list.map((item) => item.name);
  assert.ok(names.includes("react"));
  assert.ok(names.includes("react-dom"));
  assert.ok(!names.includes("vite"));
  for (const item of list) {
    assert.match(item.text, /copyright/i);
  }
});
