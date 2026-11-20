import 'package:flutter/widgets.dart';
import 'package:signal_app/domain/market.dart';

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
