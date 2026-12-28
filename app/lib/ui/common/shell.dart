import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:signal_app/ui/common/colors.dart';

/// 하단 탭 네 개 (ADR-0031). StatefulShellRoute로 탭마다 화면 스택을 따로 유지하므로
/// 종목 상세로 들어가도 탭이 남고, 다른 탭에 다녀와도 쌓인 화면이 그대로 있다.
class AppShell extends StatelessWidget {
  const AppShell({super.key, required this.shell});

  final StatefulNavigationShell shell;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: shell,
      bottomNavigationBar: DecoratedBox(
        position: DecorationPosition.foreground,
        decoration: const BoxDecoration(
          border: Border(top: BorderSide(color: lineColor)),
        ),
        child: NavigationBar(
          selectedIndex: shell.currentIndex,
          // 지금 탭을 한 번 더 누르면 그 탭의 첫 화면으로 돌아간다.
          onDestinationSelected: (index) => shell.goBranch(index, initialLocation: index == shell.currentIndex),
          destinations: const [
            NavigationDestination(icon: Icon(Icons.home_outlined), selectedIcon: Icon(Icons.home_rounded), label: '홈'),
            NavigationDestination(
              icon: Icon(Icons.star_outline_rounded),
              selectedIcon: Icon(Icons.star_rounded),
              label: '관심',
            ),
            NavigationDestination(icon: Icon(Icons.tune_rounded), label: '매매법'),
            NavigationDestination(
              icon: Icon(Icons.person_outline_rounded),
              selectedIcon: Icon(Icons.person_rounded),
              label: '내 정보',
            ),
          ],
        ),
      ),
    );
  }
}
