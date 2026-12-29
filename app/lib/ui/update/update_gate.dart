import 'package:flutter/material.dart';
import 'package:signal_app/domain/app_update.dart';
import 'package:signal_app/services/update_service.dart';
import 'package:signal_app/ui/common/colors.dart';

/// 앱이 켜질 때 업데이트가 필요한지 한 번 묻고, 답에 따라 [child]를 막거나 안내를 얹는다 (ADR-0036).
///
/// - 묻는 동안과 실패했을 때는 [child]를 그대로 보인다. 확인을 기다리느라 앱이 늦게 켜지지 않는다.
/// - `required`면 [child] 대신 업데이트 안내만 보인다. 닫을 수 없다.
/// - `recommended`면 [child] 아래쪽에 띠를 얹는다. [나중에]를 누르면 이번 실행 동안 다시 보이지 않는다.
class UpdateGate extends StatefulWidget {
  const UpdateGate({super.key, required this.updates, required this.child});

  final UpdateService updates;
  final Widget child;

  @override
  State<UpdateGate> createState() => _UpdateGateState();
}

class _UpdateGateState extends State<UpdateGate> {
  UpdateAdvice _advice = UpdateAdvice.none;
  bool _dismissed = false;
  String _notice = '';

  @override
  void initState() {
    super.initState();
    widget.updates.check().then((advice) {
      if (mounted && advice.kind != UpdateKind.none) setState(() => _advice = advice);
    });
  }

  Future<void> _open() async {
    final opened = await widget.updates.openStore(_advice);
    if (!mounted) return;
    setState(() => _notice = opened ? '' : '스토어를 열지 못했습니다. 스토어에서 signal을 찾아 업데이트해 주세요.');
  }

  @override
  Widget build(BuildContext context) {
    // 구조를 바꾸지 않는다. child의 자리가 바뀌면 화면 상태를 잃는다 (SplashGate와 같은 이유).
    final required = _advice.kind == UpdateKind.required;
    final recommended = _advice.kind == UpdateKind.recommended && !_dismissed;
    final hasStore = _advice.storeUrl.isNotEmpty;
    return Stack(
      fit: StackFit.expand,
      children: [
        ExcludeSemantics(excluding: required, child: widget.child),
        if (required)
          Material(
            color: paperColor,
            child: SafeArea(
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Text('업데이트가 필요합니다', style: Theme.of(context).textTheme.titleLarge),
                    const SizedBox(height: 12),
                    Text(
                      '지금 버전은 더 이상 쓸 수 없습니다. 새 버전으로 업데이트한 뒤 다시 열어 주세요. 저장한 수치와 종목은 그대로 남습니다.',
                      style: Theme.of(context).textTheme.bodyMedium,
                    ),
                    if (_notice.isNotEmpty) ...[
                      const SizedBox(height: 12),
                      Text(_notice, style: Theme.of(context).textTheme.bodyMedium),
                    ],
                    const SizedBox(height: 28),
                    if (hasStore) FilledButton(onPressed: _open, child: const Text('업데이트')),
                  ],
                ),
              ),
            ),
          ),
        if (recommended)
          Align(
            alignment: Alignment.bottomCenter,
            child: SafeArea(
              child: Padding(
                padding: const EdgeInsets.fromLTRB(16, 0, 16, 88),
                child: Material(
                  color: fillColor,
                  borderRadius: BorderRadius.circular(16),
                  child: Padding(
                    padding: const EdgeInsets.fromLTRB(16, 12, 8, 8),
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(_notice.isEmpty ? '새 버전이 나왔습니다.' : _notice, style: Theme.of(context).textTheme.bodyMedium),
                        Row(
                          mainAxisAlignment: MainAxisAlignment.end,
                          children: [
                            TextButton(onPressed: () => setState(() => _dismissed = true), child: const Text('나중에')),
                            if (hasStore) TextButton(onPressed: _open, child: const Text('업데이트')),
                          ],
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            ),
          ),
      ],
    );
  }
}
