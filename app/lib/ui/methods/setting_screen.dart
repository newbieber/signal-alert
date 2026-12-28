import 'package:flutter/material.dart';
import 'package:signal_app/domain/method_settings.dart';
import 'package:signal_app/services/settings_service.dart';
import 'package:signal_app/ui/common/colors.dart';
import 'package:signal_app/ui/common/mark.dart';
import 'package:signal_app/ui/common/theme.dart';
import 'package:signal_app/ui/methods/parameter_text.dart';
import 'package:signal_app/ui/methods/stepper_field.dart';

/// 내 수치 (plan.md 5번 "내 수치", ADR-0028). 로그인해야 들어오는 기능 화면이다 (ADR-0026, router의 loginRequired).
///
/// - 서버가 준 선언으로 칸을 그리고, 내 설정(없으면 기본값)으로 채운다. 칸 아래에 기본값을 보인다.
/// - 조건은 "RSI 값이 30 이하일 때"처럼 문장으로 보이고 그 안의 숫자를 바꾼다. 조건과 수치는 같은 키로 잇는다.
/// - 조건에 이어지지 않는 수치(지표를 계산하는 기간 등)는 "계산 기준"에 접어 둔다. 거절당하면 저절로 펼친다.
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
  bool _detailsOpen = false;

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
      _show(problems);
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
      _show(error.problems.isEmpty ? {'': error.message} : error.problems);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  /// 거절 문장을 칸 옆에 보인다. 접어 둔 칸의 문장이면 펼친다.
  void _show(Map<String, String> problems) {
    setState(() {
      _problems = problems;
      if (_details(_scope!).any((p) => problems.containsKey(p.key))) _detailsOpen = true;
    });
  }

  /// 조건에 이어지지 않는 수치.
  Iterable<ParameterDecl> _details(ScopeDecl scope) =>
      scope.parameters.where((p) => scope.conditions.every((c) => c.key != p.key));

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
      appBar: AppBar(
        actionsPadding: const EdgeInsets.only(right: 8),
        actions: [
          if (scope != null && _error == null) TextButton(onPressed: _resetToDefaults, child: const Text('기본값으로 되돌리기')),
        ],
      ),
      body: _error != null
          ? Padding(
              padding: const EdgeInsets.all(20),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(_error!),
                  const SizedBox(height: 12),
                  OutlinedButton(onPressed: _load, child: const Text('다시 시도')),
                ],
              ),
            )
          : scope == null
          ? const Center(child: MarkLoading())
          // 저장 단추는 늘 아래에 보인다. 키보드가 올라오면 body와 함께 밀려 올라간다.
          : Column(
              children: [
                Expanded(
                  child: ListView(
                    padding: const EdgeInsets.fromLTRB(20, 0, 20, 24),
                    children: scope.conditions.isEmpty ? _accountForm(scope) : _methodForm(scope),
                  ),
                ),
                Padding(
                  padding: const EdgeInsets.fromLTRB(20, 8, 20, 16),
                  child: SizedBox(
                    width: double.infinity,
                    child: FilledButton(onPressed: _saving ? null : _save, child: const Text('저장')),
                  ),
                ),
              ],
            ),
    );
  }

  List<Widget> _head(String title, String note) {
    final text = Theme.of(context).textTheme;
    return [
      Text(title, style: text.headlineMedium),
      const SizedBox(height: 6),
      Text(note, style: text.bodyMedium?.copyWith(color: ink2Color)),
      if (_problems[''] != null) ...[const SizedBox(height: 12), Text(_problems['']!, style: problemStyle)],
      const SizedBox(height: 12),
    ];
  }

  /// 회원 값(계좌 크기, 거래당 위험). 조건이 없어 칸만 차례로 둔다.
  List<Widget> _accountForm(ScopeDecl scope) => [
    ..._head(scope.name, '한 번에 살 수량을 계산할 때만 씁니다. 비워 두려면 0으로 둡니다.'),
    for (final p in scope.parameters) _field(p, p.name),
  ];

  List<Widget> _methodForm(ScopeDecl scope) {
    final text = Theme.of(context).textTheme;
    final details = _details(scope).toList();
    return [
      ..._head('어떤 때 알려 드릴까요?', '${scope.name} · 알림은 준비하고 있습니다. 고른 조건은 저장해 둡니다.'),
      for (final (side, title) in const [('buy', '매수 조건'), ('sell', '매도 조건')])
        if (scope.conditions.any((c) => c.side == side)) ...[
          const SizedBox(height: 16),
          Text(title, style: text.titleMedium),
          for (final c in scope.conditions.where((c) => c.side == side)) _condition(scope, c),
        ],
      if (_problems['alerts'] != null) Text(_problems['alerts']!, style: problemStyle),
      if (details.isNotEmpty) ...[
        const SizedBox(height: 16),
        const Divider(),
        ListTile(
          contentPadding: EdgeInsets.zero,
          title: Text('계산 기준', style: text.titleMedium),
          subtitle: Text('지표를 계산하는 기간 등 ${details.length}개'),
          trailing: Icon(_detailsOpen ? Icons.expand_less_rounded : Icons.expand_more_rounded),
          onTap: () => setState(() => _detailsOpen = !_detailsOpen),
        ),
        if (_detailsOpen)
          for (final group in groupParameters(details)) ...[
            const SizedBox(height: 8),
            if (group.title != null) Text(group.title!, style: text.titleSmall),
            for (final line in group.lines) _field(line.parameter, line.label, note: line.note),
          ],
      ],
    ];
  }

  /// 조건 한 칸: 이름과 켜고 끄기, 그 아래 숫자를 바꾸는 문장.
  Widget _condition(ScopeDecl scope, ConditionDecl c) {
    final parameter = scope.parameters.where((p) => p.key == c.key).firstOrNull;
    final sentence = parameter == null || !StepperField.fits(parameter) ? null : sentenceOf(parameter);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        SwitchListTile(
          contentPadding: EdgeInsets.zero,
          title: Text(c.name),
          value: _alerts.contains(c.key),
          onChanged: (on) => setState(() => on ? _alerts.add(c.key) : _alerts.remove(c.key)),
        ),
        if (sentence != null) ...[
          Wrap(
            crossAxisAlignment: WrapCrossAlignment.center,
            spacing: 8,
            runSpacing: 4,
            children: [
              Text(sentence.before),
              StepperField(parameter: parameter!, input: _inputs[parameter.key]!),
              Text(sentence.after),
            ],
          ),
          _hint(parameter),
        ] else if (parameter != null)
          _field(parameter, parameter.name),
      ],
    );
  }

  /// 칸 아래 한 줄. 거절당했으면 그 문장, 아니면 기본값.
  Widget _hint(ParameterDecl p) {
    final problem = _problems[p.key];
    return Padding(
      padding: const EdgeInsets.only(top: 4, bottom: 8),
      child: Text(
        problem ?? '기본 ${showValue(p, p.defaultValue)}',
        style: problem == null ? Theme.of(context).textTheme.bodySmall : problemStyle,
      ),
    );
  }

  Widget _field(ParameterDecl p, String label, {String? note}) {
    final text = Theme.of(context).textTheme;
    if (StepperField.fits(p)) {
      return Padding(
        padding: const EdgeInsets.only(top: 12),
        child: Row(
          children: [
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(label),
                  if (note != null) Text(note, style: text.bodySmall),
                  _hint(p),
                ],
              ),
            ),
            const SizedBox(width: 12),
            StepperField(parameter: p, input: _inputs[p.key]!),
          ],
        ),
      );
    }
    final problem = _problems[p.key];
    final hint = '기본 ${showValue(p, p.defaultValue)}';
    switch (p.kind) {
      case ParameterKind.toggle:
        return SwitchListTile(
          contentPadding: EdgeInsets.zero,
          title: Text(label),
          subtitle: Text(problem ?? hint, style: problem == null ? null : problemStyle),
          value: _values[p.key] == true,
          onChanged: (on) => setState(() => _values[p.key] = on),
        );
      case ParameterKind.choice:
        return Padding(
          padding: const EdgeInsets.only(top: 16),
          child: DropdownButtonFormField<String>(
            initialValue: '${_values[p.key]}',
            decoration: InputDecoration(labelText: label, helperText: hint, errorText: problem),
            items: [for (final c in p.choices) DropdownMenuItem(value: c.value, child: Text(c.label))],
            onChanged: (value) => setState(() => _values[p.key] = value!),
          ),
        );
      case ParameterKind.integer:
      case ParameterKind.number:
      case ParameterKind.ratio:
        return Padding(
          padding: const EdgeInsets.only(top: 16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(label, style: text.titleSmall),
              const SizedBox(height: 8),
              TextField(
                key: ValueKey('field-${p.key}'),
                controller: _inputs[p.key],
                keyboardType: const TextInputType.numberWithOptions(decimal: true),
                decoration: InputDecoration(
                  suffixText: p.kind == ParameterKind.ratio ? '%' : p.unit,
                  helperText: hint,
                  errorText: problem,
                ),
              ),
            ],
          ),
        );
    }
  }
}
