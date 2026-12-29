# signal 작업 안내

이 파일은 문서의 위치와 읽는 순서만 적는다. 규칙의 원본은 각 문서다.

## 먼저 읽을 것

| 문서 | 언제 |
| --- | --- |
| [plan.md](plan.md) | 무엇을 만들고 무엇을 만들지 않는지, 지금 몇 단계인지 확인할 때 |
| [docs/adr/](docs/adr/) | 이미 정한 것과 그 이유를 확인할 때 |
| [docs/conventions.md](docs/conventions.md) | 코드, 이름, API, 커밋, 문서를 쓸 때 |
| [docs/design/ui-concept.md](docs/design/ui-concept.md) | 화면을 만들거나 고칠 때 |
| [docs/release-checklist.md](docs/release-checklist.md) | 내보내기 전에 사람이 확인할 때 |
| [docs/runbook.md](docs/runbook.md) | 무언가 안 돌 때 |
| [docs/dev-checklist/](docs/dev-checklist/README.md) | 아래 "개발 점검 목록" |

## 개발하면서 설계 문서를 같이 고친다

코드를 바꾸면 그 코드를 설명하는 설계 문서를 **같은 작업 안에서, 요청받지 않아도** 고친다. 코드만 바뀌고 문서가 옛 모습으로 남으면, 다음에 읽는 사람이 문서를 믿고 틀린 판단을 한다. 규칙의 원본은 [docs/conventions.md 4-1번](docs/conventions.md#4-1-코드를-바꾸면-설계-문서를-같이-고친다)이다.

- **작업을 시작할 때**: 바꾸려는 곳을 설명하는 문서가 무엇인지 아래 표에서 찾아 먼저 읽는다.
- **코드를 바꾼 뒤, 끝냈다고 말하기 전에**: 표의 문서를 고친다. 고칠 것이 없으면 없다고 확인한 것이다.
- **결정이 새로 생겼으면** ADR을 쓴다. 이미 있는 결정을 바꾸는 것이면 옛 ADR을 고치지 않고 새 ADR을 써서 서로 링크한다.
- **같은 커밋 묶음에 넣는다.** 코드와 그 문서를 따로 올리지 않는다.
- **같은 내용을 두 곳에 쓰지 않는다.** 원본을 한 곳에 두고 나머지는 링크한다.
- **구조 그림은 작게 나눈다** ([conventions 4-2번](docs/conventions.md#4-2-그림은-작게-나눈다)). 전체 그림은 계층끼리의 방향만, 자세한 것은 기능 묶음별 그림에. 그림 하나에 노드 15개까지. 기능을 더하면 전체 그림이 아니라 그 묶음의 그림에 더하고, 맞는 묶음이 없으면 새로 만든다.
- **마친 뒤 보고할 때** 어떤 설계 문서를 고쳤는지, 고치지 못하고 남긴 것이 있는지 말한다.

| 바꾼 것 | 같이 고칠 문서 |
| --- | --- |
| 서버의 계층, 포트·어댑터, 요청이 지나는 길, 주요 흐름 | [server/docs/architecture.md](server/docs/architecture.md). 1번의 해당 묶음 그림과 2번의 포트 표를 같이 고친다 |
| 서버의 패키지나 폴더 | [server/docs/project.md](server/docs/project.md), 그 패키지의 `__init__.py` 독스트링 |
| 서버의 엔드포인트, 명령, 환경 변수 | [server/README.md](server/README.md), `server/.env.example` |
| DB의 테이블이나 열 | `tables.py`의 독스트링, 마이그레이션. 개인정보면 처리방침과 [accounts-privacy.md](accounts-privacy.md) |
| 앱의 계층, 화면 경로, 빌드 설정 | [app/README.md](app/README.md), `router.dart`의 경로 주석 |
| 웹의 주소, 구조, 빌드 설정 | [web/README.md](web/README.md) |
| 화면에 보이는 것, 상태, 문구 | [docs/screens/](docs/screens/), [docs/design/ui-concept.md](docs/design/ui-concept.md) |
| 이름, API 계약, 용어, 커밋 전 확인 명령 | [docs/conventions.md](docs/conventions.md) |
| 기능의 범위, 단계, 되는 것과 아직인 것 | [plan.md](plan.md), [README.md](README.md)의 "지금 어디까지 됐나" 표 |
| 운영 절차, 장애 때의 조치 | [docs/runbook.md](docs/runbook.md), [docs/release-checklist.md](docs/release-checklist.md) |
| 테스트 수, ADR 수 | [README.md](README.md), [docs/dev-checklist/progress.md](docs/dev-checklist/progress.md) |

지금 어긋나 있는 곳: 없음 (2026-12-29 확인). 어긋난 곳을 발견했는데 그 자리에서 고치지 못하면 여기에 적는다.

## 개발 점검 목록

[docs/dev-checklist/README.md](docs/dev-checklist/README.md)는 앱·웹 개발에서 빠뜨리기 쉬운 것을 모은 보편적인 목록이고, [items/](docs/dev-checklist/items/)에 묶음별 상세 문서가 있다. 개발 방향을 정할 때 이 목록을 참조한다.

- **기능이나 화면을 새로 시작할 때**: 전체 목록을 훑고, 해당하는 묶음의 상세 문서를 읽은 뒤 계획을 세운다.
- **설계나 구현 방법을 고를 때**: 상세 문서의 "어떻게"와 "흔한 실수"를 먼저 본다.
- **끝냈다고 말하기 전에**: 상세 문서 맨 아래 점검표에서 해당하는 줄을 확인하고, 채우지 못한 줄은 미뤘다고 알린다.
- **상태 표시**: 전체 목록의 줄 앞 표시(완료·부족·미완·해당 없음)와 각 상세 문서 맨 아래 "signal 현황"이 signal의 현재 상태다. 무엇이 빠졌는지는 여기서 먼저 확인한다. **작업을 마칠 때마다, 요청받지 않아도** 그 작업으로 채워진 항목의 상태를 고친다. 끝난 기준을 채웠고 실제로 확인했으면 완료, 일부만 됐거나 돌려 보지 못했으면 부족으로 두고 남은 것을 적는다. 집계와 추이, 테스트 수, CI 실행, 성능 측정값은 [progress.md](docs/dev-checklist/progress.md)에 숫자로 모아 두고 같이 갱신한다. 고치는 곳과 기록하는 법은 [전체 목록의 "상태를 바꾸는 규칙"](docs/dev-checklist/README.md#상태를-바꾸는-규칙)에 있다.
- **충돌할 때**: 점검 목록은 보편적인 기준이다. plan.md, ADR, conventions.md에서 이미 정한 것과 다르면 프로젝트의 결정을 따른다.
- **프로젝트에 결정이 없는 항목**: 임의로 정하지 않고 정해야 할 일로 꺼낸다. 정하면 ADR로 남긴다.

| 하는 일 | 볼 묶음 |
| --- | --- |
| 기획, 범위, 순서 | [01-planning](docs/dev-checklist/items/01-planning.md) |
| 화면, 시안, 문구 | [02-design](docs/dev-checklist/items/02-design.md) |
| 구조, DB, API, 외부 연동 | [03-architecture](docs/dev-checklist/items/03-architecture.md) |
| 계정, 권한, 입력, 알림, 검색 | [04-common-features](docs/dev-checklist/items/04-common-features.md) |
| 인증, 키, 공격 대응 | [05-security](docs/dev-checklist/items/05-security.md) |
| 테스트, 성능, 지원 범위 | [06-quality](docs/dev-checklist/items/06-quality.md) |
| 배포, 감시, 백업 | [07-deploy-operations](docs/dev-checklist/items/07-deploy-operations.md) |
| 처리방침, 약관, 동의, 규제 | [08-legal-policy](docs/dev-checklist/items/08-legal-policy.md) |
| 앱 (`app/`) | [09-app-only](docs/dev-checklist/items/09-app-only.md) |
| 웹 (`web/`) | [10-web-only](docs/dev-checklist/items/10-web-only.md) |
| 문서 | [11-documentation](docs/dev-checklist/items/11-documentation.md) |
