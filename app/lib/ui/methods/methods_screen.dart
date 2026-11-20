import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:signal_app/domain/method_settings.dart';
import 'package:signal_app/services/settings_service.dart';
import 'package:signal_app/ui/common/notice.dart';
import 'package:signal_app/ui/methods/parameter_text.dart';

/// 매매법 탭 첫 화면 (plan.md 5번). 둘러보기 화면이라 로그인 없이 들어온다 (ADR-0026).
///
/// 대표 매매법(서버에 판정 규칙이 있는 것)과 기본 수치·알림 조건을 보여 주고, [내 수치 정하기 ›]로 기능 화면에 간다.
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

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() => _error = null);
    try {
      final scopes = await widget.settings.scopes();
      if (mounted) setState(() => _scopes = scopes);
    } on SettingsException catch (error) {
      if (mounted) setState(() => _error = error.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    final scopes = _scopes;
    final text = Theme.of(context).textTheme;
    return Scaffold(
      appBar: AppBar(title: const Text('매매법')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          if (_error != null) ...[
            Text(_error!),
            const SizedBox(height: 8),
            OutlinedButton(onPressed: _load, child: const Text('다시 시도')),
          ] else if (scopes == null)
            const Center(child: CircularProgressIndicator())
          else
            for (final scope in scopes)
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(scope.name, style: text.titleMedium),
                      const SizedBox(height: 8),
                      if (scope.conditions.isNotEmpty)
                        Text('조건: ${scope.conditions.map((c) => c.name).join(' · ')}', style: text.bodySmall),
                      Text(
                        '기본 수치: ${scope.parameters.map((p) => '${p.name} ${showValue(p, p.defaultValue)}').join(', ')}',
                        style: text.bodySmall,
                      ),
                      const SizedBox(height: 8),
                      Align(
                        alignment: Alignment.centerRight,
                        child: TextButton(
                          onPressed: () => context.go('/methods/${Uri.encodeComponent(scope.key)}'),
                          child: Text(scope.conditions.isEmpty ? '내 값 정하기 ›' : '내 수치 정하기 ›'),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
          const Disclaimer(),
        ],
      ),
    );
  }
}
