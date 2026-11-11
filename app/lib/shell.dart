import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

/// 하단 탭 세 개. StatefulShellRoute로 탭마다 화면 스택을 따로 유지하므로
/// 종목 상세로 들어가도 탭이 남고, 다른 탭에 다녀와도 쌓인 화면이 그대로 있다.
class AppShell extends StatelessWidget {
  const AppShell({super.key, required this.shell});

  final StatefulNavigationShell shell;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: shell,
      bottomNavigationBar: NavigationBar(
        selectedIndex: shell.currentIndex,
        // 지금 탭을 한 번 더 누르면 그 탭의 첫 화면으로 돌아간다.
        onDestinationSelected: (index) => shell.goBranch(index, initialLocation: index == shell.currentIndex),
        destinations: const [
          NavigationDestination(icon: Icon(Icons.format_list_bulleted), label: '내 종목'),
          NavigationDestination(icon: Icon(Icons.tune), label: '매매법'),
          NavigationDestination(icon: Icon(Icons.settings_outlined), label: '설정'),
        ],
      ),
    );
  }
}
