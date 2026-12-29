import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:signal_app/services/account_service.dart';
import 'package:signal_app/services/chart_service.dart';
import 'package:signal_app/services/search_service.dart';
import 'package:signal_app/services/settings_service.dart';
import 'package:signal_app/services/support_service.dart';
import 'package:signal_app/services/session.dart';
import 'package:signal_app/ui/auth/auth_screen.dart';
import 'package:signal_app/ui/auth/intro_screen.dart';
import 'package:signal_app/ui/common/notice.dart';
import 'package:signal_app/ui/common/shell.dart';
import 'package:signal_app/ui/home/home_screen.dart';
import 'package:signal_app/ui/methods/methods_screen.dart';
import 'package:signal_app/ui/methods/setting_screen.dart';
import 'package:signal_app/ui/settings/account_home.dart';
import 'package:signal_app/ui/settings/privacy_policy.dart';
import 'package:signal_app/ui/settings/settings_screen.dart';
import 'package:signal_app/ui/settings/terms_screen.dart';
import 'package:signal_app/ui/stock/chart_view.dart';
import 'package:signal_app/ui/stock/search_screen.dart';
import 'package:signal_app/ui/stock/stock_screen.dart';
import 'package:signal_app/ui/stock/web_chart.dart';
import 'package:signal_app/ui/support/support_screen.dart';
import 'package:signal_app/ui/watch/watch_screen.dart';

/// 화면 경로 목록. 이렇게 정한 이유는 docs/adr/0003-app-navigation.md에 있다.
///
/// ```text
/// /login                 로그인·가입
/// /intro                 첫 실행 안내 (가입 뒤 한 번)
/// /home                  홈 탭 (검색, 최근 본 종목)
///   /home/search         검색
///   /home/stock/:symbol  종목 상세 (푸시를 누르면 여기로 바로)
/// /watch                 관심 탭 (담은 종목, 5단계에서 채운다)
/// /methods               매매법 탭 (대표 매매법과 기본 수치)
///   /methods/:scope      내 수치 (로그인 필요)
/// /settings              내 정보 탭
///   /settings/privacy    계정 관리
///   /settings/policy     개인정보 처리방침
///   /settings/terms      이용약관
///   /settings/support    공지와 도움말 (공지, 자주 묻는 질문, 문의)
/// ```
///
/// 접근 가능 여부는 [entryFor] 한 곳에서만 판단하고, 화면마다 로그인 여부를 다시 확인하지 않는다.
/// 로그인하지 않아도 둘러보기 화면(홈·검색·종목 상세·관심·매매법·내 정보·처리방침)은 들어가고,
/// [loginRequired]에 있는 기능 화면만 로그인으로 보낸다 (docs/adr/0026-browse-without-login.md).
GoRouter buildRouter({
  required SessionStore session,
  required AccountService accounts,
  required ChartService charts,
  required SearchService searches,
  required SettingsService settings,
  required SupportService supports,
  ChartViewBuilder? chartView,
  bool devShell = false,
  String? locale,
  bool? iphone,
  String initialLocation = '/home',
}) {
  return GoRouter(
    initialLocation: initialLocation,
    refreshListenable: session,
    redirect: (context, state) => entryFor(session, state.uri),
    routes: [
      GoRoute(
        path: '/login',
        builder: (context, state) => AuthScreen(
          accounts: accounts,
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
                builder: (context, state) => HomeScreen(searches: searches, charts: charts),
                routes: [
                  GoRoute(
                    path: 'search',
                    builder: (context, state) => SearchScreen(searches: searches),
                  ),
                  GoRoute(
                    path: 'stock/:symbol',
                    builder: (context, state) => StockScreen(
                      symbol: state.pathParameters['symbol']!,
                      charts: charts,
                      searches: searches,
                      chartView: chartView ?? webChartView,
                    ),
                  ),
                ],
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/watch',
                builder: (context, state) => ListenableBuilder(
                  listenable: session,
                  builder: (context, _) => WatchScreen(session: session),
                ),
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/methods',
                builder: (context, state) => MethodsScreen(settings: settings),
                routes: [
                  GoRoute(
                    path: ':scope',
                    builder: (context, state) =>
                        SettingScreen(scopeKey: state.pathParameters['scope']!, settings: settings),
                  ),
                ],
              ),
            ],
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
                      builder: (context, _) => _privacy(context, session, accounts),
                    ),
                  ),
                  GoRoute(path: 'policy', builder: (context, state) => const PrivacyPolicy()),
                  GoRoute(
                    path: 'terms',
                    builder: (context, state) => TermsScreen(accounts: accounts),
                  ),
                  GoRoute(
                    path: 'support',
                    builder: (context, state) => SupportScreen(supports: supports),
                  ),
                ],
              ),
            ],
          ),
        ],
      ),
    ],
  );
}

/// 로그인해야 들어가는 기능 화면 (ADR-0026). 그 경로와 그 아래가 모두 해당한다.
const loginRequired = ['/settings/privacy'];

/// 그 아래 경로만 로그인이 필요한 곳. `/methods`(둘러보기)는 열리고 `/methods/fujimoto`(내 수치)는 로그인한다.
const loginRequiredBelow = ['/methods'];

bool requiresLogin(String path) =>
    loginRequired.any((p) => path == p || path.startsWith('$p/')) ||
    loginRequiredBelow.any((p) => path.startsWith('$p/'));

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

Widget _privacy(BuildContext context, SessionStore session, AccountService accounts) {
  final member = session.member;
  if (session.token.isEmpty || member == null) {
    return const NeedsLogin(title: '계정 관리');
  }
  return AccountHome(
    accounts: accounts,
    token: session.token,
    member: member,
    onMember: session.updateMember,
    onLeave: session.signOut,
    onPolicy: () => context.push('/settings/policy'),
    onSetting: (scope) => context.go('/methods/${Uri.encodeComponent(scope)}'),
  );
}
