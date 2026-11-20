// 내 수치 (서버 `/v1/methods`, `/v1/me/settings/{scope}`의 모양을 앱 안 이름으로 바꾼 것, ADR-0028). Flutter·http를 모른다.
//
// 기본값과 확인 규칙의 원본은 서버 코드 선언이다. 앱은 받은 선언으로 칸을 그리고, 확인은 서버가 한 문장을 칸 옆에 보인다.

/// 수치의 종류. 비율은 0.08 = 8%로 주고받고 화면에서만 %로 보인다.
enum ParameterKind { integer, number, ratio, choice, toggle }

class Choice {
  const Choice(this.value, this.label);

  final String value;
  final String label;
}

class ParameterDecl {
  const ParameterDecl({
    required this.key,
    required this.name,
    required this.kind,
    required this.unit,
    required this.defaultValue,
    this.minimum,
    this.maximum,
    this.choices = const [],
  });

  final String key;
  final String name;
  final ParameterKind kind;
  final String unit;

  /// num, String, bool 중 하나.
  final Object defaultValue;
  final double? minimum;
  final double? maximum;
  final List<Choice> choices;
}

class ConditionDecl {
  const ConditionDecl({required this.key, required this.side, required this.name});

  final String key;

  /// `buy` 또는 `sell`.
  final String side;
  final String name;
}

/// 설정 한 묶음: 대표 매매법 하나 또는 회원 값(account).
class ScopeDecl {
  const ScopeDecl({required this.key, required this.name, required this.parameters, required this.conditions});

  final String key;
  final String name;
  final List<ParameterDecl> parameters;
  final List<ConditionDecl> conditions;
}

class SettingView {
  const SettingView({required this.values, required this.overrides, required this.alerts, required this.updatedAt});

  /// 기본값 위에 바꾼 값을 덮은 최종 수치.
  final Map<String, Object> values;

  /// 바꾼 값만.
  final Map<String, Object> overrides;

  /// 알림 받을 조건 키. null이면 모든 조건.
  final List<String>? alerts;
  final DateTime? updatedAt;
}

/// 수치를 받거나 저장하지 못했다. problems는 칸(키)마다 화면에 보일 문장이다.
class SettingsException implements Exception {
  SettingsException(this.message, {this.problems = const {}, this.status});

  final String message;
  final Map<String, String> problems;
  final int? status;

  @override
  String toString() => message;
}

/// 기본값과 다른 값만 남긴다. 서버도 같은 일을 하지만, 보내는 요청을 작게 하고 뜻을 분명히 하려고 앱도 거른다.
Map<String, Object> changedOnly(List<ParameterDecl> parameters, Map<String, Object> values) {
  final defaults = {for (final p in parameters) p.key: p.defaultValue};
  return {
    for (final entry in values.entries)
      if (!_same(defaults[entry.key], entry.value)) entry.key: entry.value,
  };
}

bool _same(Object? a, Object b) => a is num && b is num ? a.toDouble() == b.toDouble() : a == b;
