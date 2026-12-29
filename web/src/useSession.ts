import { useCallback, useEffect, useState } from "react";
import { clearToken, type Member, savedToken, saveToken, viewMember } from "./accountApi";

export type Session = {
  /** 저장해 둔 토큰을 서버에 확인하는 동안은 false다. 그동안은 로그인 여부를 모른다. */
  ready: boolean;
  token: string;
  member: Member | null;
  enter: (token: string, member: Member) => void;
  setMember: (member: Member) => void;
  leave: () => void;
};

/** 로그인 상태. 탭에 저장해 둔 토큰이 있으면 서버에 확인하고, 거절되면 지운다. */
export function useSession(): Session {
  const [token, setToken] = useState("");
  const [member, setMember] = useState<Member | null>(null);
  const [ready, setReady] = useState(savedToken() === "");

  useEffect(() => {
    const stored = savedToken();
    if (!stored) {
      return;
    }
    let gone = false;
    viewMember(stored)
      .then((next) => {
        if (gone) {
          return;
        }
        setToken(stored);
        setMember(next);
      })
      .catch(() => {
        clearToken();
      })
      .finally(() => {
        if (!gone) {
          setReady(true);
        }
      });
    return () => {
      gone = true;
    };
  }, []);

  const enter = useCallback((nextToken: string, nextMember: Member) => {
    saveToken(nextToken);
    setToken(nextToken);
    setMember(nextMember);
  }, []);

  const leave = useCallback(() => {
    clearToken();
    setToken("");
    setMember(null);
  }, []);

  return { ready, token, member, enter, setMember, leave };
}
