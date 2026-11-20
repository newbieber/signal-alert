import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:signal_app/ui/common/notice.dart';
import 'package:signal_app/services/session.dart';

/// 내 종목 탭의 첫 화면 (docs/screens/home.md 4번).
///
/// 위에서부터 검색창, 내 종목, 시장 순위, 고지 순서로 놓는다. 아직 즐겨찾기(5단계)가 없어서
/// 로그인했으면 내 종목은 늘 4-4번 ② 빈 화면(매매법 설정 없음, 종목 없음)을, 로그인하지 않았으면 ⓪ 로그인 안내를 보여 준다.
/// 시장 순위는 4-5번 "불러오지 못했습니다". 로그인하지 않아도 들어오는 둘러보기 화면이다 (ADR-0026).
class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key, required this.session});

  final SessionStore session;

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  String market = 'KR';

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Scaffold(
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            OutlinedButton.icon(
              onPressed: () => context.go('/home/search'),
              icon: const Icon(Icons.search),
              label: const Align(alignment: Alignment.centerLeft, child: Text('종목 이름이나 코드 검색')),
            ),
            const SizedBox(height: 24),
            Text('내 종목', style: text.titleLarge),
            const SizedBox(height: 8),
            if (widget.session.signedIn) ...[
              const Text('먼저 매매법을 고르고 내 수치를 정하세요'),
              const SizedBox(height: 8),
              Align(
                alignment: Alignment.centerLeft,
                child: FilledButton(onPressed: () => context.go('/methods'), child: const Text('매매법 고르기')),
              ),
            ] else ...[
              const Text('로그인하면 담은 종목과 오늘 상태가 보입니다'),
              const SizedBox(height: 8),
              Align(
                alignment: Alignment.centerLeft,
                child: FilledButton(onPressed: () => context.go('/login?from=/home'), child: const Text('로그인')),
              ),
            ],
            const SizedBox(height: 32),
            Row(
              children: [
                Expanded(child: Text('거래량 많은 종목', style: text.titleLarge)),
                SegmentedButton<String>(
                  showSelectedIcon: false,
                  segments: const [
                    ButtonSegment(value: 'KR', label: Text('한국')),
                    ButtonSegment(value: 'US', label: Text('미국')),
                  ],
                  selected: {market},
                  onSelectionChanged: (picked) => setState(() => market = picked.first),
                ),
              ],
            ),
            const SizedBox(height: 8),
            // 시장 순위는 KIS로 바꿀 때 붙인다. 조건 켜짐 표시(●)는 이 칸에 넣지 않는다 (home.md 6-1).
            const Text('시장 순위를 불러오지 못했습니다'),
            const Disclaimer(),
          ],
        ),
      ),
    );
  }
}
