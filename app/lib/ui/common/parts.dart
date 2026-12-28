import 'package:flutter/material.dart';
import 'package:signal_app/domain/stock.dart';
import 'package:signal_app/ui/common/colors.dart';

/// 옅은 바탕의 둥근 칸. 그림자나 테두리 없이 바탕색으로 나눈다. [onTap]이 있으면 칸 전체가 눌린다.
class FillCard extends StatelessWidget {
  const FillCard({super.key, required this.child, this.onTap, this.padding = const EdgeInsets.all(20)});

  final Widget child;
  final VoidCallback? onTap;
  final EdgeInsets padding;

  @override
  Widget build(BuildContext context) {
    return Material(
      color: fillColor,
      borderRadius: BorderRadius.circular(20),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onTap,
        child: Padding(padding: padding, child: child),
      ),
    );
  }
}

/// 왼쪽에 이름, 오른쪽에 값.
class ValueRow extends StatelessWidget {
  const ValueRow({super.key, required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Expanded(
            child: Text(label, style: text.bodyMedium?.copyWith(color: ink2Color)),
          ),
          const SizedBox(width: 12),
          Text(value, style: text.bodyMedium?.copyWith(fontWeight: FontWeight.w600)),
        ],
      ),
    );
  }
}

/// 로고 대신 종목 이름의 첫 글자. 같은 종목은 늘 같은 색이다.
class StockAvatar extends StatelessWidget {
  const StockAvatar({super.key, required this.stock});

  final FoundStock stock;

  @override
  Widget build(BuildContext context) {
    final sum = stock.symbol.codeUnits.fold(0, (a, b) => a + b);
    return ExcludeSemantics(
      child: Container(
        width: 40,
        height: 40,
        alignment: Alignment.center,
        decoration: BoxDecoration(
          color: stock.isListed ? avatarColors[sum % avatarColors.length] : mutedColor,
          borderRadius: BorderRadius.circular(14),
        ),
        child: Text(
          stock.name.isEmpty ? '' : stock.name.characters.first,
          style: Theme.of(context).textTheme.titleSmall?.copyWith(color: paperColor),
        ),
      ),
    );
  }
}

/// `KR` → 한국, `US` → 미국.
String marketName(String market) => market == 'KR' ? '한국' : '미국';

/// 검색 결과 한 줄. 상장 폐지는 글자색과 글자로 함께 알린다. 색만으로 나누지 않는다.
class StockRow extends StatelessWidget {
  const StockRow({super.key, required this.stock, required this.onTap});

  final FoundStock stock;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final color = stock.isListed ? null : ink2Color;
    return ListTile(
      leading: StockAvatar(stock: stock),
      title: Text(stock.name, style: TextStyle(color: color)),
      subtitle: Text(
        '${stock.symbol} · ${marketName(stock.market)}${stock.isListed ? '' : ' · 상장 폐지'}',
        style: TextStyle(color: color),
      ),
      onTap: onTap,
    );
  }
}

/// 여럿 중 하나를 고르는 가로 칸 (3개월 · 1년 · 5년).
class ChoiceBar<T> extends StatelessWidget {
  const ChoiceBar({super.key, required this.choices, required this.selected, required this.onSelected});

  final Map<T, String> choices;
  final T selected;
  final ValueChanged<T> onSelected;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme.bodyMedium;
    return Container(
      padding: const EdgeInsets.all(4),
      decoration: BoxDecoration(color: fillColor, borderRadius: BorderRadius.circular(14)),
      child: Row(
        children: [
          for (final MapEntry(key: value, value: label) in choices.entries)
            Expanded(
              child: Semantics(
                button: true,
                selected: value == selected,
                child: Material(
                  color: value == selected ? paperColor : Colors.transparent,
                  borderRadius: BorderRadius.circular(11),
                  clipBehavior: Clip.antiAlias,
                  child: InkWell(
                    onTap: () => onSelected(value),
                    child: Container(
                      height: 40,
                      alignment: Alignment.center,
                      child: Text(
                        label,
                        style: text?.copyWith(
                          fontWeight: FontWeight.w600,
                          color: value == selected ? inkColor : ink2Color,
                        ),
                      ),
                    ),
                  ),
                ),
              ),
            ),
        ],
      ),
    );
  }
}

/// 최근 종가를 이은 작은 선. 모양만 보이고 값은 옆의 글자가 말한다.
class Sparkline extends StatelessWidget {
  const Sparkline({super.key, required this.values, required this.color});

  final List<double> values;
  final Color color;

  @override
  Widget build(BuildContext context) => ExcludeSemantics(
    child: CustomPaint(size: const Size(56, 28), painter: _SparkPainter(values, color)),
  );
}

class _SparkPainter extends CustomPainter {
  _SparkPainter(this.values, this.color);

  final List<double> values;
  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    if (values.length < 2) return;
    final low = values.reduce((a, b) => a < b ? a : b);
    final high = values.reduce((a, b) => a > b ? a : b);
    final path = Path();
    for (final (i, value) in values.indexed) {
      final x = size.width * i / (values.length - 1);
      final y = high == low ? size.height / 2 : 2 + (size.height - 4) * (high - value) / (high - low);
      i == 0 ? path.moveTo(x, y) : path.lineTo(x, y);
    }
    canvas.drawPath(
      path,
      Paint()
        ..color = color
        ..style = PaintingStyle.stroke
        ..strokeWidth = 1.8
        ..strokeJoin = StrokeJoin.round
        ..strokeCap = StrokeCap.round,
    );
  }

  @override
  bool shouldRepaint(_SparkPainter old) => old.values != values || old.color != color;
}
