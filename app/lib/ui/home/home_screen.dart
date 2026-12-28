import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:signal_app/domain/market.dart';
import 'package:signal_app/domain/stock.dart';
import 'package:signal_app/services/chart_service.dart';
import 'package:signal_app/services/search_service.dart';
import 'package:signal_app/ui/common/colors.dart';
import 'package:signal_app/ui/common/format.dart';
import 'package:signal_app/ui/common/notice.dart';
import 'package:signal_app/ui/common/parts.dart';

/// 홈 탭: 시장과 종목 둘러보기 (docs/screens/home.md 4번, ADR-0031). 로그인하지 않아도 똑같이 보인다.
///
/// 위에서부터 검색창, 최근 본 종목, 매매법으로 가는 칸, 고지. 시장 순위는 데이터를 붙일 때 넣는다 (4-5번).
class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key, required this.searches, required this.charts});

  final SearchService searches;
  final ChartService charts;

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  List<FoundStock>? _recent;

  /// 종목 코드 → 최근 일봉. 받지 못했거나 저장한 일봉이 없는 종목은 없다.
  final Map<String, ChartPage> _quotes = {};
  int _asked = 0;

  @override
  void initState() {
    super.initState();
    // 종목 상세를 보고 뒤로 오면 이 화면은 다시 만들어지지 않으므로, 목록이 바뀌었다는 알림을 듣는다.
    widget.searches.recentChanged.addListener(_load);
    _load();
  }

  @override
  void dispose() {
    widget.searches.recentChanged.removeListener(_load);
    super.dispose();
  }

  Future<void> _load() async {
    final number = ++_asked;
    final items = await widget.searches.recent();
    if (!mounted || number != _asked) return;
    setState(() => _recent = items);
    await Future.wait([for (final stock in items) _quote(stock.symbol, number)]);
  }

  Future<void> _quote(String symbol, int number) async {
    try {
      final page = await widget.charts.glance(symbol);
      if (mounted && number == _asked && page.candles.isNotEmpty) setState(() => _quotes[symbol] = page);
    } on ChartException {
      // 가격 없이 이름만 보인다. 줄을 누르면 종목 상세가 이유와 다시 시도를 보여 준다.
    }
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final recent = _recent;
    return Scaffold(
      appBar: AppBar(title: const Text('signal')),
      body: RefreshIndicator(
        onRefresh: _load,
        child: ListView(
          padding: const EdgeInsets.only(top: 4, bottom: 8),
          children: [
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 20),
              child: _SearchBox(onTap: () => context.go('/home/search')),
            ),
            const SizedBox(height: 28),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 20),
              child: Text('최근 본 종목', style: text.titleMedium),
            ),
            const SizedBox(height: 4),
            if (recent != null && recent.isEmpty)
              const Padding(
                padding: EdgeInsets.fromLTRB(20, 8, 20, 0),
                child: Text('아직 본 종목이 없습니다. 이름이나 코드로 찾아 보세요.', style: TextStyle(color: ink2Color)),
              ),
            for (final stock in recent ?? const <FoundStock>[])
              _RecentRow(
                stock: stock,
                page: _quotes[stock.symbol],
                onTap: () => context.go('/home/stock/${Uri.encodeComponent(stock.symbol)}'),
              ),
            const SizedBox(height: 28),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 20),
              child: FillCard(
                onTap: () => context.go('/methods'),
                child: Row(
                  children: [
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text('어떤 조건을 볼지 정하기', style: text.titleSmall),
                          const SizedBox(height: 2),
                          Text('매매법을 고르고 수치를 내 기준으로 바꿉니다', style: text.bodySmall),
                        ],
                      ),
                    ),
                    const Icon(Icons.chevron_right_rounded, color: mutedColor),
                  ],
                ),
              ),
            ),
            const Padding(padding: EdgeInsets.symmetric(horizontal: 20), child: Disclaimer()),
          ],
        ),
      ),
    );
  }
}

/// 누르면 검색 화면으로 가는 칸. 입력창처럼 보이지만 글은 검색 화면에서 친다.
class _SearchBox extends StatelessWidget {
  const _SearchBox({required this.onTap});

  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return FillCard(
      onTap: onTap,
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
      child: const Row(
        children: [
          Icon(Icons.search_rounded, size: 22, color: mutedColor),
          SizedBox(width: 10),
          Text('종목 이름이나 코드 검색', style: TextStyle(color: ink2Color)),
        ],
      ),
    );
  }
}

/// 최근 본 종목 한 줄: 이름, 기준일, 작은 선, 마지막 종가와 등락률.
class _RecentRow extends StatelessWidget {
  const _RecentRow({required this.stock, required this.page, required this.onTap});

  final FoundStock stock;
  final ChartPage? page;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final candles = page?.candles ?? const <ChartCandle>[];
    final last = candles.lastOrNull;
    final ratio = candles.length < 2 ? null : changeRatio(candles[candles.length - 2].close, last!.close);
    final color = changeColor(ratio ?? 0);
    final day = last == null ? '' : ' · ${last.sessionDate.month}월 ${last.sessionDate.day}일 마감';
    return InkWell(
      onTap: onTap,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 11),
        child: Row(
          children: [
            StockAvatar(stock: stock),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(stock.name, style: text.titleSmall, maxLines: 1, overflow: TextOverflow.ellipsis),
                  Text(
                    stock.isListed ? '${marketName(stock.market)}$day' : '${marketName(stock.market)} · 상장 폐지',
                    style: text.bodySmall,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                ],
              ),
            ),
            if (last != null) ...[
              const SizedBox(width: 8),
              Sparkline(values: [for (final c in candles) c.close], color: color),
              const SizedBox(width: 12),
              Column(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  Text(formatPrice(last.close, page!.currency), style: text.titleSmall),
                  if (ratio != null)
                    Text(
                      formatRatio(ratio),
                      style: text.bodySmall?.copyWith(color: color, fontWeight: FontWeight.w600),
                    ),
                ],
              ),
            ],
          ],
        ),
      ),
    );
  }
}
