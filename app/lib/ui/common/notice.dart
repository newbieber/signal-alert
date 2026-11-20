import 'package:flutter/material.dart';

/// 차트와 알림이 있는 화면에 늘 붙이는 고지 (plan.md 10번).
const disclaimer = '지표와 알림은 과거·현재의 값이며 앞날을 보장하지 않습니다.';

class Disclaimer extends StatelessWidget {
  const Disclaimer({super.key});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 16),
      child: Text(disclaimer, style: Theme.of(context).textTheme.bodySmall),
    );
  }
}

/// 아직 만들지 않은 칸에 넣어, 어느 단계에서 채우는지 보여 준다.
class NotYet extends StatelessWidget {
  const NotYet(this.message, {super.key});

  final String message;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.all(24),
      child: Text(message, style: Theme.of(context).textTheme.bodyMedium),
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
