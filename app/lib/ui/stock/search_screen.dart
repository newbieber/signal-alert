import 'dart:async';

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:signal_app/domain/stock.dart';
import 'package:signal_app/services/search_service.dart';
import 'package:signal_app/ui/common/colors.dart';

/// 검색 화면 (docs/screens/stock.md 3번). 로그인 없이 들어오는 둘러보기 화면이다 (ADR-0026).
///
/// - 글자가 바뀔 때마다 보내지 않고, 입력이 [debounce]만큼 멈추면 한 번 보낸다 (한글은 자모마다 바뀐다).
/// - 요청마다 번호를 붙여, 가장 최근 요청이 아닌 응답은 버린다. 느린 "삼" 응답이 "삼성전자" 결과를 덮지 않게.
/// - 입력 전에는 최근 본 종목(기기에만 저장)을 보인다.
/// - 상장 폐지 종목은 같은 순서로 섞어 보이고, 글자색(ink-2)과 "상장 폐지" 글자를 함께 쓴다. 색만으로 나누지 않는다.
/// - ☆(담았는지)는 즐겨찾기(5단계)에서 붙인다.
class SearchScreen extends StatefulWidget {
  const SearchScreen({super.key, required this.searches, this.debounce = const Duration(milliseconds: 300)});

  final SearchService searches;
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
    widget.searches.recent().then((items) {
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
      final found = await widget.searches.search(text);
      if (!mounted || number != _sent) return; // 늦게 온 옛 응답
      setState(() {
        _results = found;
        _loading = false;
      });
    } on SearchException catch (error) {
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
