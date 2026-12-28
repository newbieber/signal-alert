import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:signal_app/ui/common/mark.dart';
import 'package:signal_app/ui/splash/splash_gate.dart';

/// 만들어진 횟수를 세는 화면. 스플래시가 걷힐 때 다시 만들어지면 안 된다.
class _Home extends StatefulWidget {
  const _Home(this.log);

  final List<String> log;

  @override
  State<_Home> createState() => _HomeState();
}

class _HomeState extends State<_Home> {
  @override
  void initState() {
    super.initState();
    widget.log.add('만듦');
  }

  @override
  Widget build(BuildContext context) => GestureDetector(
    onTap: () => widget.log.add('누름'),
    child: const Text('홈', textDirection: TextDirection.ltr),
  );
}

Widget _app(Widget child, {bool still = false}) => MediaQuery(
  data: MediaQueryData(disableAnimations: still),
  child: child,
);

final _cover = find.byWidgetPredicate((w) => w is CustomPaint && w.painter is MarkPainter);

void main() {
  testWidgets('스플래시는 홈을 뒤에서 만들어 두고, 덮는 동안 누름을 막고, 걷힌 뒤 홈을 다시 만들지 않는다', (tester) async {
    final log = <String>[];
    await tester.pumpWidget(_app(SplashGate(ready: Future.value(), child: _Home(log))));
    expect(_cover, findsOneWidget);
    expect(log, ['만듦']);
    await tester.tapAt(tester.getCenter(find.text('홈')));
    expect(log, ['만듦']);

    await tester.pumpAndSettle();
    expect(_cover, findsNothing);
    await tester.tap(find.text('홈'));
    expect(log, ['만듦', '누름']);
  });

  testWidgets('애니메이션을 끈 기기에서는 스플래시를 덮지 않는다', (tester) async {
    await tester.pumpWidget(_app(SplashGate(ready: Future.value(), child: _Home([])), still: true));
    expect(_cover, findsNothing);
  });

  testWidgets('불러오는 중 표시는 읽어 주는 이름이 있고, 애니메이션을 끄면 멈춘다', (tester) async {
    await tester.pumpWidget(
      _app(const Directionality(textDirection: TextDirection.ltr, child: MarkLoading()), still: true),
    );
    expect(find.bySemanticsLabel('불러오는 중'), findsOneWidget);
    expect(tester.hasRunningAnimations, isFalse);

    await tester.pumpWidget(_app(const Directionality(textDirection: TextDirection.ltr, child: MarkLoading())));
    await tester.pump();
    expect(tester.hasRunningAnimations, isTrue);
  });
}
