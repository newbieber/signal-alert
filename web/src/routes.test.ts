import assert from "node:assert/strict";
import { test } from "node:test";
import { hiddenFromSearch, matchRoute, pageTitle, pathFor, redirectFor } from "./routes.ts";

test("화면마다 주소가 하나씩 있고, 끝의 /는 있어도 같은 화면이다", () => {
  assert.equal(matchRoute("/"), "login");
  assert.equal(matchRoute("/signup"), "signup");
  assert.equal(matchRoute("/account"), "account");
  assert.equal(matchRoute("/privacy"), "privacy");
  assert.equal(matchRoute("/privacy/"), "privacy");
  assert.equal(matchRoute("/terms"), "terms");
  assert.equal(matchRoute("/licenses"), "licenses");
});

test("모르는 주소와 대소문자가 다른 주소는 없는 화면이다", () => {
  assert.equal(matchRoute("/nothing"), "notFound");
  assert.equal(matchRoute("/Privacy"), "notFound");
  assert.equal(matchRoute("/account/extra"), "notFound");
  assert.equal(matchRoute(""), "notFound");
});

test("pathFor로 만든 주소는 같은 화면으로 돌아온다", () => {
  for (const route of ["login", "signup", "account", "privacy", "terms", "licenses"] as const) {
    assert.equal(matchRoute(pathFor(route)), route);
  }
});

test("로그인했으면 로그인·가입 화면에서 내 정보로 보낸다", () => {
  assert.equal(redirectFor("login", true), "/account");
  assert.equal(redirectFor("signup", true), "/account");
  assert.equal(redirectFor("account", true), null);
});

test("로그인하지 않았으면 내 정보에서 로그인으로 보낸다", () => {
  assert.equal(redirectFor("account", false), "/");
  assert.equal(redirectFor("login", false), null);
  assert.equal(redirectFor("signup", false), null);
});

test("처리방침, 이용약관, 없는 주소는 로그인과 상관없이 그대로 보인다", () => {
  for (const signedIn of [true, false]) {
    assert.equal(redirectFor("privacy", signedIn), null);
    assert.equal(redirectFor("terms", signedIn), null);
    assert.equal(redirectFor("licenses", signedIn), null);
    assert.equal(redirectFor("notFound", signedIn), null);
  }
});

test("탭 제목은 화면마다 다르고 서비스 이름이 뒤에 온다", () => {
  const all = (["login", "signup", "account", "privacy", "terms", "licenses", "notFound"] as const).map(pageTitle);
  assert.equal(new Set(all).size, all.length);
  assert.equal(pageTitle("privacy"), "개인정보 처리방침 · signal");
});

test("내 정보와 없는 주소는 검색 엔진이 수집하지 않게 한다", () => {
  assert.equal(hiddenFromSearch("account"), true);
  assert.equal(hiddenFromSearch("notFound"), true);
  assert.equal(hiddenFromSearch("licenses"), true);
  assert.equal(hiddenFromSearch("login"), false);
  assert.equal(hiddenFromSearch("privacy"), false);
  assert.equal(hiddenFromSearch("terms"), false);
});
