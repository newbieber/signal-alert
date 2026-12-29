import 'dart:io';

import 'package:flutter_test/flutter_test.dart';

/// 계층마다 import해도 되는 것 (허용 목록, ADR-0027). 서버의 test_services_import_only_allowed_modules와 같은 방식이다.
///
/// 금지 목록이 아니라 허용 목록이라, 새 패키지나 새 폴더가 생겨도 규칙에 없으면 실패한다.
/// 의존 방향: ui → services → ports → domain, adapters → ports·domain. 구현체를 고르는 곳은 app 하나뿐이다.
const allowed = <String, List<String>>{
  // 순수 Dart. Flutter·http·저장소를 모른다.
  'domain': ['dart:', 'package:signal_app/domain/'],
  'ports': ['dart:', 'package:signal_app/domain/'],
  // 세션(로그인 상태)이 ChangeNotifier라 foundation만 허용한다. 화면 위젯(material)은 모른다.
  'services': [
    'dart:',
    'package:flutter/foundation.dart',
    'package:signal_app/domain/',
    'package:signal_app/ports/',
    'package:signal_app/services/',
  ],
  'adapters': [
    'dart:',
    'package:http/',
    'package:shared_preferences/',
    'package:url_launcher/',
    'package:signal_app/domain/',
    'package:signal_app/ports/',
    'package:signal_app/adapters/',
  ],
  // 화면은 서비스와 도메인만 안다. 서버를 부르는 구현체(adapters)도, 포트도 직접 모른다.
  'ui': [
    'dart:',
    'package:flutter/',
    'package:go_router/',
    'package:webview_flutter/',
    'package:signal_app/domain/',
    'package:signal_app/services/',
    'package:signal_app/ui/',
  ],
};

Iterable<(String, String)> _imports(Directory dir) sync* {
  for (final file in dir.listSync(recursive: true).whereType<File>().where((f) => f.path.endsWith('.dart'))) {
    for (final match in RegExp(r"^(?:import|export) '([^']+)'", multiLine: true).allMatches(file.readAsStringSync())) {
      yield (file.path, match.group(1)!);
    }
  }
}

void main() {
  for (final MapEntry(key: layer, value: prefixes) in allowed.entries) {
    test('$layer는 허용한 것만 import한다', () {
      final found = [
        for (final (path, target) in _imports(Directory('lib/$layer')))
          if (!prefixes.any(target.startsWith)) '$path → $target',
      ];
      expect(found, isEmpty, reason: '$layer가 허용 목록 밖을 import한다');
    });
  }

  test('lib 바로 아래에는 main.dart만 있고, 모든 파일이 정해진 계층 폴더에 있다', () {
    final top = Directory('lib').listSync().map((e) => e.uri.pathSegments.where((s) => s.isNotEmpty).last).toSet();
    expect(top, {'main.dart', 'app', ...allowed.keys});
  });
}
