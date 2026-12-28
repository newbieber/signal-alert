// 화면에 보이는 숫자 표기.

// 원화는 소수 없이 "71,200원", 달러는 "$12.34". 음수는 앞에 -.
String formatPrice(double value, String? currency) {
  final negative = value < 0;
  final abs = value.abs();
  if (currency == 'KRW') {
    return '${negative ? '-' : ''}${_grouped(abs.round().toString())}원';
  }
  final fixed = abs.toStringAsFixed(2);
  final dot = fixed.indexOf('.');
  final body = '${_grouped(fixed.substring(0, dot))}${fixed.substring(dot)}';
  return currency == 'USD' ? '${negative ? '-' : ''}\$$body' : '${negative ? '-' : ''}$body';
}

/// 거래량처럼 단위 없는 수: 1,100,295.
String formatCount(int value) => _grouped(value.toString());

/// 앞 값에서 뒤 값으로 몇 % 바뀌었나. 앞 값이 0이면 0.
double changeRatio(double previous, double close) => previous == 0 ? 0 : (close - previous) / previous * 100;

/// 등락률 "+2.13%", "-0.80%".
String formatRatio(double ratio) => '${ratio > 0 ? '+' : ''}${ratio.toStringAsFixed(2)}%';

String _grouped(String digits) {
  final out = StringBuffer();
  for (var i = 0; i < digits.length; i++) {
    if (i > 0 && (digits.length - i) % 3 == 0) out.write(',');
    out.write(digits[i]);
  }
  return out.toString();
}
