/// 스토어의 앱 화면을 연다. 구현체는 adapters/platform/store_launcher.dart.
abstract interface class StoreOpener {
  /// 열었으면 true. 주소가 틀렸거나 열 앱이 없으면 false.
  Future<bool> open(String url);
}
