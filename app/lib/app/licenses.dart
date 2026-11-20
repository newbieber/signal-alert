import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

/// 차트 라이선스 고지 (ADR-0024). Lightweight Charts의 NOTICE를 앱의 라이선스 화면(설정 → 오픈소스 라이선스)에 넣는다.
/// TradingView 링크는 차트 안의 attributionLogo가 맡는다.
void addChartLicense() {
  LicenseRegistry.addLicense(() async* {
    final notice = await rootBundle.loadString('assets/chart/NOTICE');
    final license = await rootBundle.loadString('assets/chart/LICENSE');
    yield LicenseEntryWithLineBreaks(['TradingView Lightweight Charts'], '$notice\n\n$license');
  });
}
