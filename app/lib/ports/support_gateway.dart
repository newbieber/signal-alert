import 'package:signal_app/domain/support.dart';

/// 공지와 도움말을 서버에서 받는다. 구현체는 adapters/http/support_api.dart. 실패하면 SupportException.
abstract interface class SupportGateway {
  Future<List<Notice>> notices();

  Future<SupportInfo> info();
}
