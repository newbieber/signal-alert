import 'package:signal_app/domain/method_settings.dart';

/// 표의 한 줄. "종합 매수 창(일), RSI → MACD → 일목이 이 안에"는 이름과 설명으로 나눈다.
typedef ParameterLine = ({String label, String? note, ParameterDecl parameter});
typedef ParameterGroup = ({String? title, List<ParameterLine> lines});

/// 이름의 첫 낱말(RSI, MACD, 일목)이 같은 수치끼리 묶는다. 하나뿐이면 제목 없이 이름을 다 보인다.
/// 매매법마다 지표가 달라서 이름을 앱에 적어 두지 않고 서버가 준 선언에서 나눈다.
List<ParameterGroup> groupParameters(Iterable<ParameterDecl> parameters) {
  final byWord = <String, List<ParameterDecl>>{};
  for (final p in parameters) {
    byWord.putIfAbsent(p.name.split(' ').first, () => []).add(p);
  }
  final groups = <ParameterGroup>[];
  for (final MapEntry(key: word, value: items) in byWord.entries) {
    final title = items.length > 1 && items.every((p) => p.name.length > word.length + 1) ? word : null;
    final lines = [for (final p in items) _line(p, title == null ? p.name : p.name.substring(word.length + 1))];
    if (title == null && groups.isNotEmpty && groups.last.title == null) {
      groups.last.lines.addAll(lines);
    } else {
      groups.add((title: title, lines: lines));
    }
  }
  return groups;
}

ParameterLine _line(ParameterDecl p, String name) {
  final comma = name.indexOf(', ');
  return comma < 0
      ? (label: name, note: null, parameter: p)
      : (label: name.substring(0, comma), note: name.substring(comma + 2), parameter: p);
}

/// 조건을 정하는 수치의 이름 "RSI 매수, 이 값 이하"를 문장 "RSI 값이 ( ) 이하일 때"의 앞뒤로 나눈다.
/// 이 모양이 아니면 null이고, 화면은 이름을 그대로 보인다.
({String before, String after})? sentenceOf(ParameterDecl p) {
  final match = RegExp(r'^(.+?)(?: 매[수도])?, 이 값 (이하|이상|미만|초과)$').firstMatch(p.name);
  return match == null ? null : (before: '${match.group(1)} 값이', after: '${match.group(2)}일 때');
}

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
      return '${_grouped(_trim(value as num))}${p.unit}';
  }
}

/// 30.0 → "30", 0.1 → "0.1". 부동소수 오차(0.30000000000000004)는 소수 6자리에서 자른다.
String _trim(num value) {
  final fixed = value.toStringAsFixed(6);
  return fixed.contains('.') ? fixed.replaceFirst(RegExp(r'\.?0+$'), '') : fixed;
}

/// 정수 자리에 세 자리마다 쉼표: 30000000 → "30,000,000".
String _grouped(String number) => number.replaceFirstMapped(
  RegExp(r'^\d+'),
  (m) => m[0]!.replaceAllMapped(RegExp(r'(\d)(?=(\d{3})+$)'), (d) => '${d[1]},'),
);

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
