import 'package:flutter/material.dart';
import 'package:signal_app/domain/method_settings.dart';
import 'package:signal_app/services/settings_service.dart';
import 'package:signal_app/ui/methods/parameter_text.dart';

/// 내 수치 (plan.md 5번 "내 수치", ADR-0028). 로그인해야 들어오는 기능 화면이다 (ADR-0026, router의 loginRequired).
///
/// - 서버가 준 선언으로 칸을 그리고, 내 설정(없으면 기본값)으로 채운다. 칸 아래에 기본값을 보인다.
/// - 저장하면 기본값과 다른 값만 보낸다. 규칙(범위, 빠른 선 < 느린 선 등)은 서버가 확인하고, 거절 문장을 그 칸 아래에 보인다.
/// - 알림 받을 조건은 매수·매도로 나눠 켜고 끈다. 회원 값(account)에는 알림이 없다.
class SettingScreen extends StatefulWidget {
  const SettingScreen({super.key, required this.scopeKey, required this.settings});

  final String scopeKey;
  final SettingsService settings;

  @override
  State<SettingScreen> createState() => _SettingScreenState();
}

class _SettingScreenState extends State<SettingScreen> {
  ScopeDecl? _scope;
  final Map<String, Object> _values = {};
  final Map<String, TextEditingController> _inputs = {};
  Set<String> _alerts = {};
  Map<String, String> _problems = {};
  String? _error;
  bool _saving = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    for (final input in _inputs.values) {
      input.dispose();
    }
    super.dispose();
  }

  Future<void> _load() async {
    setState(() => _error = null);
    try {
      final scopes = await widget.settings.scopes();
      final scope = scopes.firstWhere(
        (s) => s.key == widget.scopeKey,
        orElse: () => throw SettingsException('설정할 수 없는 매매법입니다.'),
      );
      final view = await widget.settings.read(scope.key);
      if (!mounted) return;
      setState(() {
        _scope = scope;
        _values
          ..clear()
          ..addAll(view.values);
        for (final p in scope.parameters) {
          if (p.kind == ParameterKind.integer || p.kind == ParameterKind.number || p.kind == ParameterKind.ratio) {
            _inputs[p.key] = TextEditingController(text: inputText(p, view.values[p.key] ?? p.defaultValue));
          }
        }
        _alerts = (view.alerts ?? scope.conditions.map((c) => c.key)).toSet();
      });
    } on SettingsException catch (error) {
      if (mounted) setState(() => _error = error.message);
    }
  }

  Future<void> _save() async {
    final scope = _scope!;
    final problems = <String, String>{};
    for (final p in scope.parameters) {
      final input = _inputs[p.key];
      if (input == null) continue;
      final value = parseInput(p, input.text);
      if (value == null) {
        problems[p.key] = '${p.name}에 숫자를 넣어 주세요.';
      } else {
        _values[p.key] = value;
      }
    }
    if (problems.isNotEmpty) {
      setState(() => _problems = problems);
      return;
    }
    setState(() {
      _saving = true;
      _problems = {};
    });
    // 모든 조건을 켰으면 null(모든 조건)로 보낸다. 나중에 매매법에 조건이 더해져도 같이 켜지게.
    final everything = scope.conditions.every((c) => _alerts.contains(c.key));
    final alerts = scope.conditions.isEmpty || everything
        ? null
        : [
            for (final c in scope.conditions)
              if (_alerts.contains(c.key)) c.key,
          ];
    try {
      await widget.settings.save(scope, Map.of(_values), alerts);
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('저장했습니다.')));
    } on SettingsException catch (error) {
      if (!mounted) return;
      setState(() => _problems = error.problems.isEmpty ? {'': error.message} : error.problems);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  void _resetToDefaults() {
    final scope = _scope!;
    setState(() {
      for (final p in scope.parameters) {
        _values[p.key] = p.defaultValue;
        _inputs[p.key]?.text = inputText(p, p.defaultValue);
      }
      _problems = {};
    });
  }

  @override
  Widget build(BuildContext context) {
    final scope = _scope;
    return Scaffold(
      appBar: AppBar(title: Text(scope?.name ?? '내 수치')),
      body: _error != null
          ? Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(_error!),
                  const SizedBox(height: 8),
                  OutlinedButton(onPressed: _load, child: const Text('다시 시도')),
                ],
              ),
            )
          : scope == null
          ? const Center(child: CircularProgressIndicator())
          : ListView(
              padding: const EdgeInsets.all(16),
              children: [
                if (_problems[''] != null)
                  Text(_problems['']!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
                for (final p in scope.parameters) _field(p),
                if (scope.conditions.isNotEmpty) ...[
                  const SizedBox(height: 16),
                  Text('알림 받을 조건', style: Theme.of(context).textTheme.titleMedium),
                  for (final side in const ['buy', 'sell'])
                    for (final c in scope.conditions.where((c) => c.side == side))
                      CheckboxListTile(
                        contentPadding: EdgeInsets.zero,
                        value: _alerts.contains(c.key),
                        title: Text(c.name),
                        subtitle: Text(side == 'buy' ? '매수 쪽' : '매도 쪽'),
                        onChanged: (on) => setState(() => on == true ? _alerts.add(c.key) : _alerts.remove(c.key)),
                      ),
                  if (_problems['alerts'] != null)
                    Text(_problems['alerts']!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
                ],
                const SizedBox(height: 16),
                FilledButton(onPressed: _saving ? null : _save, child: const Text('저장')),
                TextButton(onPressed: _resetToDefaults, child: const Text('기본값으로 되돌리기')),
              ],
            ),
    );
  }

  Widget _field(ParameterDecl p) {
    final problem = _problems[p.key];
    final hint = '기본 ${showValue(p, p.defaultValue)}';
    switch (p.kind) {
      case ParameterKind.toggle:
        return SwitchListTile(
          contentPadding: EdgeInsets.zero,
          title: Text(p.name),
          subtitle: Text(problem ?? hint),
          value: _values[p.key] == true,
          onChanged: (on) => setState(() => _values[p.key] = on),
        );
      case ParameterKind.choice:
        return Padding(
          padding: const EdgeInsets.only(bottom: 12),
          child: DropdownButtonFormField<String>(
            initialValue: '${_values[p.key]}',
            decoration: InputDecoration(labelText: p.name, helperText: hint, errorText: problem),
            items: [for (final c in p.choices) DropdownMenuItem(value: c.value, child: Text(c.label))],
            onChanged: (value) => setState(() => _values[p.key] = value!),
          ),
        );
      case ParameterKind.integer:
      case ParameterKind.number:
      case ParameterKind.ratio:
        return Padding(
          padding: const EdgeInsets.only(bottom: 12),
          child: TextField(
            key: ValueKey('field-${p.key}'),
            controller: _inputs[p.key],
            keyboardType: const TextInputType.numberWithOptions(decimal: true),
            decoration: InputDecoration(
              labelText: p.name,
              suffixText: p.kind == ParameterKind.ratio ? '%' : p.unit,
              helperText: hint,
              errorText: problem,
            ),
          ),
        );
    }
  }
}
