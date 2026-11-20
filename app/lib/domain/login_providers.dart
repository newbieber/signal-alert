const providers = <String, List<String>>{
  'KR': ['google', 'apple', 'kakao', 'naver'],
  'JP': ['google', 'apple', 'line', 'yahoo_japan'],
  'TW': ['google', 'apple', 'line'],
  'TH': ['google', 'apple', 'line'],
  'CN': ['wechat', 'apple'],
};

const defaultProviders = ['google', 'apple'];

const labels = <String, String>{
  'google': '구글',
  'apple': '애플',
  'kakao': '카카오',
  'naver': '네이버',
  'line': '라인',
  'yahoo_japan': '야후재팬',
  'wechat': '위챗',
};

String regionFromLocale(String locale) {
  final text = locale.trim().replaceAll('_', '-');
  if (text.isEmpty) {
    return '';
  }
  final parts = text.split('-').where((part) => part.isNotEmpty).toList();
  final last = parts.isEmpty ? '' : parts.last;
  final regionCode = RegExp(r'^[A-Za-z]{2}$').hasMatch(last);
  if (parts.length >= 2 && regionCode) {
    return last.toUpperCase();
  }
  if (parts.length == 1 && regionCode) {
    return last.toUpperCase();
  }
  return '';
}

List<String> loginProviders(String locale, {bool iphone = false}) {
  final region = regionFromLocale(locale);
  final chosen = List<String>.from(providers[region] ?? defaultProviders);
  if (iphone && !chosen.contains('apple')) {
    chosen.add('apple');
  }
  return chosen;
}

String _particle(String name) {
  final last = name.isEmpty ? '' : name.substring(name.length - 1);
  if (last.isEmpty) {
    return '로';
  }
  final code = last.codeUnitAt(0);
  if (code < 0xAC00 || code > 0xD7A3) {
    return '로';
  }
  final batchim = (code - 0xAC00) % 28;
  if (batchim == 0 || batchim == 8) {
    return '로';
  }
  return '으로';
}

String buttonLabel(String provider, String verb) {
  final name = labels[provider] ?? provider;
  return '$name${_particle(name)} $verb';
}
