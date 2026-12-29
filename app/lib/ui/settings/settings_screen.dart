import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:signal_app/services/session.dart';
import 'package:signal_app/ui/common/parts.dart';

/// 내 정보 탭 (docs/screens/home.md 3번). 로그인, 계정 관리(열람·정정·처리정지·탈퇴), 공지와 도움말(ADR-0038), 처리방침,
/// 오픈소스 라이선스(ADR-0024).
/// 알림을 켜고 끄는 줄은 푸시를 붙일 때 넣는다.
class SettingsScreen extends StatelessWidget {
  const SettingsScreen({super.key, required this.session});

  final SessionStore session;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Scaffold(
      appBar: AppBar(title: const Text('내 정보')),
      body: ListView(
        padding: const EdgeInsets.only(top: 8, bottom: 16),
        children: [
          if (!session.signedIn)
            Padding(
              padding: const EdgeInsets.fromLTRB(20, 0, 20, 16),
              child: FillCard(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Text('로그인하면 내 수치를 저장할 수 있습니다', style: text.titleSmall),
                    const SizedBox(height: 2),
                    Text('종목과 차트는 로그인하지 않아도 볼 수 있습니다', style: text.bodySmall),
                    const SizedBox(height: 16),
                    FilledButton(onPressed: () => context.go('/login?from=/settings'), child: const Text('로그인')),
                  ],
                ),
              ),
            ),
          _row(
            Icons.manage_accounts_outlined,
            '계정 관리',
            '저장한 정보 보기, 처리정지, 로그아웃, 탈퇴',
            () => context.go('/settings/privacy'),
          ),
          _row(Icons.help_outline_rounded, '공지와 도움말', '공지, 자주 묻는 질문, 문의', () => context.go('/settings/support')),
          _row(Icons.article_outlined, '이용약관', null, () => context.go('/settings/terms')),
          _row(Icons.shield_outlined, '개인정보 처리방침', null, () => context.go('/settings/policy')),
          _row(
            Icons.description_outlined,
            '오픈소스 라이선스',
            '차트: TradingView Lightweight Charts',
            () => showLicensePage(context: context, applicationName: 'signal'),
          ),
          if (session.preview) _row(Icons.logout_rounded, '미리보기 나가기', '개발용 입구로 들어온 상태입니다.', session.signOut),
        ],
      ),
    );
  }

  Widget _row(IconData icon, String title, String? note, VoidCallback onTap) => ListTile(
    leading: Icon(icon),
    title: Text(title),
    subtitle: note == null ? null : Text(note),
    trailing: const Icon(Icons.chevron_right_rounded),
    onTap: onTap,
  );
}
