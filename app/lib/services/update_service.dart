import 'package:signal_app/domain/app_update.dart';
import 'package:signal_app/ports/store_opener.dart';
import 'package:signal_app/ports/update_gateway.dart';

/// 앱이 켜질 때 업데이트가 필요한지 묻는 유스케이스 (ADR-0036).
///
/// - 서버가 느리거나 실패하면 **막지 않는다**. 서버 장애가 앱 전체를 잠그면 안 된다.
/// - [platform]이 비어 있으면(안드로이드·iOS가 아닌 곳) 묻지 않는다.
class UpdateService {
  UpdateService(
    this._gateway,
    this._store, {
    required this.platform,
    required this.current,
    this.timeout = const Duration(seconds: 3),
  });

  final UpdateGateway _gateway;
  final StoreOpener _store;

  /// `android`, `ios`, 또는 빈 문자열.
  final String platform;

  /// 앱의 지금 버전 (`lib/app/version.dart`).
  final String current;
  final Duration timeout;

  Future<UpdateAdvice> check() async {
    if (platform.isEmpty) return UpdateAdvice.none;
    try {
      return await _gateway.check(platform: platform, current: current).timeout(timeout);
    } catch (error) {
      return UpdateAdvice.none;
    }
  }

  Future<bool> openStore(UpdateAdvice advice) => _store.open(advice.storeUrl);
}
