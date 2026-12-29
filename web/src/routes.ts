/** 웹의 주소 체계 (ADR-0033). 화면마다 주소가 하나씩 있다. React를 모르는 순수 함수만 둔다. */

export type Route = "login" | "signup" | "account" | "privacy" | "terms" | "licenses" | "notFound";

const paths: Record<Exclude<Route, "notFound">, string> = {
  login: "/",
  signup: "/signup",
  account: "/account",
  privacy: "/privacy",
  terms: "/terms",
  licenses: "/licenses",
};

const titles: Record<Route, string> = {
  login: "로그인",
  signup: "회원가입",
  account: "내 정보",
  privacy: "개인정보 처리방침",
  terms: "이용약관",
  licenses: "오픈소스 라이선스",
  notFound: "찾을 수 없는 주소",
};

/** 주소의 경로를 화면으로 바꾼다. 끝의 `/`는 있어도 없어도 같은 화면이고, 대소문자는 구분한다. */
export function matchRoute(pathname: string): Route {
  const path = pathname.length > 1 ? pathname.replace(/\/+$/, "") || "/" : pathname;
  const found = (Object.keys(paths) as (keyof typeof paths)[]).find((route) => paths[route] === path);
  return found ?? "notFound";
}

export function pathFor(route: Exclude<Route, "notFound">): string {
  return paths[route];
}

/** 브라우저 탭 제목. 화면 이름을 앞에, 서비스 이름을 뒤에 둔다. */
export function pageTitle(route: Route): string {
  return `${titles[route]} · signal`;
}

/**
 * 로그인 상태와 맞지 않는 화면이면 보낼 주소, 맞으면 null.
 *
 * 로그인했는데 로그인·가입 화면이면 내 정보로, 로그인하지 않았는데 내 정보면 로그인으로 보낸다.
 * 처리방침, 이용약관, 오픈소스 라이선스, 없는 주소는 로그인과 상관없이 그대로 보인다.
 */
export function redirectFor(route: Route, signedIn: boolean): string | null {
  if (signedIn && (route === "login" || route === "signup")) {
    return paths.account;
  }
  if (!signedIn && route === "account") {
    return paths.login;
  }
  return null;
}

/** 검색 엔진이 수집하지 않아야 하는 화면. 내 정보는 개인 화면이고, 없는 주소와 라이선스 목록은 찾아올 내용이 아니다. */
export function hiddenFromSearch(route: Route): boolean {
  return route === "account" || route === "licenses" || route === "notFound";
}
