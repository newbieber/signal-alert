import 'package:signal_app/domain/app_update.dart';

/// 업데이트 판정을 서버에 묻는다 (`GET /v1/app-versions/{platform}`). 구현체는 adapters/http/update_api.dart.
abstract interface class UpdateGateway {
  /// [platform]은 `android` 또는 `ios`, [current]는 앱의 지금 버전. 실패하면 UpdateCheckException.
  Future<UpdateAdvice> check({required String platform, required String current});
}
