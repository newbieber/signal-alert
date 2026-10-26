import 'package:flutter/material.dart';

const _sections = <(String, List<String>)>[
  (
    '수집 항목과 목적',
    [
      '로그인 식별을 위해 공급자 이름 구글, 구글이 준 사용자 번호, 구글이 확인한 이메일을 받습니다. 이메일이 없거나 확인되지 않으면 이메일은 저장하지 않습니다.',
      '이 항목은 서비스를 쓰려면 필요합니다. 계약 이행이 근거이고, 동의 칸을 두지 않습니다.',
      '이벤트·홍보 안내는 선택입니다. 동의할 때만 받습니다. 거절해도 가입할 수 있습니다.',
      '만 14세 이상인지 확인한 시각을 남깁니다. 생년월일은 받지 않습니다.',
      '중국 지역에서 가입하면, 처리 고지에 동의한 시각을 남깁니다.',
      '비밀번호, 사람 이름, 성별, 생년월일, 전화번호, 증권 계좌번호, 주문 내역은 받지 않습니다.',
      '애플, 카카오, 네이버, 라인, 야후재팬, 위챗은 버튼만 있고 아직 연결하지 않습니다. 그 공급자의 정보는 받지 않습니다.',
      '매매 조건은 알림을 사람마다 저장하기 시작할 때, 조건이 맞았는지 알리려고 받습니다. 가입 화면에서는 받지 않습니다.',
    ],
  ),
  (
    '보유와 파기',
    [
      '결제가 없습니다. 다른 법령이 회원 정보 보관을 명하지 않으므로, 탈퇴하면 계정 행을 바로 지웁니다.',
      '지우기 전에 사용자 번호와 이메일을 빈 값으로 덮습니다. 지운 계정으로는 다시 로그인할 수 없습니다.',
      '접속기록은 계정과 다른 테이블에 둡니다. 기록에는 한 일과 시각만 있고, 이메일과 사용자 번호는 적지 않습니다. 탈퇴하면 그 기록의 회원 번호를 지워 누구의 기록인지 알 수 없게 합니다.',
    ],
  ),
  (
    '다른 회사에 맡기는 일',
    [
      '회원 정보는 이 서버의 데이터베이스 파일에 둡니다. 보관 자체를 다른 회사에 맡기지 않습니다.',
      '로그인 확인을 위해 인증 코드를 구글에 보내고, 구글이 사용자 번호와 이메일을 이 서버로 돌려줍니다. 구글이 돌려준 접속 토큰은 저장하지 않습니다.',
      '서버 파일이 한국 밖에 있으면 그 나라로의 국외 이전입니다. 기본 저장 위치는 서버를 실행하는 컴퓨터입니다.',
    ],
  ),
  (
    '회원의 권리',
    [
      '로그인한 화면에서 열람, 홍보 수신 정정, 처리정지, 처리 재개, 탈퇴를 할 수 있습니다. 가입과 같이 화면의 버튼으로 신청합니다.',
      '처리 결과는 신청 즉시 반영합니다.',
      '이메일은 구글이 확인한 값만 바뀝니다. 화면에서 다른 이메일을 적게 하지 않습니다.',
      '개인정보 보호책임자는 서비스 대표가 겸합니다. 연락 주소는 서버 환경 변수 SIGNAL_PRIVACY_CONTACT에 적습니다.',
    ],
  ),
  (
    '만 14세 미만',
    ['만 14세 미만은 가입할 수 없습니다. 법정대리인 동의 절차를 두지 않고, 가입 자체를 받지 않습니다.'],
  ),
  (
    '자동으로 보는 것',
    [
      '로그인 버튼 순서는 기기 언어의 지역 코드로 정합니다. 위치 권한은 쓰지 않습니다.',
      '광고 쿠키는 쓰지 않습니다. 웹은 로그인 토큰을 이 탭의 저장소에 둡니다. 탭을 닫으면 브라우저에서는 지워집니다. 서버에는 토큰의 해시만 저장합니다.',
    ],
  ),
];

class PrivacyPolicy extends StatelessWidget {
  const PrivacyPolicy({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(24),
          children: [
            const Text('앱'),
            const SizedBox(height: 8),
            Text('개인정보 처리방침', style: Theme.of(context).textTheme.headlineMedium),
            const SizedBox(height: 12),
            const Text('가입 전에 읽는 방침입니다. 버전 2026-10-22.'),
            for (final section in _sections) ...[
              const SizedBox(height: 20),
              Text(section.$1, style: Theme.of(context).textTheme.titleMedium),
              const SizedBox(height: 8),
              for (final paragraph in section.$2) ...[Text(paragraph), const SizedBox(height: 8)],
            ],
            Align(
              alignment: Alignment.centerLeft,
              child: TextButton(onPressed: () => Navigator.of(context).pop(), child: const Text('돌아가기')),
            ),
          ],
        ),
      ),
    );
  }
}
