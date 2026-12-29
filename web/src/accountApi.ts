import { serverUrl } from "./health";

const root = serverUrl.replace(/\/$/, "");
const storageKey = "signal.session";

export type AccessItem = {
  action: string;
  at: string;
};

/** 열람에 보이는 내 수치 한 묶음. 저장한 그대로이고 기본값은 없다. 이름과 보일 값은 서버가 준다. */
export type SavedSetting = {
  scope: string;
  name: string;
  overrides: { key: string; name: string; value: boolean | number | string; text: string }[];
  has_conditions: boolean;
  alerts: { key: string; name: string }[] | null; // null이면 모든 조건
  updated_at: string;
};

export type Member = {
  provider: string;
  subject: string;
  email: string | null;
  marketing_opt_in: boolean;
  processing_suspended: boolean;
  age_affirmed_at: string;
  china_notice_at: string | null;
  policy_version: string;
  created_at: string;
  /** 가입할 때 동의한 이용약관 (ADR-0041). 약관이 생기기 전에 가입했으면 null이다. */
  terms_version: string | null;
  terms_agreed_at: string | null;
  access: AccessItem[];
  settings: SavedSetting[];
};

export type Session = {
  token: string;
  member: Member;
};

export type SignupBody = {
  credential: string;
  redirectUri: string;
  ageAffirmed: boolean;
  termsAgreed: boolean;
  marketingOptIn: boolean;
  region: string;
  chinaNoticeAccepted: boolean;
};

/** 서버가 요청을 거절했을 때. `status`가 401이면 로그인이 끝난 것이다 (세션 만료 포함, ADR-0039). */
export class ApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

/** 로그인이 끝나서 거절된 것인지. 이때는 저장한 토큰을 지우고 로그인 화면으로 보낸다. */
export function isSignedOut(error: unknown): boolean {
  return error instanceof ApiError && error.status === 401;
}

function detail(body: unknown, status: number): string {
  if (typeof body === "object" && body !== null && "detail" in body) {
    const value = (body as { detail: unknown }).detail;
    if (typeof value === "string") {
      return value;
    }
  }
  return `요청을 처리하지 못했습니다. (${status})`;
}

async function read(response: Response): Promise<unknown> {
  const text = await response.text();
  if (!text) {
    return null;
  }
  return JSON.parse(text) as unknown;
}

function isMember(value: unknown): value is Member {
  if (typeof value !== "object" || value === null) {
    return false;
  }
  const body = value as Record<string, unknown>;
  return (
    typeof body.provider === "string" &&
    typeof body.subject === "string" &&
    Array.isArray(body.access) &&
    Array.isArray(body.settings)
  );
}

async function send(path: string, init: RequestInit): Promise<unknown> {
  const response = await fetch(`${root}${path}`, { ...init, cache: "no-store" });
  const body = await read(response);
  if (!response.ok) {
    throw new ApiError(detail(body, response.status), response.status);
  }
  return body;
}

export function savedToken(): string {
  return sessionStorage.getItem(storageKey) ?? "";
}

export function saveToken(token: string): void {
  sessionStorage.setItem(storageKey, token);
}

export function clearToken(): void {
  sessionStorage.removeItem(storageKey);
}

export async function signup(body: SignupBody): Promise<Session> {
  const payload = await send("/v1/accounts/signup", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      provider: "google",
      credential: body.credential,
      redirect_uri: body.redirectUri,
      age_affirmed: body.ageAffirmed,
      terms_agreed: body.termsAgreed,
      marketing_opt_in: body.marketingOptIn,
      region: body.region,
      china_notice_accepted: body.chinaNoticeAccepted,
    }),
  });
  return sessionFrom(payload);
}

export async function login(credential: string, redirectUri: string): Promise<Session> {
  const payload = await send("/v1/accounts/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      provider: "google",
      credential,
      redirect_uri: redirectUri,
    }),
  });
  return sessionFrom(payload);
}

export type TermsDocument = {
  version: string;
  articles: { title: string; paragraphs: string[] }[];
};

function isTerms(value: unknown): value is TermsDocument {
  if (typeof value !== "object" || value === null) {
    return false;
  }
  const body = value as Record<string, unknown>;
  return (
    typeof body.version === "string" &&
    Array.isArray(body.articles) &&
    body.articles.every(
      (article) =>
        typeof article === "object" &&
        article !== null &&
        typeof (article as Record<string, unknown>).title === "string" &&
        Array.isArray((article as Record<string, unknown>).paragraphs),
    )
  );
}

/** 이용약관 본문 (`GET /v1/terms`, ADR-0041). 로그인 없이 부른다. */
export async function fetchTerms(): Promise<TermsDocument> {
  const payload = await send("/v1/terms", {});
  if (!isTerms(payload)) {
    throw new Error("이용약관 형식이 예상과 다릅니다.");
  }
  return payload;
}

export async function viewMember(token: string): Promise<Member> {
  const payload = await send("/v1/accounts/me", { headers: auth(token) });
  if (!isMember(payload)) {
    throw new Error("회원 정보 형식이 예상과 다릅니다.");
  }
  return payload;
}

export async function correctMarketing(token: string, marketingOptIn: boolean): Promise<Member> {
  const payload = await send("/v1/accounts/me", {
    method: "PATCH",
    headers: { ...auth(token), "Content-Type": "application/json" },
    body: JSON.stringify({ marketing_opt_in: marketingOptIn }),
  });
  if (!isMember(payload)) {
    throw new Error("회원 정보 형식이 예상과 다릅니다.");
  }
  return payload;
}

export async function setSuspended(token: string, suspended: boolean): Promise<Member> {
  const payload = await send("/v1/accounts/me/suspension", {
    method: suspended ? "POST" : "DELETE",
    headers: auth(token),
  });
  if (!isMember(payload)) {
    throw new Error("회원 정보 형식이 예상과 다릅니다.");
  }
  return payload;
}

export async function logout(token: string): Promise<void> {
  await send("/v1/accounts/session", { method: "DELETE", headers: auth(token) });
}

export async function withdraw(token: string): Promise<void> {
  await send("/v1/accounts/me", { method: "DELETE", headers: auth(token) });
}

function auth(token: string): HeadersInit {
  return { Authorization: `Bearer ${token}` };
}

function sessionFrom(payload: unknown): Session {
  if (typeof payload !== "object" || payload === null) {
    throw new Error("로그인 응답 형식이 예상과 다릅니다.");
  }
  const body = payload as { token?: unknown; member?: unknown };
  if (typeof body.token !== "string" || !isMember(body.member)) {
    throw new Error("로그인 응답 형식이 예상과 다릅니다.");
  }
  return { token: body.token, member: body.member };
}
