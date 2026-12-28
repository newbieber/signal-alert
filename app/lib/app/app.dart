import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:signal_app/adapters/http/account_api.dart';
import 'package:signal_app/adapters/http/chart_api.dart';
import 'package:signal_app/adapters/http/search_api.dart';
import 'package:signal_app/adapters/http/settings_api.dart';
import 'package:signal_app/adapters/storage/device_id.dart';
import 'package:signal_app/adapters/storage/recent_stocks.dart';
import 'package:signal_app/app/router.dart';
import 'package:signal_app/services/account_service.dart';
import 'package:signal_app/services/chart_service.dart';
import 'package:signal_app/services/search_service.dart';
import 'package:signal_app/services/session.dart';
import 'package:signal_app/services/settings_service.dart';
import 'package:signal_app/ui/common/theme.dart';
import 'package:signal_app/ui/splash/splash_gate.dart';
import 'package:signal_app/ui/stock/chart_view.dart';

/// 앱 전체. **구현체(어댑터)를 고르는 곳은 여기 하나**다 (ADR-0027, 서버의 create_app·cli와 같은 자리).
///
/// 화면은 서비스만 받고, 서비스는 포트만 안다. 서버 주소·기기 저장소·HTTP 클라이언트는 여기서 정해 넣는다.
/// 테스트는 서비스(또는 그 안의 포트)를 가짜로 넘긴다.
class SignalApp extends StatefulWidget {
  const SignalApp({
    super.key,
    required this.session,
    this.accounts,
    this.charts,
    this.searches,
    this.settings,
    this.chartView,
    this.devShell = false,
    this.splash = false,
    this.locale,
    this.iphone,
  });

  final SessionStore session;
  final AccountService? accounts;
  final ChartService? charts;
  final SearchService? searches;
  final SettingsService? settings;
  final ChartViewBuilder? chartView;
  final bool devShell;

  /// 켤 때 스플래시를 덮을지. 앱(main)만 켜고, 화면 테스트는 바로 화면을 본다.
  final bool splash;
  final String? locale;
  final bool? iphone;

  @override
  State<SignalApp> createState() => _SignalAppState();
}

class _SignalAppState extends State<SignalApp> {
  late final AccountService accounts = widget.accounts ?? AccountService(AccountApi());

  // 차트 요청에 로그인 토큰(있으면)과 기기 ID를 붙인다. 서버가 조회 수를 셀 때 같은 사람의 반복을 거른다 (ADR-0025).
  late final ChartService charts =
      widget.charts ??
      ChartService(
        ChartApi(
          headers: () async => {
            if (widget.session.token.isNotEmpty) 'Authorization': 'Bearer ${widget.session.token}',
            'X-Device-Id': await DeviceId().load(),
          },
        ),
      );

  late final SearchService searches = widget.searches ?? SearchService(SearchApi(), RecentStocks());

  late final SettingsService settings = widget.settings ?? SettingsService(SettingsApi(), widget.session);

  // 라우터는 한 번만 만든다. build마다 새로 만들면 화면 스택이 처음 상태로 돌아간다.
  late final GoRouter router = buildRouter(
    session: widget.session,
    accounts: accounts,
    charts: charts,
    searches: searches,
    settings: settings,
    chartView: widget.chartView,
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
      theme: signalTheme(),
      routerConfig: router,
      builder: widget.splash ? (context, child) => SplashGate(child: child!) : null,
    );
  }
}
