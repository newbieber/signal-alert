/// 이 기기의 임의 ID (ADR-0025). 처음 부를 때 만들어 기기에만 둔다. 구현체는 adapters/storage/device_id.dart.
abstract interface class DeviceIdStore {
  /// 소문자 16진수 32자.
  Future<String> load();
}
