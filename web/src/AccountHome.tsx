import { useState } from "react";
import { correctMarketing, isSignedOut, logout, type Member, setSuspended, withdraw } from "./accountApi";

type Props = {
  token: string;
  member: Member;
  onMember: (member: Member) => void;
  onLeave: () => void;
  /** 서버가 로그인이 끝났다고 답했을 때. 서버가 준 이유를 넘긴다 (세션 만료, ADR-0039). */
  onSignedOut: (reason: string) => void;
  onPolicy: () => void;
  onTerms: () => void;
  onLicenses: () => void;
};

export default function AccountHome({
  token,
  member,
  onMember,
  onLeave,
  onSignedOut,
  onPolicy,
  onTerms,
  onLicenses,
}: Props) {
  const [marketing, setMarketing] = useState(member.marketing_opt_in);
  const [notice, setNotice] = useState("");
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [busy, setBusy] = useState(false);

  async function run(work: () => Promise<void>) {
    setBusy(true);
    setNotice("");
    try {
      await work();
    } catch (error) {
      if (isSignedOut(error)) {
        onSignedOut(error instanceof Error ? error.message : "다시 로그인해 주세요.");
        return;
      }
      setNotice(error instanceof Error ? error.message : "요청에 실패했습니다.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main>
      <p className="where">웹</p>
      <h1>내 정보</h1>
      <p className="note">열람입니다. 비밀번호 칸은 없습니다.</p>
      <p className="fact">공급자 {member.provider}</p>
      <p className="fact">사용자 번호 {member.subject}</p>
      <p className="fact">이메일 {member.email ?? "없음"}</p>
      <p className="fact">만 14세 이상 확인 {member.age_affirmed_at}</p>
      {member.china_notice_at ? <p className="fact">중국 처리 고지 동의 {member.china_notice_at}</p> : null}
      <p className="fact">처리방침 버전 {member.policy_version}</p>
      <p className="fact">
        {member.terms_version
          ? `이용약관 버전 ${member.terms_version} · 동의 ${member.terms_agreed_at}`
          : "이용약관 동의 기록 없음 (약관이 생기기 전에 가입)"}
      </p>
      <p className="fact">가입 {member.created_at}</p>
      <label className="choice">
        <input type="checkbox" checked={marketing} onChange={(event) => setMarketing(event.target.checked)} />
        <span>이벤트·홍보 안내를 받겠습니다. 끄면 동의를 철회합니다.</span>
      </label>
      <div className="auth-actions">
        <button
          type="button"
          className="provider"
          disabled={busy}
          onClick={() =>
            run(async () => {
              onMember(await correctMarketing(token, marketing));
              setNotice("홍보 수신을 저장했습니다.");
            })
          }
        >
          홍보 수신 저장
        </button>
        <button
          type="button"
          className="provider"
          disabled={busy}
          onClick={() =>
            run(async () => {
              const next = !member.processing_suspended;
              onMember(await setSuspended(token, next));
              setNotice(next ? "처리를 정지했습니다." : "처리를 다시 시작했습니다.");
            })
          }
        >
          {member.processing_suspended ? "처리 재개" : "처리정지"}
        </button>
        <button
          type="button"
          className="provider"
          disabled={busy}
          onClick={() =>
            run(async () => {
              if (!confirmDelete) {
                setConfirmDelete(true);
                setNotice("탈퇴하면 계정 정보를 바로 지웁니다. 한 번 더 누르면 탈퇴합니다.");
                return;
              }
              await withdraw(token);
              onLeave();
            })
          }
        >
          탈퇴
        </button>
        <button
          type="button"
          className="provider"
          disabled={busy}
          onClick={() =>
            run(async () => {
              await logout(token);
              onLeave();
            })
          }
        >
          로그아웃
        </button>
      </div>
      <p className="note">
        처리정지는 이 계정의 정보를 알림에 쓰지 않게 합니다. 사람별 알림은 아직 없고, 그때 이 값을 따릅니다. 정지 중에도
        열람, 정정, 삭제, 재개는 됩니다.
      </p>
      <h2>내 수치</h2>
      <p className="note">
        저장한 것만 보입니다. 바꾸지 않은 수치는 기본값을 쓰고, 따로 저장하지 않습니다. 수치를 바꾸는 화면은 앱에
        있습니다.
      </p>
      {member.settings.length === 0 ? <p className="note">저장한 수치가 없습니다.</p> : null}
      {member.settings.map((setting) => (
        <section key={setting.scope}>
          <p className="fact">
            {setting.name} · 바꾼 시각 {setting.updated_at}
          </p>
          {setting.overrides.length === 0 ? <p className="note">바꾼 수치 없음</p> : null}
          {setting.overrides.map((item) => (
            <p key={item.key} className="fact">
              {item.name} {item.text}
            </p>
          ))}
          {setting.has_conditions ? (
            <p className="fact">
              알림 받을 조건{" "}
              {setting.alerts === null
                ? "모든 조건"
                : setting.alerts.length === 0
                  ? "없음"
                  : setting.alerts.map((alert) => alert.name).join(", ")}
            </p>
          ) : null}
        </section>
      ))}
      <h2>접속기록</h2>
      {member.access.length === 0 ? <p className="note">기록이 없습니다.</p> : null}
      {member.access.map((item) => (
        <p key={`${item.at}-${item.action}`} className="fact">
          {item.action} {item.at}
        </p>
      ))}
      {notice ? <p className="notice">{notice}</p> : null}
      <div className="links">
        <button type="button" className="text-link" onClick={onTerms}>
          이용약관
        </button>
        <button type="button" className="text-link" onClick={onPolicy}>
          개인정보 처리방침
        </button>
        <button type="button" className="text-link" onClick={onLicenses}>
          오픈소스 라이선스
        </button>
      </div>
    </main>
  );
}
