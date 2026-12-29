// 서버 주소는 환경마다 달라서 빌드할 때 VITE_SERVER_URL로 넣는다. 비어 있으면 로컬 서버다.
export const serverUrl = `${(import.meta.env.VITE_SERVER_URL || "http://127.0.0.1:8010").replace(/\/+$/, "")}/`;

export type HealthResponse = {
  status: string;
  symbols: string[];
  run_at: { local_time: string; time_zone: string };
  next_run: string;
};

function isHealthResponse(value: unknown): value is HealthResponse {
  if (typeof value !== "object" || value === null) {
    return false;
  }
  const body = value as Record<string, unknown>;
  return (
    typeof body.status === "string" &&
    Array.isArray(body.symbols) &&
    body.symbols.every((item) => typeof item === "string") &&
    typeof body.run_at === "object" &&
    body.run_at !== null &&
    typeof (body.run_at as Record<string, unknown>).local_time === "string" &&
    typeof (body.run_at as Record<string, unknown>).time_zone === "string" &&
    typeof body.next_run === "string"
  );
}

export async function fetchHealth(): Promise<HealthResponse> {
  const response = await fetch(serverUrl);
  if (!response.ok) {
    throw new Error(`서버 응답 ${response.status}`);
  }
  const body: unknown = await response.json();
  if (!isHealthResponse(body)) {
    throw new Error("서버 응답 형식이 예상과 다릅니다.");
  }
  return body;
}
