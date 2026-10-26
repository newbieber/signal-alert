export const providers = {
  KR: ["google", "apple", "kakao", "naver"],
  JP: ["google", "apple", "line", "yahoo_japan"],
  TW: ["google", "apple", "line"],
  TH: ["google", "apple", "line"],
  CN: ["wechat", "apple"],
} as const;

export const defaultProviders = ["google", "apple"] as const;

export const labels: Record<string, string> = {
  google: "구글",
  apple: "애플",
  kakao: "카카오",
  naver: "네이버",
  line: "라인",
  yahoo_japan: "야후재팬",
  wechat: "위챗",
};

export function regionFromLocale(locale: string): string {
  const text = locale.trim().replaceAll("_", "-");
  if (!text) {
    return "";
  }
  const parts = text.split("-").filter((part) => part.length > 0);
  const last = parts[parts.length - 1] ?? "";
  if (parts.length >= 2 && /^[A-Za-z]{2}$/.test(last)) {
    return last.toUpperCase();
  }
  if (parts.length === 1 && /^[A-Za-z]{2}$/.test(last)) {
    return last.toUpperCase();
  }
  return "";
}

export function deviceLocale(): string {
  const tagged = navigator.languages.find((item) => /[-_][A-Za-z]{2}$/.test(item));
  return tagged ?? navigator.language;
}

export function loginProviders(locale: string, iphone = false): string[] {
  const region = regionFromLocale(locale);
  const table = providers as Record<string, readonly string[]>;
  const chosen = [...(table[region] ?? defaultProviders)];
  if (iphone && !chosen.includes("apple")) {
    chosen.push("apple");
  }
  return chosen;
}

function particle(name: string): string {
  const last = [...name].at(-1) ?? "";
  const code = last.codePointAt(0) ?? 0;
  if (code < 0xac00 || code > 0xd7a3) {
    return "로";
  }
  const batchim = (code - 0xac00) % 28;
  if (batchim === 0 || batchim === 8) {
    return "로";
  }
  return "으로";
}

export function buttonLabel(provider: string, verb: "로그인" | "가입"): string {
  const name = labels[provider] ?? provider;
  return `${name}${particle(name)} ${verb}`;
}
