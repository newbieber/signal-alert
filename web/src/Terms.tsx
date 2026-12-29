import { useEffect, useState } from "react";
import { fetchTerms, type TermsDocument } from "./accountApi";

type Props = {
  onBack: () => void;
};

/** 이용약관 (ADR-0041). 본문은 서버가 준다. 가입 전에 읽으므로 로그인 없이 보인다. */
export default function Terms({ onBack }: Props) {
  const [terms, setTerms] = useState<TermsDocument | null>(null);
  const [notice, setNotice] = useState("");
  const [attempt, setAttempt] = useState(0);

  // attempt가 바뀌면 다시 불러온다 ("다시 시도").
  // biome-ignore lint/correctness/useExhaustiveDependencies: attempt는 다시 부르라는 신호로만 쓴다
  useEffect(() => {
    let gone = false;
    setNotice("");
    fetchTerms()
      .then((next) => {
        if (!gone) {
          setTerms(next);
        }
      })
      .catch((error) => {
        if (!gone) {
          setNotice(error instanceof Error ? error.message : "이용약관을 불러오지 못했습니다.");
        }
      });
    return () => {
      gone = true;
    };
  }, [attempt]);

  return (
    <main>
      <p className="where">웹</p>
      <h1>이용약관</h1>
      {terms ? <p className="note">가입할 때 동의하는 약관입니다. 버전 {terms.version}.</p> : null}
      {terms?.articles.map((article) => (
        <section key={article.title}>
          <h2>{article.title}</h2>
          {article.paragraphs.map((paragraph) => (
            <p key={paragraph}>{paragraph}</p>
          ))}
        </section>
      ))}
      {!terms && !notice ? <p className="note">불러오는 중입니다.</p> : null}
      {notice ? (
        <>
          <p className="notice">{notice}</p>
          <div className="links">
            <button type="button" className="text-link" onClick={() => setAttempt((count) => count + 1)}>
              다시 시도
            </button>
          </div>
        </>
      ) : null}
      <div className="links">
        <button type="button" className="text-link" onClick={onBack}>
          돌아가기
        </button>
      </div>
    </main>
  );
}
