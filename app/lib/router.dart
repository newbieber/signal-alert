import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:signal_app/account_api.dart';
import 'package:signal_app/account_home.dart';
import 'package:signal_app/auth_screen.dart';
import 'package:signal_app/chart_api.dart';
import 'package:signal_app/home_screen.dart';
import 'package:signal_app/intro_screen.dart';
import 'package:signal_app/methods_screen.dart';
import 'package:signal_app/privacy_policy.dart';
import 'package:signal_app/session.dart';
import 'package:signal_app/settings_screen.dart';
import 'package:signal_app/shell.dart';
import 'package:signal_app/stock_chart.dart';
import 'package:signal_app/stock_screens.dart';

/// 화면 경로 목록. 이렇게 정한 이유는 docs/adr/0003-app-navigation.md에 있다.
///
/// ```text
/// /login                 로그인·가입
/// /intro                 첫 실행 안내 (가입 뒤 한 번)
/// /home                  내 종목 탭
///   /home/search         검색
///   /home/stock/:symbol  종목 상세 (푸시를 누르면 여기로 바로)
/// /methods               매매법 탭
/// /settings              설정 탭
///   /settings/privacy    내 정보
///   /settings/policy     개인정보 처리방침
/// ```
///
/// 접근 가능 여부는 [redirect] 한 곳에서만 판단하고, 화면마다 로그인 여부를 다시 확인하지 않는다.
GoRouter buildRouter({
  required SessionStore session,
  required AccountApi api,
  ChartApi? chartApi,
  ChartViewBuilder? chartView,
  bool devShell = false,
  String? locale,
  bool? iphone,
  String initialLocation = '/home',
}) {
  return GoRouter(
    initialLocation: initialLocation,
    refreshListenable: session,
    redirect: (context, state) => entryFor(session, state.matchedLocation),
    routes: [
      GoRoute(
        path: '/login',
        builder: (context, state) => AuthScreen(
          api: api,
          locale: locale,
          iphone: iphone,
          onSignedIn: (token, member, {required firstTime}) => session.signIn(token, member, firstTime: firstTime),
          onPreview: devShell ? session.enterPreview : null,
        ),
      ),
      GoRoute(
        path: '/intro',
        builder: (context, state) => IntroScreen(onDone: session.finishIntro),
      ),
      StatefulShellRoute.indexedStack(
        builder: (context, state, shell) => AppShell(shell: shell),
        branches: [
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/home',
                builder: (context, state) => const HomeScreen(),
                routes: [
                  GoRoute(path: 'search', builder: (context, state) => const SearchScreen()),
                  GoRoute(
                    path: 'stock/:symbol',
                    builder: (context, state) =>
                        StockScreen(symbol: state.pathParameters['symbol']!, api: chartApi, chartView: chartView),
                  ),
                ],
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [GoRoute(path: '/methods', builder: (context, state) => const MethodsScreen())],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/settings',
                builder: (context, state) => ListenableBuilder(
                  listenable: session,
                  builder: (context, _) => SettingsScreen(session: session),
                ),
                routes: [
                  GoRoute(
                    path: 'privacy',
                    builder: (context, state) => ListenableBuilder(
                      listenable: session,
                      builder: (context, _) => _privacy(context, session, api),
                    ),
                  ),
                  GoRoute(path: 'policy', builder: (context, state) => const PrivacyPolicy()),
                ],
              ),
            ],
          ),
        ],
      ),
    ],
  );
}

/// 현재 상태에서 [location]에 들어갈 수 있으면 null을, 들어갈 수 없으면 대신 보낼 경로를 돌려준다.
String? entryFor(SessionStore session, String location) {
  if (!session.signedIn) {
    return location == '/login' ? null : '/login';
  }
  if (session.needsIntro) {
    return location == '/intro' ? null : '/intro';
  }
  if (location == '/login' || location == '/intro') {
    return '/home';
  }
  return null;
}

Widget _privacy(BuildContext context, SessionStore session, AccountApi api) {
  final member = session.member;
  if (session.token.isEmpty || member == null) {
    return const NeedsLogin(title: '내 정보');
  }
  return AccountHome(
    api: api,
    token: session.token,
    member: member,
    onMember: session.updateMember,
    onLeave: session.signOut,
    onPolicy: () => context.push('/settings/policy'),
  );
}
