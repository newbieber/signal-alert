import 'package:flutter/material.dart';
import 'package:signal_app/notice.dart';

/// 검색 화면 자리 (docs/screens/stock.md 3번). 2단계에서 채운다.
class SearchScreen extends StatelessWidget {
  const SearchScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('종목 검색')),
      body: const NotYet('종목 검색은 2단계에서 붙입니다.'),
    );
  }
}

/// 종목 상세 자리 (docs/screens/stock.md 4번). 3단계에서 차트를 채운다.
class StockScreen extends StatelessWidget {
  const StockScreen({super.key, required this.symbol});

  final String symbol;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(symbol)),
      body: ListView(
        padding: const EdgeInsets.symmetric(horizontal: 16),
        children: const [
          NotYet('종목 상세와 차트는 3단계에서 붙입니다.'),
          Disclaimer(),
        ],
      ),
    );
  }
}
