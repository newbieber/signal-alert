import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:signal_app/session.dart';

/// 설정 탭 (docs/screens/home.md 3번). 알림, 내 정보(열람·정정·처리정지·탈퇴), 처리방침, 오픈소스 라이선스(ADR-0024).
class SettingsScreen extends StatelessWidget {
  const SettingsScreen({super.key, required this.session});

  final SessionStore session;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('설정')),
      body: ListView(
        children: [
          if (!session.signedIn)
            ListTile(
              title: const Text('로그인'),
              subtitle: const Text('담기, 매매법 적용, 내 수치, 알림은 로그인한 뒤에 쓸 수 있습니다.'),
              trailing: const Icon(Icons.chevron_right),
              onTap: () => context.go('/login?from=/settings'),
            ),
          const ListTile(enabled: false, title: Text('알림'), subtitle: Text('푸시 알림을 붙일 때 켜고 끌 수 있습니다.')),
          ListTile(
            title: const Text('내 정보'),
            subtitle: const Text('열람, 정정, 처리정지, 탈퇴'),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => context.go('/settings/privacy'),
          ),
          ListTile(
            title: const Text('개인정보 처리방침'),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => context.go('/settings/policy'),
          ),
          ListTile(
            title: const Text('오픈소스 라이선스'),
            subtitle: const Text('차트: TradingView Lightweight Charts'),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => showLicensePage(context: context, applicationName: 'signal'),
          ),
          if (session.preview)
            ListTile(title: const Text('미리보기 나가기'), subtitle: const Text('개발용 입구로 들어온 상태입니다.'), onTap: session.signOut),
        ],
      ),
    );
  }
}

/// 미리보기처럼 토큰이 없을 때 서버를 호출하는 화면 대신 보여 준다.
class NeedsLogin extends StatelessWidget {
  const NeedsLogin({super.key, required this.title});

  final String title;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(title)),
      body: const Padding(padding: EdgeInsets.all(24), child: Text('로그인이 필요합니다.')),
    );
  }
}
