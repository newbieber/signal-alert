import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:signal_app/account_api.dart';
import 'package:signal_app/account_home.dart';
import 'package:signal_app/auth_screen.dart';
import 'package:signal_app/chart_api.dart';
import 'package:signal_app/device.dart';
import 'package:signal_app/home_screen.dart';
import 'package:signal_app/intro_screen.dart';
import 'package:signal_app/methods_screen.dart';
import 'package:signal_app/privacy_policy.dart';
import 'package:signal_app/search_api.dart';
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
/// 접근 가능 여부는 [entryFor] 한 곳에서만 판단하고, 화면마다 로그인 여부를 다시 확인하지 않는다.
/// 로그인하지 않아도 둘러보기 화면(홈·검색·종목 상세·매매법·설정·처리방침)은 들어가고,
/// [loginRequired]에 있는 기능 화면만 로그인으로 보낸다 (docs/adr/0026-browse-without-login.md).
GoRouter buildRouter({
  required SessionStore session,
  required AccountApi api,
  ChartApi? chartApi,
  ChartViewBuilder? chartView,
  SearchApi? searchApi,
  bool devShell = false,
  String? locale,
  bool? iphone,
  String initialLocation = '/home',
}) {
  // 차트 요청에 로그인 토큰(있으면)과 기기 ID를 붙인다. 서버가 조회 수를 셀 때 같은 사람의 반복을 거른다 (ADR-0025).
  final charts =
      chartApi ??
      ChartApi(
        headers: () async => {
          if (session.token.isNotEmpty) 'Authorization': 'Bearer ${session.token}',
          'X-Device-Id': await DeviceId.load(),
        },
      );
  return GoRouter(
    initialLocation: initialLocation,
    refreshListenable: session,
    redirect: (context, state) => entryFor(session, state.uri),
    routes: [
      GoRoute(
        path: '/login',
        builder: (context, state) => AuthScreen(
          api: api,
          locale: locale,
          iphone: iphone,
          onSignedIn: (token, member, {required firstTime}) => session.signIn(token, member, firstTime: firstTime),
          onPreview: devShell ? session.enterPreview : null,
          // 로그인은 둘러보다가 들어오는 화면이라 닫으면 가려던 곳(없으면 홈)으로 돌아간다.
          onClose: () => context.go(safeFrom(state.uri.queryParameters['from']) ?? '/home'),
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
                builder: (context, state) => ListenableBuilder(
                  listenable: session,
                  builder: (context, _) => HomeScreen(session: session),
                ),
                routes: [
                  GoRoute(
                    path: 'search',
                    builder: (context, state) => SearchScreen(api: searchApi),
                  ),
                  GoRoute(
                    path: 'stock/:symbol',
                    builder: (context, state) =>
                        StockScreen(symbol: state.pathParameters['symbol']!, api: charts, chartView: chartView),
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

/// 로그인해야 들어가는 기능 화면 (ADR-0026). 4단계 내 수치 저장·5단계 알림 설정 화면이 생기면 여기에 더한다.
const loginRequired = ['/settings/privacy'];

bool requiresLogin(String path) => loginRequired.any((p) => path == p || path.startsWith('$p/'));

/// 로그인·안내 뒤 돌아갈 곳. 앱 안의 경로만 받는다 (`//다른곳`, 로그인·안내 자체는 받지 않는다).
String? safeFrom(String? from) {
  if (from == null || !from.startsWith('/') || from.startsWith('//')) return null;
  if (from.startsWith('/login') || from.startsWith('/intro')) return null;
  return from;
}

String _withFrom(String path, String? from) =>
    from == null ? path : Uri(path: path, queryParameters: {'from': from}).toString();

/// 현재 상태에서 [uri]에 들어갈 수 있으면 null을, 들어갈 수 없으면 대신 보낼 경로를 돌려준다.
String? entryFor(SessionStore session, Uri uri) {
  final path = uri.path;
  final from = safeFrom(uri.queryParameters['from']);
  if (!session.signedIn) {
    if (requiresLogin(path)) return _withFrom('/login', uri.toString());
    if (path == '/intro') return '/home';
    return null;
  }
  if (session.needsIntro) {
    if (path == '/intro') return null;
    return _withFrom('/intro', path == '/login' ? from : safeFrom(uri.toString()));
  }
  if (path == '/login' || path == '/intro') return from ?? '/home';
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
