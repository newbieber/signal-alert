import 'package:flutter/material.dart';

/// 첫 실행 안내 (docs/screens/home.md 5번). 가입 뒤 한 번만 보여 주며, 동의를 받는 화면이 아니라 알리기만 한다.
/// 마지막 장의 휴대폰 알림 권한 요청은 푸시를 붙이는 단계에서 넣는다.
const introPages = [
  ('signal은 알려 주기만 합니다.', '내가 고른 매매법 조건에 내 종목이 닿으면 알립니다. 주문을 내지 않고, 종목을 추천하지 않습니다.'),
  ('조건과 수치는 내가 정합니다.', '알려진 트레이더의 매매법을 고르고, 원하는 수치만 바꿉니다.'),
  ('앞날을 보장하지 않습니다.', '지표와 알림은 과거와 현재의 값입니다. 사고팔지는 내가 정합니다.'),
];

class IntroScreen extends StatefulWidget {
  const IntroScreen({super.key, required this.onDone});

  final VoidCallback onDone;

  @override
  State<IntroScreen> createState() => _IntroScreenState();
}

class _IntroScreenState extends State<IntroScreen> {
  final pages = PageController();
  int index = 0;

  @override
  void dispose() {
    pages.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final last = index == introPages.length - 1;
    return Scaffold(
      body: SafeArea(
        child: Column(
          children: [
            Expanded(
              child: PageView(
                controller: pages,
                onPageChanged: (next) => setState(() => index = next),
                children: [
                  for (final (title, body) in introPages)
                    Padding(
                      padding: const EdgeInsets.all(24),
                      child: Column(
                        mainAxisAlignment: MainAxisAlignment.center,
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(title, style: Theme.of(context).textTheme.headlineMedium),
                          const SizedBox(height: 12),
                          Text(body),
                        ],
                      ),
                    ),
                ],
              ),
            ),
            Padding(
              padding: const EdgeInsets.all(24),
              child: Row(
                children: [
                  Text('${index + 1} / ${introPages.length}'),
                  const Spacer(),
                  FilledButton(
                    onPressed: last
                        ? widget.onDone
                        : () => pages.nextPage(duration: const Duration(milliseconds: 250), curve: Curves.easeOut),
                    child: Text(last ? '시작하기' : '다음'),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
