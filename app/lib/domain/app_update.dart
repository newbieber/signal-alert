/// 서버가 정해 준 업데이트 판정 (ADR-0036). 앱은 버전을 직접 비교하지 않고 이 값만 따른다.
enum UpdateKind {
  /// 최소 지원 버전보다 낮다. 업데이트 안내만 보이고 앱을 쓸 수 없다.
  required,

  /// 쓸 수는 있지만 더 새 버전이 있다. 닫을 수 있는 안내를 보인다.
  recommended,

  none,
}

class UpdateAdvice {
  const UpdateAdvice(this.kind, {this.storeUrl = ''});

  static const none = UpdateAdvice(UpdateKind.none);

  final UpdateKind kind;

  /// 스토어의 앱 주소. 비어 있으면 [업데이트] 버튼 없이 안내만 보인다.
  final String storeUrl;
}

class UpdateCheckException implements Exception {
  const UpdateCheckException(this.message);

  final String message;
}
