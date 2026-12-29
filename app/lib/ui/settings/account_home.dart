import 'package:flutter/material.dart';
import 'package:signal_app/domain/account.dart';
import 'package:signal_app/services/account_service.dart';

class AccountHome extends StatefulWidget {
  const AccountHome({
    super.key,
    required this.accounts,
    required this.token,
    required this.member,
    required this.onMember,
    required this.onLeave,
    required this.onPolicy,
    required this.onSetting,
  });

  final AccountService accounts;
  final String token;
  final Member member;
  final ValueChanged<Member> onMember;
  final VoidCallback onLeave;
  final VoidCallback onPolicy;
  final ValueChanged<String> onSetting; // scope를 받아 내 수치 화면으로

  @override
  State<AccountHome> createState() => _AccountHomeState();
}

class _AccountHomeState extends State<AccountHome> {
  late bool marketing = widget.member.marketingOptIn;
  String notice = '';
  bool confirmDelete = false;
  bool busy = false;

  Future<void> _run(Future<void> Function() work) async {
    setState(() {
      busy = true;
      notice = '';
    });
    try {
      await work();
    } catch (error) {
      if (!mounted) {
        return;
      }
      setState(() => notice = '$error');
    } finally {
      if (mounted) {
        setState(() => busy = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final member = widget.member;
    return Scaffold(
      appBar: AppBar(title: const Text('계정 관리')),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(20, 8, 20, 24),
          children: [
            const Text('열람입니다. 비밀번호 칸은 없습니다.'),
            const SizedBox(height: 12),
            Text('공급자 ${member.provider}'),
            Text('사용자 번호 ${member.subject}'),
            Text('이메일 ${member.email ?? '없음'}'),
            Text('만 14세 이상 확인 ${member.ageAffirmedAt}'),
            if (member.chinaNoticeAt != null) Text('중국 처리 고지 동의 ${member.chinaNoticeAt}'),
            Text('처리방침 버전 ${member.policyVersion}'),
            Text(
              member.termsVersion == null
                  ? '이용약관 동의 기록 없음 (약관이 생기기 전에 가입)'
                  : '이용약관 버전 ${member.termsVersion} · 동의 ${member.termsAgreedAt}',
            ),
            Text('가입 ${member.createdAt}'),
            CheckboxListTile(
              contentPadding: EdgeInsets.zero,
              controlAffinity: ListTileControlAffinity.leading,
              value: marketing,
              onChanged: busy ? null : (value) => setState(() => marketing = value ?? false),
              title: const Text('이벤트·홍보 안내를 받겠습니다. 끄면 동의를 철회합니다.'),
            ),
            OutlinedButton(
              onPressed: busy
                  ? null
                  : () => _run(() async {
                      final next = await widget.accounts.correctMarketing(widget.token, marketing);
                      widget.onMember(next);
                      setState(() => notice = '홍보 수신을 저장했습니다.');
                    }),
              child: const Align(alignment: Alignment.centerLeft, child: Text('홍보 수신 저장')),
            ),
            const SizedBox(height: 8),
            OutlinedButton(
              onPressed: busy
                  ? null
                  : () => _run(() async {
                      final next = await widget.accounts.setSuspended(widget.token, !member.processingSuspended);
                      widget.onMember(next);
                      setState(() {
                        notice = next.processingSuspended ? '처리를 정지했습니다.' : '처리를 다시 시작했습니다.';
                      });
                    }),
              child: Align(alignment: Alignment.centerLeft, child: Text(member.processingSuspended ? '처리 재개' : '처리정지')),
            ),
            const SizedBox(height: 8),
            OutlinedButton(
              onPressed: busy
                  ? null
                  : () => _run(() async {
                      if (!confirmDelete) {
                        setState(() {
                          confirmDelete = true;
                          notice = '탈퇴하면 계정 정보를 바로 지웁니다. 한 번 더 누르면 탈퇴합니다.';
                        });
                        return;
                      }
                      await widget.accounts.withdraw(widget.token);
                      widget.onLeave();
                    }),
              child: const Align(alignment: Alignment.centerLeft, child: Text('탈퇴')),
            ),
            const SizedBox(height: 8),
            OutlinedButton(
              onPressed: busy
                  ? null
                  : () => _run(() async {
                      await widget.accounts.logout(widget.token);
                      widget.onLeave();
                    }),
              child: const Align(alignment: Alignment.centerLeft, child: Text('로그아웃')),
            ),
            const SizedBox(height: 12),
            const Text('처리정지는 이 계정의 정보를 알림에 쓰지 않게 합니다. 사람별 알림은 아직 없고, 그때 이 값을 따릅니다. 정지 중에도 열람, 정정, 삭제, 재개는 됩니다.'),
            const SizedBox(height: 16),
            Text('내 수치', style: Theme.of(context).textTheme.titleMedium),
            const Text('저장한 것만 보입니다. 바꾸지 않은 수치는 기본값을 쓰고, 따로 저장하지 않습니다.'),
            if (member.settings.isEmpty) const Text('저장한 수치가 없습니다.'),
            for (final setting in member.settings) _savedSetting(setting),
            const SizedBox(height: 16),
            Text('접속기록', style: Theme.of(context).textTheme.titleMedium),
            if (member.access.isEmpty) const Text('기록이 없습니다.'),
            for (final item in member.access) Text('${item.action} ${item.at}'),
            if (notice.isNotEmpty) ...[const SizedBox(height: 8), Text(notice)],
            Align(
              alignment: Alignment.centerLeft,
              child: TextButton(onPressed: widget.onPolicy, child: const Text('개인정보 처리방침')),
            ),
          ],
        ),
      ),
    );
  }

  Widget _savedSetting(SavedSetting setting) {
    final alerts = setting.alerts;
    return ListTile(
      contentPadding: EdgeInsets.zero,
      title: Text('${setting.name} · 바꾼 시각 ${setting.updatedAt}'),
      subtitle: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (setting.overrides.isEmpty) const Text('바꾼 수치 없음'),
          for (final item in setting.overrides) Text('${item.name} ${item.text}'),
          if (setting.hasConditions)
            Text('알림 받을 조건 ${alerts == null ? '모든 조건' : (alerts.isEmpty ? '없음' : alerts.join(', '))}'),
        ],
      ),
      trailing: const Icon(Icons.chevron_right_rounded),
      onTap: () => widget.onSetting(setting.scope),
    );
  }
}
