import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:signal_app/domain/method_settings.dart';
import 'package:signal_app/services/settings_service.dart';
import 'package:signal_app/ui/common/colors.dart';
import 'package:signal_app/ui/common/mark.dart';
import 'package:signal_app/ui/common/notice.dart';
import 'package:signal_app/ui/common/parts.dart';
import 'package:signal_app/ui/methods/parameter_text.dart';

/// 매매법 탭 첫 화면 (plan.md 5번). 둘러보기 화면이라 로그인 없이 들어온다 (ADR-0026).
///
/// 대표 매매법(서버에 판정 규칙이 있는 것)이 보는 지표와 조건 수를 보여 주고, [내 수치 정하기]로 기능 화면에 간다.
/// 기본 수치는 접어 두고 누르면 지표별로 펼친다. 아래에는 회원 값(계좌 크기, 거래당 위험)을 둔다.
/// 매매법 목록은 서버(`GET /v1/methods`)에서 받으므로 앱에 이름을 따로 적어 두지 않는다.
/// 사용자 지정 매매법(직접 쓰기)은 4-1단계에서 붙인다 (ADR-0029).
class MethodsScreen extends StatefulWidget {
  const MethodsScreen({super.key, required this.settings});

  final SettingsService settings;

  @override
  State<MethodsScreen> createState() => _MethodsScreenState();
}

class _MethodsScreenState extends State<MethodsScreen> {
  List<ScopeDecl>? _scopes;
  String? _error;

  /// 조건이 없는 묶음(회원 값)의 내 값. 로그인하지 않았거나 받지 못했으면 비어 있고 기본값을 보인다.
  Map<String, SettingView> _mine = {};

  @override
  void initState() {
    super.initState();
    widget.settings.changes.addListener(_loadMine);
    _load();
  }

  @override
  void dispose() {
    widget.settings.changes.removeListener(_loadMine);
    super.dispose();
  }

  Future<void> _load() async {
    setState(() => _error = null);
    try {
      final scopes = await widget.settings.scopes();
      if (!mounted) return;
      setState(() => _scopes = scopes);
      await _loadMine();
    } on SettingsException catch (error) {
      if (mounted) setState(() => _error = error.message);
    }
  }

  Future<void> _loadMine() async {
    final mine = <String, SettingView>{};
    if (widget.settings.canRead) {
      for (final scope in _scopes ?? const <ScopeDecl>[]) {
        if (scope.conditions.isNotEmpty) continue;
        try {
          mine[scope.key] = await widget.settings.read(scope.key);
        } on SettingsException {
          // 기본값을 보인다. 줄을 누르면 내 수치 화면이 이유와 다시 시도를 보여 준다.
        }
      }
    }
    if (mounted) setState(() => _mine = mine);
  }

  @override
  Widget build(BuildContext context) {
    final scopes = _scopes;
    return Scaffold(
      appBar: AppBar(title: const Text('매매법')),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(20, 4, 20, 8),
        children: [
          if (_error != null) ...[
            Text(_error!),
            const SizedBox(height: 12),
            OutlinedButton(onPressed: _load, child: const Text('다시 시도')),
          ] else if (scopes == null)
            const Padding(
              padding: EdgeInsets.all(32),
              child: Center(child: MarkLoading()),
            )
          else
            for (final scope in scopes)
              if (scope.conditions.isNotEmpty)
                Padding(
                  padding: const EdgeInsets.only(bottom: 12),
                  child: _MethodCard(scope: scope),
                )
              else
                _MemberValues(scope: scope, mine: _mine[scope.key]),
          const Disclaimer(),
        ],
      ),
    );
  }
}

void _openSetting(BuildContext context, ScopeDecl scope) => context.go('/methods/${Uri.encodeComponent(scope.key)}');

class _MethodCard extends StatefulWidget {
  const _MethodCard({required this.scope});

  final ScopeDecl scope;

  @override
  State<_MethodCard> createState() => _MethodCardState();
}

class _MethodCardState extends State<_MethodCard> {
  bool _open = false;

  @override
  Widget build(BuildContext context) {
    final scope = widget.scope;
    final text = Theme.of(context).textTheme;
    // 지표는 수치와 조건 양쪽 이름의 첫 낱말에 나온다. 여러 지표를 묶은 "종합"은 지표가 아니다.
    final indicators = {for (final c in scope.conditions) c.name.split(' ').first}..remove('종합');
    int count(String side) => scope.conditions.where((c) => c.side == side).length;
    return FillCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(scope.name, style: text.titleMedium),
          const SizedBox(height: 2),
          Text('보는 지표: ${indicators.join(', ')}', style: text.bodyMedium?.copyWith(color: ink2Color)),
          const SizedBox(height: 14),
          Wrap(
            spacing: 6,
            runSpacing: 6,
            children: [
              if (count('buy') > 0) _Tag('매수 조건 ${count('buy')}'),
              if (count('sell') > 0) _Tag('매도 조건 ${count('sell')}'),
            ],
          ),
          const SizedBox(height: 18),
          FilledButton(onPressed: () => _openSetting(context, scope), child: const Text('내 수치 정하기')),
          const SizedBox(height: 4),
          TextButton(onPressed: () => setState(() => _open = !_open), child: Text(_open ? '기본 수치 접기' : '기본 수치 보기')),
          if (_open)
            for (final group in groupParameters(scope.parameters)) ...[
              const SizedBox(height: 10),
              if (group.title != null) Text(group.title!, style: text.titleSmall),
              for (final line in group.lines)
                ValueRow(
                  label: line.note == null ? line.label : '${line.label}, ${line.note}',
                  value: showValue(line.parameter, line.parameter.defaultValue),
                ),
            ],
        ],
      ),
    );
  }
}

class _Tag extends StatelessWidget {
  const _Tag(this.label);

  final String label;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(color: paperColor, borderRadius: BorderRadius.circular(8)),
      child: Text(label, style: Theme.of(context).textTheme.bodySmall?.copyWith(fontWeight: FontWeight.w600)),
    );
  }
}

/// 회원 값 묶음. 줄마다 지금 값을 보이고, 누르면 고치는 화면으로 간다.
class _MemberValues extends StatelessWidget {
  const _MemberValues({required this.scope, required this.mine});

  final ScopeDecl scope;
  final SettingView? mine;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const SizedBox(height: 20),
        Text(scope.name, style: text.titleMedium),
        Text('한 번에 살 수량을 계산할 때만 씁니다', style: text.bodySmall),
        const SizedBox(height: 4),
        for (final p in scope.parameters)
          ListTile(
            contentPadding: EdgeInsets.zero,
            title: Text(p.name),
            trailing: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(_value(p), style: text.bodyMedium?.copyWith(fontWeight: FontWeight.w600)),
                const Icon(Icons.chevron_right_rounded),
              ],
            ),
            onTap: () => _openSetting(context, scope),
          ),
      ],
    );
  }

  /// 계좌 크기의 0은 "0원"이 아니라 아직 넣지 않았다는 뜻이다 (ADR-0030).
  String _value(ParameterDecl p) {
    final value = mine?.values[p.key] ?? p.defaultValue;
    return value == 0 && p.defaultValue == 0 ? '입력 안 함' : showValue(p, value);
  }
}
