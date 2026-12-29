/// signal 서버 주소. 환경마다 달라서 빌드할 때 `--dart-define=SIGNAL_SERVER_URL=https://...`로 넣는다.
///
/// 넣지 않으면 로컬 서버다. 안드로이드 에뮬레이터에서 내 컴퓨터의 서버를 부를 때는 `http://10.0.2.2:8010`을 넣는다.
const serverBase = String.fromEnvironment('SIGNAL_SERVER_URL', defaultValue: 'http://127.0.0.1:8010');
