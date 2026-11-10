import 'package:flutter/material.dart';
import 'package:signal_app/notice.dart';

/// 매매법 탭의 첫 화면 자리 (plan.md 5번). 매매법 목록은 서버(`GET /v1/methods`)에서 받는다.
/// 앱에 이름을 따로 적어 두지 않는다. 4단계에서 채운다.
class MethodsScreen extends StatelessWidget {
  const MethodsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('매매법')),
      body: const NotYet('매매법 목록과 내 수치는 4단계에서 붙입니다.'),
    );
  }
}
