import 'dart:async';

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:signal_app/chart_api.dart';
import 'package:signal_app/notice.dart';
import 'package:signal_app/recent_stocks.dart';
import 'package:signal_app/search_api.dart';
import 'package:signal_app/stock_chart.dart';

/// 검색 화면 (docs/screens/stock.md 3번). 로그인 없이 들어오는 둘러보기 화면이다 (ADR-0026).
///
/// - 글자가 바뀔 때마다 보내지 않고, 입력이 [debounce]만큼 멈추면 한 번 보낸다 (한글은 자모마다 바뀐다).
/// - 요청마다 번호를 붙여, 가장 최근 요청이 아닌 응답은 버린다. 느린 "삼" 응답이 "삼성전자" 결과를 덮지 않게.
/// - 입력 전에는 최근 본 종목(기기에만 저장)을 보인다.
/// - 상장 폐지 종목은 같은 순서로 섞어 보이고, 글자색(ink-2)과 "상장 폐지" 글자를 함께 쓴다. 색만으로 나누지 않는다.
/// - ☆(담았는지)는 즐겨찾기(5단계)에서 붙인다.
class SearchScreen extends StatefulWidget {
  SearchScreen({super.key, SearchApi? api, RecentStocks? recent, this.debounce = const Duration(milliseconds: 300)})
    : api = api ?? SearchApi(),
      recent = recent ?? RecentStocks();

  final SearchApi api;
  final RecentStocks recent;
  final Duration debounce;

  @override
  State<SearchScreen> createState() => _SearchScreenState();
}

class _SearchScreenState extends State<SearchScreen> {
  final _query = TextEditingController();
  Timer? _wait;
  int _sent = 0;
  String _text = '';
  List<FoundStock>? _results;
  List<FoundStock> _recent = const [];
  String? _error;
  bool _loading = false;

  @override
  void initState() {
    super.initState();
    widget.recent.load().then((items) {
      if (mounted) setState(() => _recent = items);
    });
  }

  @override
  void dispose() {
    _wait?.cancel();
    _query.dispose();
    super.dispose();
  }

  void _changed(String value) {
    _wait?.cancel();
    final text = value.trim();
    if (text.isEmpty) {
      _sent++; // 이미 보낸 요청의 응답은 버린다
      setState(() {
        _text = '';
        _results = null;
        _error = null;
        _loading = false;
      });
      return;
    }
    _wait = Timer(widget.debounce, () => _search(text));
  }

  Future<void> _search(String text) async {
    final number = ++_sent;
    setState(() {
      _text = text;
      _loading = true;
      _error = null;
    });
    try {
      final found = await widget.api.search(text);
      if (!mounted || number != _sent) return; // 늦게 온 옛 응답
      setState(() {
        _results = found;
        _loading = false;
      });
    } on SearchApiException catch (error) {
      if (!mounted || number != _sent) return;
      setState(() {
        _error = error.message;
        _loading = false;
      });
    }
  }

  void _open(FoundStock stock) {
    context.go('/home/stock/${Uri.encodeComponent(stock.symbol)}');
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final results = _results;
    return Scaffold(
      appBar: AppBar(
        title: TextField(
          controller: _query,
          autofocus: true,
          decoration: const InputDecoration(hintText: '종목 이름이나 코드', border: InputBorder.none),
          textInputAction: TextInputAction.search,
          onChanged: _changed,
          onSubmitted: (value) {
            _wait?.cancel();
            if (value.trim().isNotEmpty) _search(value.trim());
          },
        ),
        actions: [
          if (_query.text.isNotEmpty)
            IconButton(
              tooltip: '지우기',
              icon: const Icon(Icons.close),
              onPressed: () {
                _query.clear();
                _changed('');
              },
            ),
        ],
      ),
      body: ListView(
        children: [
          if (_loading) const LinearProgressIndicator(),
          if (_text.isEmpty) ...[
            if (_recent.isNotEmpty)
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 16, 16, 4),
                child: Text('최근 본 종목', style: text.titleSmall),
              ),
            for (final stock in _recent) _StockRow(stock: stock, onTap: () => _open(stock)),
          ] else if (_error != null)
            Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(_error!),
                  const SizedBox(height: 8),
                  OutlinedButton(onPressed: () => _search(_text), child: const Text('다시 시도')),
                ],
              ),
            )
          else if (results != null && results.isEmpty)
            const Padding(padding: EdgeInsets.all(16), child: Text('찾는 종목이 없습니다.'))
          else if (results != null)
            for (final stock in results) _StockRow(stock: stock, onTap: () => _open(stock)),
        ],
      ),
    );
  }
}

/// 보조 글자색 (docs/design/ui-concept.md `ink-2`). 상장 폐지 종목의 이름·코드에 쓴다.
const ink2Color = Color(0xFF5C564C);

class _StockRow extends StatelessWidget {
  const _StockRow({required this.stock, required this.onTap});

  final FoundStock stock;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final market = stock.market == 'KR' ? '한국' : '미국';
    final color = stock.isListed ? null : ink2Color;
    return ListTile(
      title: Text(stock.name, style: TextStyle(color: color)),
      subtitle: Text('${stock.symbol} · $market${stock.isListed ? '' : ' · 상장 폐지'}', style: TextStyle(color: color)),
      onTap: onTap,
    );
  }
}

/// 종목 상세 (docs/screens/stock.md 4번). 3단계는 가격·일봉 차트·기간 단추까지.
/// ☆ 담기, 매매법 지표, 켜진 날 표시는 4~5단계에서 붙인다.
class StockScreen extends StatefulWidget {
  StockScreen({super.key, required this.symbol, ChartApi? api, ChartViewBuilder? chartView, RecentStocks? recent})
    : api = api ?? ChartApi(),
      chartView = chartView ?? webChartView,
      recent = recent ?? RecentStocks();

  final String symbol;
  final ChartApi api;
  final ChartViewBuilder chartView;

  /// 열린 종목을 최근 본 종목에 넣는다 (기기에만).
  final RecentStocks recent;

  @override
  State<StockScreen> createState() => _StockScreenState();
}

/// 기간 단추와 그 기간의 거래일 수 (한 해 약 250거래일).
enum ChartPeriod {
  threeMonths('3개월', 63),
  oneYear('1년', 250),
  fiveYears('5년', 1250);

  const ChartPeriod(this.label, this.sessions);

  final String label;
  final int sessions;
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
      final page = await widget.api.fetch(widget.symbol);
      if (!mounted) return;
      setState(() {
        _first = page;
        _candles = page.candles;
        _nextBefore = page.nextBefore;
        _viewRequest++;
      });
      widget.recent.add(FoundStock(symbol: page.symbol, name: page.name, market: page.market, isListed: page.isListed));
    } on ChartApiException catch (error) {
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
      final page = await widget.api.fetch(widget.symbol, before: before);
      if (!mounted) return false;
      setState(() {
        _candles = [...page.candles, ..._candles];
        _nextBefore = page.nextBefore;
      });
      return true;
    } on ChartApiException catch (error) {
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
    setState(() => _period = period);
    while (_candles.length < period.sessions && _nextBefore != null) {
      if (!await _older()) break;
    }
    if (mounted) setState(() => _viewRequest++);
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

/// docs/design/ui-concept.md 토큰. 빨강·파랑은 가격 방향에만 쓴다.
const upColor = Color(0xFFC8372D);
const downColor = Color(0xFF2C64C9);

/// 원화는 소수 없이 "71,200원", 달러는 "$12.34". 음수는 앞에 -.
String formatPrice(double value, String? currency) {
  final negative = value < 0;
  final abs = value.abs();
  if (currency == 'KRW') {
    return '${negative ? '-' : ''}${_grouped(abs.round().toString())}원';
  }
  final fixed = abs.toStringAsFixed(2);
  final dot = fixed.indexOf('.');
  final body = '${_grouped(fixed.substring(0, dot))}${fixed.substring(dot)}';
  return currency == 'USD' ? '${negative ? '-' : ''}\$$body' : '${negative ? '-' : ''}$body';
}

String _grouped(String digits) {
  final out = StringBuffer();
  for (var i = 0; i < digits.length; i++) {
    if (i > 0 && (digits.length - i) % 3 == 0) out.write(',');
    out.write(digits[i]);
  }
  return out.toString();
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
