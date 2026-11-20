import 'package:flutter/material.dart';
import 'package:signal_app/domain/market.dart';
import 'package:signal_app/domain/stock.dart';
import 'package:signal_app/services/chart_service.dart';
import 'package:signal_app/services/search_service.dart';
import 'package:signal_app/ui/common/colors.dart';
import 'package:signal_app/ui/common/format.dart';
import 'package:signal_app/ui/common/notice.dart';
import 'package:signal_app/ui/stock/chart_view.dart';
import 'package:signal_app/ui/stock/web_chart.dart';

/// 종목 상세 (docs/screens/stock.md 4번). 3단계는 가격·일봉 차트·기간 단추까지.
/// ☆ 담기, 매매법 지표, 켜진 날 표시는 4~5단계에서 붙인다.
class StockScreen extends StatefulWidget {
  const StockScreen({
    super.key,
    required this.symbol,
    required this.charts,
    required this.searches,
    this.chartView = webChartView,
  });

  final String symbol;
  final ChartService charts;

  /// 열린 종목을 최근 본 종목에 넣는다 (기기에만).
  final SearchService searches;
  final ChartViewBuilder chartView;

  @override
  State<StockScreen> createState() => _StockScreenState();
}

class _StockScreenState extends State<StockScreen> {
  ChartPage? _first;
  List<ChartCandle> _candles = const [];
  DateTime? _nextBefore;
  String? _error;
  bool _loadingOlder = false;
  ChartPeriod _period = ChartPeriod.threeMonths;
  int _viewRequest = 0;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() => _error = null);
    try {
      final page = await widget.charts.first(widget.symbol);
      if (!mounted) return;
      setState(() {
        _first = page;
        _candles = page.candles;
        _nextBefore = page.nextBefore;
        _viewRequest++;
      });
      widget.searches.remember(
        FoundStock(symbol: page.symbol, name: page.name, market: page.market, isListed: page.isListed),
      );
    } on ChartException catch (error) {
      if (!mounted) return;
      setState(() => _error = error.message);
    }
  }

  /// 더 과거 한 쪽을 앞에 붙인다. 이미 받는 중이거나 더 없으면 아무것도 하지 않는다.
  Future<bool> _older() async {
    final before = _nextBefore;
    if (_loadingOlder || before == null) return false;
    setState(() => _loadingOlder = true);
    try {
      final page = await widget.charts.older(widget.symbol, before);
      if (!mounted) return false;
      setState(() {
        _candles = [...page.candles, ..._candles];
        _nextBefore = page.nextBefore;
      });
      return true;
    } on ChartException catch (error) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(error.message)));
      }
      return false;
    } finally {
      if (mounted) setState(() => _loadingOlder = false);
    }
  }

  /// 기간 단추. 그 기간만큼 봉이 없으면 과거를 먼저 받는다 (서버 DB만 읽으므로 토스 한도를 쓰지 않는다).
  Future<void> _choose(ChartPeriod period) async {
    setState(() {
      _period = period;
      _loadingOlder = true;
    });
    try {
      final filled = await widget.charts.fillTo(widget.symbol, _candles, _nextBefore, period.sessions);
      if (!mounted) return;
      setState(() {
        _candles = filled.candles;
        _nextBefore = filled.nextBefore;
      });
    } on ChartException catch (error) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(error.message)));
    } finally {
      if (mounted) {
        setState(() {
          _loadingOlder = false;
          _viewRequest++;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final page = _first;
    return Scaffold(
      appBar: AppBar(title: Text(page == null ? widget.symbol : '${page.name}  ${page.symbol}')),
      body: ListView(
        padding: const EdgeInsets.symmetric(horizontal: 16),
        children: [
          if (_error != null) _Failed(message: _error!, onRetry: _load),
          if (_error == null && page == null)
            const Padding(
              padding: EdgeInsets.all(32),
              child: Center(child: CircularProgressIndicator()),
            ),
          if (page != null) ...[
            _PriceHeader(page: page, candles: _candles),
            if (!page.backfilled) const _Note('과거 일봉을 채우는 중입니다. 지금은 최근 일봉만 보입니다.'),
            if (_candles.isEmpty)
              const _Note('아직 저장된 일봉이 없습니다.')
            else ...[
              _PeriodButtons(selected: _period, onSelected: _choose),
              SizedBox(
                height: 360,
                child: widget.chartView(
                  ChartViewProps(
                    candles: _candles,
                    currency: page.currency,
                    hasOlder: _nextBefore != null,
                    visibleLast: _period.sessions,
                    viewRequest: _viewRequest,
                    onNeedOlder: _older,
                  ),
                ),
              ),
              if (_loadingOlder) const LinearProgressIndicator(),
            ],
          ],
          const Disclaimer(),
        ],
      ),
    );
  }
}

class _PriceHeader extends StatelessWidget {
  const _PriceHeader({required this.page, required this.candles});

  final ChartPage page;
  final List<ChartCandle> candles;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final market = page.market == 'KR' ? '한국' : '미국';
    final lines = <Widget>[
      Row(
        children: [
          Text('${page.symbol} · $market', style: text.bodyMedium),
          if (!page.isListed) ...[const SizedBox(width: 8), Text('상장 폐지', style: text.bodyMedium)],
        ],
      ),
    ];
    if (candles.isNotEmpty) {
      final last = candles.last;
      lines.add(Text(formatPrice(last.close, page.currency), style: text.headlineSmall));
      if (candles.length > 1) {
        final previous = candles[candles.length - 2].close;
        final diff = last.close - previous;
        final color = diff > 0 ? upColor : (diff < 0 ? downColor : null);
        final sign = diff > 0 ? '+' : '';
        final ratio = previous == 0 ? 0 : diff / previous * 100;
        lines.add(
          Text(
            '$sign${formatPrice(diff, page.currency)} ($sign${ratio.toStringAsFixed(2)}%)',
            style: text.bodyLarge?.copyWith(color: color),
          ),
        );
      }
      final day = last.sessionDate;
      lines.add(Text('${day.month}월 ${day.day}일 장 마감 기준', style: text.bodySmall));
    }
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 12),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: lines),
    );
  }
}

class _PeriodButtons extends StatelessWidget {
  const _PeriodButtons({required this.selected, required this.onSelected});

  final ChartPeriod selected;
  final ValueChanged<ChartPeriod> onSelected;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: SegmentedButton<ChartPeriod>(
        segments: [for (final p in ChartPeriod.values) ButtonSegment(value: p, label: Text(p.label))],
        selected: {selected},
        showSelectedIcon: false,
        onSelectionChanged: (chosen) => onSelected(chosen.first),
      ),
    );
  }
}

class _Note extends StatelessWidget {
  const _Note(this.message);

  final String message;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Text(message, style: Theme.of(context).textTheme.bodySmall),
    );
  }
}

class _Failed extends StatelessWidget {
  const _Failed({required this.message, required this.onRetry});

  final String message;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(message, style: Theme.of(context).textTheme.bodyMedium),
          const SizedBox(height: 8),
          OutlinedButton(onPressed: onRetry, child: const Text('다시 시도')),
        ],
      ),
    );
  }
}
