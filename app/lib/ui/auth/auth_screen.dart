import 'dart:io';

import 'package:flutter/material.dart';
import 'package:signal_app/domain/account.dart';
import 'package:signal_app/services/account_service.dart';
import 'package:signal_app/domain/login_providers.dart';
import 'package:signal_app/ui/settings/privacy_policy.dart';
import 'package:signal_app/ui/settings/terms_screen.dart';

enum AuthMode { login, signup }

typedef GoogleCodeRequest = Future<({String code, String redirectUri})> Function(String clientId);

/// 로그인·가입이 끝나면 호출하는 콜백. 새로 가입했으면 [firstTime]이 true다.
typedef SignedIn = void Function(String token, Member member, {required bool firstTime});

class AuthScreen extends StatefulWidget {
  const AuthScreen({
    super.key,
    this.locale,
    this.iphone,
    this.googleClientId = '',
    this.requestGoogleCode,
    this.accounts,
    this.onSignedIn,
    this.onPreview,
    this.onClose,
  });

  final String? locale;
  final bool? iphone;
  final String googleClientId;
  final GoogleCodeRequest? requestGoogleCode;
  final AccountService? accounts;
  final SignedIn? onSignedIn;

  /// 값이 있을 때만 "로그인 없이 틀 보기 (개발용)"를 보여 준다. main.dart는 SIGNAL_DEV_SHELL이 켜졌을 때만 이 값을 넘긴다.
  final VoidCallback? onPreview;

  /// 값이 있으면 위에 닫기 단추를 둔다. 둘러보다가 로그인하러 온 사람이 그냥 돌아갈 수 있게 (ADR-0026).
  final VoidCallback? onClose;

  @override
  State<AuthScreen> createState() => _AuthScreenState();
}

class _AuthScreenState extends State<AuthScreen> {
  AuthMode mode = AuthMode.login;
  String notice = '';
  bool ageAffirmed = false;
  bool termsAgreed = false;
  bool marketing = false;
  bool chinaAccepted = false;
  bool busy = false;

  String get _locale => widget.locale ?? Platform.localeName;
  bool get _iphone => widget.iphone ?? Platform.isIOS;

  Future<void> _choose(String provider) async {
    final name = labels[provider] ?? provider;
    if (provider != 'google') {
      setState(() => notice = '$name 연결은 아직 없습니다. 받는 정보도 없습니다.');
      return;
    }
    final request = widget.requestGoogleCode;
    if (widget.googleClientId.isEmpty || request == null) {
      setState(() => notice = '구글 연결은 아직 없습니다. 받는 정보도 없습니다.');
      return;
    }
    final region = regionFromLocale(_locale);
    if (mode == AuthMode.signup && !ageAffirmed) {
      setState(() => notice = '만 14세 이상임을 확인해 주세요.');
      return;
    }
    if (mode == AuthMode.signup && !termsAgreed) {
      setState(() => notice = '이용약관을 읽고 동의해 주세요.');
      return;
    }
    if (mode == AuthMode.signup && region == 'CN' && !chinaAccepted) {
      setState(() => notice = '처리 고지를 확인하고 별도로 동의해 주세요.');
      return;
    }
    setState(() {
      busy = true;
      notice = '';
    });
    try {
      final google = await request(widget.googleClientId);
      final accounts = widget.accounts;
      if (accounts == null) {
        setState(() {
          busy = false;
          notice = '서버 연결이 준비되지 않았습니다.';
        });
        return;
      }
      final session = mode == AuthMode.signup
          ? await accounts.signup(
              credential: google.code,
              redirectUri: google.redirectUri,
              ageAffirmed: ageAffirmed,
              termsAgreed: termsAgreed,
              marketingOptIn: marketing,
              region: region,
              chinaNoticeAccepted: chinaAccepted,
            )
          : await accounts.login(credential: google.code, redirectUri: google.redirectUri);
      if (!mounted) {
        return;
      }
      setState(() => busy = false);
      widget.onSignedIn?.call(session.token, session.member, firstTime: mode == AuthMode.signup);
    } catch (error) {
      if (!mounted) {
        return;
      }
      setState(() {
        notice = '$error';
        busy = false;
      });
    }
  }

  void _openTerms() {
    Navigator.of(context).push(MaterialPageRoute<void>(builder: (context) => TermsScreen(accounts: widget.accounts)));
  }

  void _openPolicy() {
    Navigator.of(context).push(MaterialPageRoute<void>(builder: (context) => const PrivacyPolicy()));
  }

  @override
  Widget build(BuildContext context) {
    final login = mode == AuthMode.login;
    final verb = login ? '로그인' : '가입';
    final region = regionFromLocale(_locale);
    final buttons = loginProviders(_locale, iphone: _iphone);

    return Scaffold(
      appBar: widget.onClose == null ? null : AppBar(leading: CloseButton(onPressed: widget.onClose)),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(20, 16, 20, 24),
          children: [
            Text(login ? '로그인' : '회원가입', style: Theme.of(context).textTheme.headlineMedium),
            const SizedBox(height: 12),
            Text(login ? '가입할 때 쓴 소셜 계정으로 들어옵니다. 비밀번호 칸은 없습니다.' : '비밀번호는 만들지 않습니다. 공급자 이름과 그 공급자가 준 번호로 사람을 구분합니다.'),
            const SizedBox(height: 8),
            const Text('만 14세 미만은 가입할 수 없습니다.'),
            if (region == 'CN') ...[
              const SizedBox(height: 8),
              const Text(
                '처리 전 고지: 로그인 식별을 위해 공급자가 준 번호와 확인된 이메일을 이 서버의 데이터베이스에 저장합니다. 민감정보는 받지 않습니다. 서버를 실행하는 컴퓨터가 중국 밖에 있으면 정보가 중국 밖에 저장됩니다.',
              ),
            ],
            if (!login) ...[
              CheckboxListTile(
                contentPadding: EdgeInsets.zero,
                controlAffinity: ListTileControlAffinity.leading,
                value: ageAffirmed,
                onChanged: busy ? null : (value) => setState(() => ageAffirmed = value ?? false),
                title: const Text('만 14세 이상입니다.'),
              ),
              CheckboxListTile(
                contentPadding: EdgeInsets.zero,
                controlAffinity: ListTileControlAffinity.leading,
                value: termsAgreed,
                onChanged: busy ? null : (value) => setState(() => termsAgreed = value ?? false),
                title: const Text('이용약관을 읽었고 동의합니다. 동의해야 가입할 수 있습니다.'),
              ),
              CheckboxListTile(
                contentPadding: EdgeInsets.zero,
                controlAffinity: ListTileControlAffinity.leading,
                value: marketing,
                onChanged: busy ? null : (value) => setState(() => marketing = value ?? false),
                title: const Text('이벤트·홍보 안내를 받겠습니다. 거절해도 가입할 수 있습니다.'),
              ),
              if (region == 'CN')
                CheckboxListTile(
                  contentPadding: EdgeInsets.zero,
                  controlAffinity: ListTileControlAffinity.leading,
                  value: chinaAccepted,
                  onChanged: busy ? null : (value) => setState(() => chinaAccepted = value ?? false),
                  title: const Text('위 고지를 확인했고, 그 처리에 동의합니다.'),
                ),
            ],
            const SizedBox(height: 8),
            Text('지역 ${region.isEmpty ? '그 밖' : region}', style: Theme.of(context).textTheme.bodySmall),
            Align(
              alignment: Alignment.centerLeft,
              child: Wrap(
                children: [
                  TextButton(onPressed: _openTerms, child: const Text('이용약관')),
                  TextButton(onPressed: _openPolicy, child: const Text('개인정보 처리방침')),
                ],
              ),
            ),
            for (final provider in buttons) ...[
              OutlinedButton(
                onPressed: busy ? null : () => _choose(provider),
                child: Text(buttonLabel(provider, verb)),
              ),
              const SizedBox(height: 8),
            ],
            if (notice.isNotEmpty) Text(notice),
            Align(
              alignment: Alignment.centerLeft,
              child: TextButton(
                onPressed: () => setState(() {
                  mode = login ? AuthMode.signup : AuthMode.login;
                  notice = '';
                }),
                child: Text(login ? '회원가입' : '로그인'),
              ),
            ),
            if (widget.onPreview != null)
              Align(
                alignment: Alignment.centerLeft,
                child: TextButton(onPressed: widget.onPreview, child: const Text('로그인 없이 틀 보기 (개발용)')),
              ),
          ],
        ),
      ),
    );
  }
}
