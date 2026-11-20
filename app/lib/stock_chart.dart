import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';
import 'package:signal_app/chart_api.dart';
import 'package:webview_flutter/webview_flutter.dart';

/// 차트에 넘기는 값. 화면은 이것만 만들고, 어떻게 그리는지는 [ChartViewBuilder]가 정한다.
class ChartViewProps {
  const ChartViewProps({
    required this.candles,
    required this.currency,
    required this.hasOlder,
    required this.visibleLast,
    required this.viewRequest,
    required this.onNeedOlder,
  });

  /// 오래된 순 전체. 더 과거를 받으면 앞에 붙은 목록이 다시 온다.
  final List<ChartCandle> candles;

  /// `KRW`면 가격 축을 소수 없이 그린다.
  final String? currency;
  final bool hasOlder;

  /// 최근 몇 봉을 보이게 할지 (기간 단추). null이면 전체.
  final int? visibleLast;

  /// 기간을 다시 맞춰 달라는 요청 번호. 바뀔 때만 [visibleLast]를 적용한다.
  /// 사용자가 과거로 밀어 봉이 앞에 붙을 때는 그대로 두어 보던 자리가 튀지 않게 한다.
  final int viewRequest;

  /// 사용자가 차트를 과거 끝까지 밀었다.
  final VoidCallback onNeedOlder;
}

typedef ChartViewBuilder = Widget Function(ChartViewProps props);

/// 실제 앱의 차트: Lightweight Charts를 WebView에 띄운다 (ADR-0024).
/// Dart ↔ JS 다리는 이 파일에만 있다. 위젯 테스트는 WebView를 띄울 수 없어서 가짜 [ChartViewBuilder]를 넣는다.
Widget webChartView(ChartViewProps props) => WebStockChart(props: props);

class WebStockChart extends StatefulWidget {
  const WebStockChart({super.key, required this.props});

  final ChartViewProps props;

  @override
  State<WebStockChart> createState() => _WebStockChartState();
}

class _WebStockChartState extends State<WebStockChart> {
  late final WebViewController _controller;
  bool _ready = false;
  List<ChartCandle> _drawn = const [];
  int? _drawnRequest;

  @override
  void initState() {
    super.initState();
    _controller = WebViewController()
      ..setJavaScriptMode(JavaScriptMode.unrestricted)
      ..setBackgroundColor(const Color(0xFFF4F1EA))
      ..addJavaScriptChannel('SignalChart', onMessageReceived: _received)
      ..loadFlutterAsset('assets/chart/index.html');
  }

  void _received(JavaScriptMessage message) {
    final Object? decoded;
    try {
      decoded = jsonDecode(message.message);
    } catch (error) {
      return;
    }
    if (decoded is! Map) {
      return;
    }
    switch (decoded['type']) {
      case 'ready':
        _ready = true;
        _drawn = const [];
        _sync();
      case 'older':
        widget.props.onNeedOlder();
    }
  }

  @override
  void didUpdateWidget(WebStockChart oldWidget) {
    super.didUpdateWidget(oldWidget);
    _sync();
  }

  /// 그린 것과 새 값의 차이만 JS에 보낸다. 앞에 과거가 붙었으면 prepend, 아니면 처음부터 show.
  void _sync() {
    if (!_ready) {
      return;
    }
    final props = widget.props;
    final next = props.candles;
    if (!identical(_drawn, next)) {
      final added = _prependedCount(_drawn, next);
      if (added > 0) {
        _run('window.signalChart.prepend(${_payload(next.sublist(0, added))}, ${props.hasOlder})');
      } else {
        _run('window.signalChart.show(${_payload(next)}, ${props.hasOlder}, ${jsonEncode(props.currency)})');
        _drawnRequest = null;
      }
      _drawn = next;
    }
    if (props.viewRequest != _drawnRequest) {
      final visible = props.visibleLast;
      if (visible != null) {
        _run('window.signalChart.showLast($visible)');
      }
      _drawnRequest = props.viewRequest;
    }
  }

  void _run(String script) {
    _controller.runJavaScript(script);
  }

  @override
  Widget build(BuildContext context) {
    return WebViewWidget(
      controller: _controller,
      // 차트 안에서는 끌기·확대를 차트가 받는다. 화면 스크롤은 차트 밖에서 한다.
      gestureRecognizers: {Factory<OneSequenceGestureRecognizer>(EagerGestureRecognizer.new)},
    );
  }
}

/// [next]가 [drawn] 앞에 과거 봉을 붙인 목록이면 붙은 수, 아니면 0.
int _prependedCount(List<ChartCandle> drawn, List<ChartCandle> next) {
  if (drawn.isEmpty || next.length <= drawn.length) {
    return 0;
  }
  final added = next.length - drawn.length;
  final sameStart = next[added].sessionDate == drawn.first.sessionDate;
  final sameEnd = next.last.sessionDate == drawn.last.sessionDate;
  return sameStart && sameEnd ? added : 0;
}

/// JS 문자열 리터럴로 넣을 봉 목록. jsonEncode를 두 번 해서 따옴표·특수 문자가 깨지지 않게 한다.
String _payload(List<ChartCandle> candles) {
  final rows = [
    for (final c in candles)
      {'t': sessionDateText(c.sessionDate), 'o': c.open, 'h': c.high, 'l': c.low, 'c': c.close, 'v': c.volume},
  ];
  return jsonEncode(jsonEncode(rows));
}

@visibleForTesting
int prependedCountForTest(List<ChartCandle> drawn, List<ChartCandle> next) => _prependedCount(drawn, next);
