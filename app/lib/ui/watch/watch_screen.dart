import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:signal_app/services/session.dart';
import 'package:signal_app/ui/common/colors.dart';

/// 관심 탭: 담은 종목과 오늘 켜진 조건 (docs/screens/home.md 4-2~4-4, ADR-0031).
///
/// 종목 담기는 5단계에서 붙인다. 그 전에는 무엇을 할 곳인지와 지금 할 수 있는 일 하나만 보여 준다.
class WatchScreen extends StatelessWidget {
  const WatchScreen({super.key, required this.session});

  final SessionStore session;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Scaffold(
      appBar: AppBar(title: const Text('관심')),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(20, 56, 20, 24),
        children: [
          const Center(
            child: ExcludeSemantics(
              child: CustomPaint(size: Size(132, 88), painter: _TouchPainter()),
            ),
          ),
          const SizedBox(height: 28),
          Text('종목을 담아 두면\n조건이 켜진 날 알려 드려요', style: text.titleLarge, textAlign: TextAlign.center),
          const SizedBox(height: 10),
          Text(
            '종목 담기와 알림은 준비하고 있습니다.\n내 수치는 지금 정해 둘 수 있습니다.',
            style: text.bodyMedium?.copyWith(color: ink2Color),
            textAlign: TextAlign.center,
          ),
          const SizedBox(height: 32),
          if (session.signedIn)
            FilledButton(onPressed: () => context.go('/methods'), child: const Text('매매법 고르기'))
          else
            FilledButton(onPressed: () => context.go('/login?from=/methods'), child: const Text('로그인')),
        ],
      ),
    );
  }
}

/// 앱 아이콘과 같은 그림: 가격 선이 기준선에 닿는 자리에 램프가 켜진다 (ui-concept.md 6번).
class _TouchPainter extends CustomPainter {
  const _TouchPainter();

  @override
  void paint(Canvas canvas, Size size) {
    final unit = size.width / 132;
    Offset at(double x, double y) => Offset(x * unit, y * unit);
    final line = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 7 * unit
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;

    for (var x = 6.0; x < 128; x += 10) {
      canvas.drawCircle(at(x, 68), 1.6 * unit, Paint()..color = mutedColor);
    }
    canvas.drawLine(at(80, 68), at(118, 22), line..color = lineColor);
    final price = Path()..moveTo(at(10, 26).dx, at(10, 26).dy);
    for (final p in [at(34, 48), at(54, 34), at(78, 68)]) {
      price.lineTo(p.dx, p.dy);
    }
    canvas.drawPath(price, line..color = inkColor);
    canvas.drawCircle(at(78, 68), 11 * unit, Paint()..color = lampColor);
  }

  @override
  bool shouldRepaint(_TouchPainter old) => false;
}
