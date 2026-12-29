import 'package:flutter/material.dart';
import 'package:signal_app/domain/support.dart';
import 'package:signal_app/services/support_service.dart';
import 'package:signal_app/ui/common/mark.dart';
import 'package:signal_app/ui/common/parts.dart';

/// 공지와 도움말 (ADR-0038). 공지, 자주 묻는 질문, 문의하기를 한 화면에 둔다. 로그인 없이 본다.
class SupportScreen extends StatefulWidget {
  const SupportScreen({super.key, required this.supports});

  final SupportService supports;

  @override
  State<SupportScreen> createState() => _SupportScreenState();
}

class _SupportScreenState extends State<SupportScreen> {
  late Future<SupportPage> _page = widget.supports.load();
  String _notice = '';

  void _reload() => setState(() {
    _page = widget.supports.load();
    _notice = '';
  });

  Future<void> _inquire(String address) async {
    final opened = await widget.supports.inquire(address);
    if (!mounted) return;
    setState(() => _notice = opened ? '' : '메일 앱을 열지 못했습니다. $address 로 메일을 보내 주세요.');
  }

  /// 공지가 올라온 날을 기기 시간대의 날짜로 적는다 (conventions 7-1).
  static String _day(DateTime instant) {
    final local = instant.toLocal();
    return '${local.year}년 ${local.month}월 ${local.day}일';
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Scaffold(
      appBar: AppBar(title: const Text('공지와 도움말')),
      body: FutureBuilder<SupportPage>(
        future: _page,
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
                  Text(error is SupportException ? error.message : '불러오지 못했습니다. 잠시 뒤 다시 열어 주세요.'),
                  const SizedBox(height: 16),
                  FilledButton.tonal(onPressed: _reload, child: const Text('다시 시도')),
                ],
              ),
            );
          }
          final page = snapshot.data!;
          return ListView(
            padding: const EdgeInsets.fromLTRB(20, 8, 20, 32),
            children: [
              Text('공지', style: text.titleMedium),
              const SizedBox(height: 12),
              if (page.notices.isEmpty) Text('지금 올라온 공지가 없습니다.', style: text.bodyMedium),
              for (final notice in page.notices)
                Padding(
                  padding: const EdgeInsets.only(bottom: 12),
                  child: FillCard(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(notice.title, style: text.titleSmall),
                        const SizedBox(height: 2),
                        Text(_day(notice.startsAt), style: text.bodySmall),
                        const SizedBox(height: 10),
                        Text(notice.body, style: text.bodyMedium),
                      ],
                    ),
                  ),
                ),
              const SizedBox(height: 28),
              Text('자주 묻는 질문', style: text.titleMedium),
              const SizedBox(height: 4),
              for (final faq in page.info.faqs)
                ExpansionTile(
                  tilePadding: EdgeInsets.zero,
                  childrenPadding: const EdgeInsets.only(bottom: 16),
                  expandedAlignment: Alignment.centerLeft,
                  shape: const Border(),
                  collapsedShape: const Border(),
                  title: Text(faq.question, style: text.titleSmall),
                  children: [Text(faq.answer, style: text.bodyMedium)],
                ),
              const SizedBox(height: 28),
              Text('문의', style: text.titleMedium),
              const SizedBox(height: 8),
              if (page.info.contact.isEmpty)
                Text('문의 주소가 아직 정해지지 않았습니다.', style: text.bodyMedium)
              else ...[
                Text('답을 찾지 못했으면 메일로 알려 주세요. 앱 버전이 메일에 미리 적힙니다.', style: text.bodyMedium),
                const SizedBox(height: 16),
                FilledButton(onPressed: () => _inquire(page.info.contact), child: const Text('문의하기')),
              ],
              if (_notice.isNotEmpty) ...[const SizedBox(height: 12), Text(_notice, style: text.bodyMedium)],
            ],
          );
        },
      ),
    );
  }
}
