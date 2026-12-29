import 'package:flutter/material.dart';
import 'package:signal_app/domain/account.dart';
import 'package:signal_app/services/account_service.dart';
import 'package:signal_app/ui/common/mark.dart';

/// 이용약관 (ADR-0041). 본문은 서버가 준다. 가입 전에 읽으므로 로그인 없이 보인다.
class TermsScreen extends StatefulWidget {
  const TermsScreen({super.key, required this.accounts});

  /// 없으면 서버에 묻지 못한다. 화면만 따로 띄운 경우다.
  final AccountService? accounts;

  @override
  State<TermsScreen> createState() => _TermsScreenState();
}

class _TermsScreenState extends State<TermsScreen> {
  late Future<TermsDocument> _terms = _load();

  Future<TermsDocument> _load() {
    final accounts = widget.accounts;
    if (accounts == null) return Future.error(AccountException('서버 연결이 준비되지 않았습니다.'));
    return accounts.terms();
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Scaffold(
      appBar: AppBar(title: const Text('이용약관')),
      body: FutureBuilder<TermsDocument>(
        future: _terms,
        builder: (context, snapshot) {
          if (snapshot.connectionState != ConnectionState.done) {
            return const Center(child: MarkLoading());
          }
          if (snapshot.hasError) {
            final error = snapshot.error;
            return Padding(
              padding: const EdgeInsets.all(24),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text(error is AccountException ? error.message : '이용약관을 불러오지 못했습니다. 잠시 뒤 다시 열어 주세요.'),
                  const SizedBox(height: 16),
                  FilledButton.tonal(
                    // 화살표로 쓰면 setState가 Future를 돌려받아 Flutter가 막는다. 중괄호로 쓴다.
                    onPressed: () => setState(() {
                      _terms = _load();
                    }),
                    child: const Text('다시 시도'),
                  ),
                ],
              ),
            );
          }
          final terms = snapshot.data!;
          return ListView(
            padding: const EdgeInsets.fromLTRB(20, 8, 20, 32),
            children: [
              Text('가입할 때 동의하는 약관입니다. 버전 ${terms.version}.', style: text.bodySmall),
              for (final article in terms.articles) ...[
                const SizedBox(height: 20),
                Text(article.title, style: text.titleSmall),
                for (final paragraph in article.paragraphs) ...[
                  const SizedBox(height: 8),
                  Text(paragraph, style: text.bodyMedium),
                ],
              ],
            ],
          );
        },
      ),
    );
  }
}
