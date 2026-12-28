import 'dart:math' as math;

import 'package:flutter/widgets.dart';
import 'package:signal_app/ui/common/colors.dart';

/// 앱 아이콘의 그림 (docs/design/icon/signal-icon-android-foreground.svg): 가격 선이 기준선에 닿은 자리에 램프가 있다.
///
/// 좌표는 SVG와 같은 1024 기준이다. 네이티브 시작 화면과 같은 자리에 그려져야 하므로 숫자를 바꾸면
/// 안드로이드 `splash_mark.xml`과 iOS `LaunchImage`도 같이 바꾼다.
class MarkPainter extends CustomPainter {
  MarkPainter({required this.lamp}) : super(repaint: lamp);

  /// 램프 밝기. 0이면 꺼짐(네이티브 시작 화면과 같은 그림), 1이면 아이콘 그대로.
  final Animation<double> lamp;

  @override
  void paint(Canvas canvas, Size size) {
    final light = lamp.value;
    canvas.scale(size.width / 1024, size.height / 1024);
    canvas.translate(512, 512);
    canvas.scale(0.7);
    canvas.translate(-512, -512);

    final baseline = _stroke(markLineColor.withValues(alpha: 0.32), 22);
    for (var x = 150.0; x < 874; x += 56) {
      canvas.drawLine(Offset(x, 664), Offset(x + 2, 664), baseline);
    }
    canvas.drawPath(_pricePath(), _stroke(markLineColor, 58));
    canvas.drawLine(_touch, const Offset(864, 360), _stroke(markLineColor.withValues(alpha: 0.42), 58));

    if (light > 0) {
      final glow = Rect.fromCircle(center: _touch, radius: 210);
      canvas.drawCircle(
        _touch,
        210,
        Paint()
          ..shader = RadialGradient(
            colors: [
              markLampColor.withValues(alpha: 0.55 * light),
              markLampColor.withValues(alpha: 0),
            ],
          ).createShader(glow),
      );
    }
    canvas.drawCircle(_touch, 86, Paint()..color = Color.lerp(markLampOffColor, markLampColor, light)!);
    canvas.drawCircle(_touch, 86, _stroke(markInkColor, 18));
  }

  @override
  bool shouldRepaint(MarkPainter old) => old.lamp != lamp;
}

/// 불러오는 중 표시. 아이콘의 가격 선이 기준선까지 그려지기를 되풀이한다.
///
/// 램프 색을 쓰지 않는다. 호박색은 조건이 켜졌다는 뜻으로만 쓴다 (ui-concept.md 2번 원칙 1).
/// 기기에서 애니메이션을 껐으면 다 그려진 그림으로 멈춰 있다.
class MarkLoading extends StatefulWidget {
  const MarkLoading({super.key});

  @override
  State<MarkLoading> createState() => _MarkLoadingState();
}

class _MarkLoadingState extends State<MarkLoading> with SingleTickerProviderStateMixin {
  late final _turn = AnimationController(vsync: this, duration: const Duration(milliseconds: 1400));

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (MediaQuery.disableAnimationsOf(context)) {
      _turn
        ..stop()
        ..value = 0.7;
    } else if (!_turn.isAnimating) {
      _turn.repeat();
    }
  }

  @override
  void dispose() {
    _turn.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Semantics(
    label: '불러오는 중',
    child: CustomPaint(size: const Size(64, 48), painter: _LoadingPainter(_turn)),
  );
}

class _LoadingPainter extends CustomPainter {
  _LoadingPainter(this.turn) : super(repaint: turn);

  final Animation<double> turn;

  @override
  void paint(Canvas canvas, Size size) {
    final t = turn.value;
    // 0~0.6 선을 그리고, 0.6~0.8 머물고, 0.8~1 옅어진다.
    final drawn = Curves.easeInOut.transform((t / 0.6).clamp(0, 1));
    final fade = 1 - ((t - 0.8) / 0.2).clamp(0.0, 1.0);

    // 아이콘에서 그림이 있는 칸(가로 120~904, 세로 290~764)만 잘라 맞춘다.
    final scale = math.min(size.width / 784, size.height / 474);
    canvas.scale(scale);
    canvas.translate(-120, -290);

    final baseline = _stroke(lineColor, 26);
    for (var x = 150.0; x < 874; x += 56) {
      canvas.drawLine(Offset(x, 664), Offset(x + 2, 664), baseline);
    }
    // 선과 점을 한 장으로 그린 뒤 옅게 한다. 따로 옅게 하면 겹친 자리가 비친다.
    canvas.saveLayer(null, Paint()..color = inkColor.withValues(alpha: fade));
    final line = _pricePath().computeMetrics().first;
    canvas.drawPath(line.extractPath(0, line.length * drawn), _stroke(inkColor, 58));
    if (drawn == 1) canvas.drawCircle(_touch, 72, Paint()..color = mutedColor);
    canvas.restore();
  }

  @override
  bool shouldRepaint(_LoadingPainter old) => old.turn != turn;
}

/// 가격 선이 기준선에 닿는 자리.
const _touch = Offset(620, 664);

Path _pricePath() => Path()
  ..moveTo(160, 330)
  ..lineTo(330, 478)
  ..lineTo(450, 402)
  ..lineTo(620, 664);

Paint _stroke(Color color, double width) => Paint()
  ..color = color
  ..style = PaintingStyle.stroke
  ..strokeWidth = width
  ..strokeCap = StrokeCap.round
  ..strokeJoin = StrokeJoin.round;
