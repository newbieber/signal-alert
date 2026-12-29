type Props = {
  onHome: () => void;
};

export default function NotFound({ onHome }: Props) {
  return (
    <main>
      <p className="where">웹</p>
      <h1>찾을 수 없는 주소</h1>
      <p className="note">주소가 바뀌었거나 잘못 적혔습니다. 첫 화면에서 다시 찾아 주세요.</p>
      <div className="links">
        <button type="button" className="text-link" onClick={onHome}>
          첫 화면으로
        </button>
      </div>
    </main>
  );
}
