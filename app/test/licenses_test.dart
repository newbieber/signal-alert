import 'package:flutter/foundation.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:signal_app/app/licenses.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('차트 라이선스의 고지와 전문이 목록에 들어간다 (ADR-0024, ADR-0043)', () async {
    addChartLicense();
    final entries = await LicenseRegistry.licenses.toList();
    final chart = entries.where((entry) => entry.packages.contains('TradingView Lightweight Charts')).toList();
    expect(chart, hasLength(1));
    final text = chart.single.paragraphs.map((paragraph) => paragraph.text).join('\n');
    expect(text, contains('TradingView'));
    expect(text, contains('Apache License'));
  });
}
