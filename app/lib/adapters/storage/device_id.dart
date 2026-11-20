import 'dart:math';

import 'package:shared_preferences/shared_preferences.dart';
import 'package:signal_app/ports/device_id_store.dart';

/// 이 기기의 임의 ID (ADR-0025). 앱이 처음 실행될 때 만들어 기기에만 저장한다.
///
/// 로그인하지 않은 사람이 종목 상세를 열 때 "같은 사람의 반복"을 거르는 데만 쓴다. 서버는 해시로만 잠깐(이틀) 들고 있고
/// DB에는 남기지 않는다. 하드웨어 번호나 광고 ID가 아니라 앱이 만든 값이라, 앱을 지웠다 깔면 새로 만들어진다.
/// 모양은 소문자 16진수 32자다. 서버는 다른 모양을 세지 않는다.
class DeviceId implements DeviceIdStore {
  static const _key = 'signal.device_id';
  static String? _cached;

  @override
  Future<String> load() async {
    final cached = _cached;
    if (cached != null) return cached;
    final prefs = await SharedPreferences.getInstance();
    var id = prefs.getString(_key);
    if (id == null || !RegExp(r'^[0-9a-f]{32}$').hasMatch(id)) {
      id = generate(Random.secure());
      await prefs.setString(_key, id);
    }
    return _cached = id;
  }

  /// 16바이트 난수를 16진수 32자로.
  static String generate(Random random) =>
      List.generate(16, (_) => random.nextInt(256).toRadixString(16).padLeft(2, '0')).join();

  /// 테스트에서 저장해 둔 값을 잊게 한다.
  static void forgetForTest() => _cached = null;
}
