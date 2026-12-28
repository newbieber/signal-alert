import 'package:flutter/services.dart';
import 'package:flutter/widgets.dart';
import 'package:signal_app/ui/common/colors.dart';
import 'package:signal_app/ui/common/mark.dart';

/// 앱을 켤 때 한 번 덮는 스플래시. 네이티브 시작 화면(램프가 꺼진 그림)에서 이어받아 램프를 켜고 걷힌다.
///
/// [child]는 처음부터 뒤에서 만들어져 홈이 그동안 불러오기를 시작한다. 덮는 동안에는 누를 수 없고 읽어 주지 않는다.
/// 기기에서 애니메이션을 껐으면 덮지 않는다.
class SplashGate extends StatefulWidget {
  const SplashGate({super.key, required this.child, this.ready});

  final Widget child;

  /// 램프를 켜기 시작할 때. 비우면 첫 프레임이 화면에 나온 뒤다. 그 전에 시작하면 네이티브 시작 화면에 가려
  /// 램프가 켜지는 것이 보이지 않는다. 테스트에는 화면이 없어서 직접 넣는다.
  final Future<void>? ready;

  @override
  State<SplashGate> createState() => _SplashGateState();
}

class _SplashGateState extends State<SplashGate> with SingleTickerProviderStateMixin {
  late final _run = AnimationController(vsync: this, duration: const Duration(milliseconds: 1200));
  late final _lamp = CurvedAnimation(
    parent: _run,
    curve: const Interval(0.1, 0.5, curve: Curves.easeOut),
  );
  late final _cover = ReverseAnimation(CurvedAnimation(parent: _run, curve: const Interval(0.8, 1)));
  bool _done = false;

  @override
  void initState() {
    super.initState();
    _run.addStatusListener((status) {
      if (status.isCompleted) setState(() => _done = true);
    });
    (widget.ready ?? WidgetsBinding.instance.waitUntilFirstFrameRasterized).then((_) {
      if (mounted && !_done) _run.forward();
    });
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (!_done && MediaQuery.disableAnimationsOf(context)) {
      _run.stop();
      _done = true;
    }
  }

  @override
  void dispose() {
    _run.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    // 걷힌 뒤에도 Stack을 남긴다. 구조가 바뀌면 child가 새로 만들어져 화면 상태를 잃는다.
    return Stack(
      textDirection: TextDirection.ltr,
      fit: StackFit.expand,
      children: [
        ExcludeSemantics(excluding: !_done, child: widget.child),
        if (!_done)
          FadeTransition(
            opacity: _cover,
            child: AnnotatedRegion(
              value: SystemUiOverlayStyle.light,
              child: ColoredBox(
                color: markInkColor,
                child: Center(
                  child: CustomPaint(
                    size: const Size.square(288),
                    painter: MarkPainter(lamp: _lamp),
                  ),
                ),
              ),
            ),
          ),
      ],
    );
  }
}
