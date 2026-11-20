import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:signal_app/account_api.dart';
import 'package:signal_app/chart_api.dart';
import 'package:signal_app/router.dart';
import 'package:signal_app/search_api.dart';
import 'package:signal_app/session.dart';
import 'package:signal_app/stock_chart.dart';

/// `flutter run --dart-define=SIGNAL_DEV_SHELL=true`로 실행했을 때만 켜진다.
/// 앱 구글 로그인이 아직 없어서 로그인 없이 탭 틀을 볼 수 있게 만든 개발용 입구로, 일반 빌드에는 보이지 않는다.
const devShell = bool.fromEnvironment('SIGNAL_DEV_SHELL');

void main() {
  addChartLicense();
  runApp(SignalApp(session: SessionStore(), api: AccountApi(), devShell: devShell));
}

class SignalApp extends StatefulWidget {
  const SignalApp({
    super.key,
    required this.session,
    required this.api,
    this.chartApi,
    this.chartView,
    this.searchApi,
    this.devShell = false,
    this.locale,
    this.iphone,
  });

  final SessionStore session;
  final AccountApi api;
  final ChartApi? chartApi;
  final ChartViewBuilder? chartView;
  final SearchApi? searchApi;
  final bool devShell;
  final String? locale;
  final bool? iphone;

  @override
  State<SignalApp> createState() => _SignalAppState();
}

class _SignalAppState extends State<SignalApp> {
  // 라우터는 한 번만 만든다. build마다 새로 만들면 화면 스택이 처음 상태로 돌아간다.
  late final GoRouter router = buildRouter(
    session: widget.session,
    api: widget.api,
    chartApi: widget.chartApi,
    chartView: widget.chartView,
    searchApi: widget.searchApi,
    devShell: widget.devShell,
    locale: widget.locale,
    iphone: widget.iphone,
  );

  @override
  void dispose() {
    router.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp.router(
      title: 'signal',
      theme: ThemeData(
        scaffoldBackgroundColor: const Color(0xFFF4F1EA),
        colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF1C1915)),
      ),
      routerConfig: router,
    );
  }
}

/// 차트 라이선스 고지 (ADR-0024). Lightweight Charts의 NOTICE를 앱의 라이선스 화면(설정 → 오픈소스 라이선스)에 넣는다.
/// TradingView 링크는 차트 안의 attributionLogo가 맡는다.
void addChartLicense() {
  LicenseRegistry.addLicense(() async* {
    final notice = await rootBundle.loadString('assets/chart/NOTICE');
    final license = await rootBundle.loadString('assets/chart/LICENSE');
    yield LicenseEntryWithLineBreaks(['TradingView Lightweight Charts'], '$notice\n\n$license');
  });
}
