import 'package:signal_app/domain/method_settings.dart';

/// 수치를 화면 글로. 비율은 %로, 켜기·끄기는 켬/끔, 선택지는 보이는 이름, 그 밖에는 단위를 붙인다.
String showValue(ParameterDecl p, Object value) {
  switch (p.kind) {
    case ParameterKind.ratio:
      return '${_trim((value as num) * 100)}%';
    case ParameterKind.toggle:
      return value == true ? '켬' : '끔';
    case ParameterKind.choice:
      return p.choices.firstWhere((c) => c.value == value, orElse: () => Choice('$value', '$value')).label;
    case ParameterKind.integer:
    case ParameterKind.number:
      return '${_trim(value as num)}${p.unit}';
  }
}

/// 30.0 → "30", 0.1 → "0.1". 부동소수 오차(0.30000000000000004)는 소수 6자리에서 자른다.
String _trim(num value) {
  final fixed = value.toStringAsFixed(6);
  return fixed.contains('.') ? fixed.replaceFirst(RegExp(r'\.?0+$'), '') : fixed;
}

/// 입력 칸의 글을 값으로. 비율은 %로 친 것을 소수로 바꾼다. 숫자가 아니면 null.
Object? parseInput(ParameterDecl p, String text) {
  final number = num.tryParse(text.trim().replaceAll(',', ''));
  if (number == null) return null;
  switch (p.kind) {
    case ParameterKind.ratio:
      return number / 100;
    case ParameterKind.integer:
      return number == number.roundToDouble() ? number.toInt() : number;
    default:
      return number;
  }
}

/// 입력 칸에 처음 넣을 글 (비율은 % 숫자, 단위는 칸 옆에 따로 보인다).
String inputText(ParameterDecl p, Object value) =>
    p.kind == ParameterKind.ratio ? _trim((value as num) * 100) : _trim(value as num);
