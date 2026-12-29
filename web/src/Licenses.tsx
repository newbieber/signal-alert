import licenses from "virtual:oss-licenses";

type Props = {
  onBack: () => void;
};

/** 오픈소스 라이선스 (ADR-0043). 목록은 빌드할 때 `node_modules`에서 만든다. 로그인 없이 보인다. */
export default function Licenses({ onBack }: Props) {
  return (
    <main>
      <p className="where">웹</p>
      <h1>오픈소스 라이선스</h1>
      <p className="note">
        이 웹은 아래 오픈소스 {licenses.length}개를 씁니다. 이름을 누르면 라이선스 전문이 보입니다.
      </p>
      {licenses.map((item) => (
        <details key={`${item.name}@${item.version}`} className="license">
          <summary>
            {item.name} {item.version} <span className="license-id">{item.license}</span>
          </summary>
          <pre>{item.text}</pre>
        </details>
      ))}
      <div className="links">
        <button type="button" className="text-link" onClick={onBack}>
          돌아가기
        </button>
      </div>
    </main>
  );
}
