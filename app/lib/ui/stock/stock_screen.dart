import 'package:flutter/material.dart';
import 'package:signal_app/domain/market.dart';
import 'package:signal_app/domain/stock.dart';
import 'package:signal_app/services/chart_service.dart';
import 'package:signal_app/services/search_service.dart';
import 'package:signal_app/ui/common/colors.dart';
import 'package:signal_app/ui/common/format.dart';
import 'package:signal_app/ui/common/mark.dart';
import 'package:signal_app/ui/common/notice.dart';
import 'package:signal_app/ui/common/parts.dart';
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
      appBar: AppBar(),
      body: ListView(
        padding: const EdgeInsets.symmetric(horizontal: 20),
        children: [
          if (_error != null) _Failed(message: _error!, onRetry: _load),
          if (_error == null && page == null)
            const Padding(
              padding: EdgeInsets.all(32),
              child: Center(child: MarkLoading()),
            ),
          if (page != null) ...[
            _PriceHeader(page: page, candles: _candles),
            if (!page.backfilled) const _Note('과거 일봉을 채우는 중입니다. 지금은 최근 일봉만 보입니다.'),
            if (_candles.isEmpty)
              const _Note('아직 저장된 일봉이 없습니다.')
            else ...[
              SizedBox(height: 2, child: _loadingOlder ? const LinearProgressIndicator() : null),
              SizedBox(
                height: 340,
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
              const SizedBox(height: 12),
              ChoiceBar<ChartPeriod>(
                choices: {for (final p in ChartPeriod.values) p: p.label},
                selected: _period,
                onSelected: _choose,
              ),
              const SizedBox(height: 28),
              _DaySummary(candle: _candles.last, currency: page.currency),
            ],
          ],
          const Disclaimer(),
        ],
      ),
    );
  }
}

/// 이름, 마지막 종가, 등락, 기준일. 가격이 이 화면에서 가장 크다.
class _PriceHeader extends StatelessWidget {
  const _PriceHeader({required this.page, required this.candles});

  final ChartPage page;
  final List<ChartCandle> candles;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final last = candles.lastOrNull;
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Wrap(
            crossAxisAlignment: WrapCrossAlignment.center,
            spacing: 8,
            children: [
              Text(page.name, style: text.titleMedium),
              Text(
                '${page.symbol} · ${marketName(page.market)}${page.isListed ? '' : ' · 상장 폐지'}',
                style: text.bodySmall,
              ),
            ],
          ),
          if (last != null) ...[
            const SizedBox(height: 2),
            Text(formatPrice(last.close, page.currency), style: text.headlineSmall),
            const SizedBox(height: 2),
            Wrap(
              crossAxisAlignment: WrapCrossAlignment.center,
              spacing: 8,
              children: [
                if (candles.length > 1) _change(text, candles[candles.length - 2].close, last.close),
                Text('${last.sessionDate.month}월 ${last.sessionDate.day}일 장 마감 기준', style: text.bodySmall),
              ],
            ),
          ],
        ],
      ),
    );
  }

  Widget _change(TextTheme text, double previous, double close) {
    final diff = close - previous;
    return Text(
      '${diff > 0 ? '+' : ''}${formatPrice(diff, page.currency)} (${formatRatio(changeRatio(previous, close))})',
      style: text.titleSmall?.copyWith(color: changeColor(diff)),
    );
  }
}

/// 마지막 거래일의 시가·고가·저가·거래량. 이미 받은 일봉에서 꺼내므로 서버를 더 부르지 않는다.
class _DaySummary extends StatelessWidget {
  const _DaySummary({required this.candle, required this.currency});

  final ChartCandle candle;
  final String? currency;

  @override
  Widget build(BuildContext context) {
    final day = candle.sessionDate;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text('${day.month}월 ${day.day}일 시세', style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 8),
        ValueRow(label: '시가', value: formatPrice(candle.open, currency)),
        ValueRow(label: '고가', value: formatPrice(candle.high, currency)),
        ValueRow(label: '저가', value: formatPrice(candle.low, currency)),
        ValueRow(label: '거래량', value: '${formatCount(candle.volume)}주'),
      ],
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
