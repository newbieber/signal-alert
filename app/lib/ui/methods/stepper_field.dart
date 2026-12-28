import 'package:flutter/material.dart';
import 'package:signal_app/domain/method_settings.dart';
import 'package:signal_app/ui/common/colors.dart';
import 'package:signal_app/ui/methods/parameter_text.dart';

/// − 30 + 모양의 숫자 칸. 단추로 한 칸씩 바꾸거나 숫자를 눌러 직접 친다.
///
/// 단추는 선언의 최소·최대 안에서만 움직인다. 직접 친 값은 막지 않고 저장할 때 서버가 확인한다.
class StepperField extends StatelessWidget {
  const StepperField({super.key, required this.parameter, required this.input});

  final ParameterDecl parameter;
  final TextEditingController input;

  /// 범위가 좁은 수치만 단추로 바꾼다. 계좌 크기처럼 큰 수는 한 칸씩 움직이는 뜻이 없다.
  static bool fits(ParameterDecl p) {
    final (low, high) = (p.minimum, p.maximum);
    return p.kind != ParameterKind.choice &&
        p.kind != ParameterKind.toggle &&
        low != null &&
        high != null &&
        high - low <= 1000;
  }

  void _move(int direction) {
    final value = parseInput(parameter, input.text) ?? parameter.defaultValue;
    final step = parameter.kind == ParameterKind.ratio ? 0.001 : 1;
    final next = ((value as num) + step * direction).clamp(parameter.minimum!, parameter.maximum!);
    input.text = inputText(parameter, next);
  }

  @override
  Widget build(BuildContext context) {
    final style = Theme.of(context).textTheme.titleSmall?.copyWith(color: keyTextColor, fontWeight: FontWeight.w700);
    final unit = parameter.kind == ParameterKind.ratio ? '%' : parameter.unit;
    return Container(
      height: 44,
      decoration: BoxDecoration(color: keySoftColor, borderRadius: BorderRadius.circular(12)),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          _button(Icons.remove_rounded, '${parameter.name} 줄이기', () => _move(-1)),
          IntrinsicWidth(
            child: TextField(
              key: ValueKey('field-${parameter.key}'),
              controller: input,
              style: style,
              textAlign: TextAlign.center,
              keyboardType: const TextInputType.numberWithOptions(decimal: true),
              decoration: const InputDecoration(
                filled: false,
                isDense: true,
                contentPadding: EdgeInsets.symmetric(horizontal: 2, vertical: 10),
                constraints: BoxConstraints(minWidth: 28),
                border: InputBorder.none,
                enabledBorder: InputBorder.none,
                focusedBorder: InputBorder.none,
              ),
            ),
          ),
          if (unit.isNotEmpty) Text(unit, style: style),
          _button(Icons.add_rounded, '${parameter.name} 늘리기', () => _move(1)),
        ],
      ),
    );
  }

  Widget _button(IconData icon, String label, VoidCallback onPressed) =>
      IconButton(tooltip: label, iconSize: 20, color: keyTextColor, onPressed: onPressed, icon: Icon(icon));
}
