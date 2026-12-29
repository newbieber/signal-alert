import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:signal_app/adapters/http/server_base.dart';
import 'package:signal_app/domain/account.dart';
import 'package:signal_app/ports/account_gateway.dart';

/// 회원 API 클라이언트 (AccountGateway). 서버의 snake_case는 이 파일에서만 바꾼다 (conventions 7번).
class AccountApi implements AccountGateway {
  AccountApi({this.base = serverBase, http.Client? client}) : _client = client ?? http.Client();

  final String base;
  final http.Client _client;

  @override
  Future<Session> signup({
    required String credential,
    required String redirectUri,
    required bool ageAffirmed,
    required bool termsAgreed,
    required bool marketingOptIn,
    required String region,
    required bool chinaNoticeAccepted,
  }) {
    return _session(
      _client.post(
        Uri.parse('$base/v1/accounts/signup'),
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode({
          'provider': 'google',
          'credential': credential,
          'redirect_uri': redirectUri,
          'age_affirmed': ageAffirmed,
          'terms_agreed': termsAgreed,
          'marketing_opt_in': marketingOptIn,
          'region': region,
          'china_notice_accepted': chinaNoticeAccepted,
        }),
      ),
    );
  }

  @override
  Future<TermsDocument> terms() async {
    final http.Response response;
    try {
      response = await _client.get(Uri.parse('$base/v1/terms'));
    } catch (error) {
      throw AccountException('서버에 연결하지 못했습니다. 잠시 뒤 다시 열어 주세요.');
    }
    if (response.statusCode != 200) {
      throw AccountException('이용약관을 불러오지 못했습니다. 잠시 뒤 다시 열어 주세요. (${response.statusCode})');
    }
    try {
      final body = jsonDecode(utf8.decode(response.bodyBytes)) as Map<String, dynamic>;
      return TermsDocument(
        version: body['version'] as String,
        articles: [
          for (final row in (body['articles'] as List).cast<Map<String, dynamic>>())
            TermsArticle(row['title'] as String, (row['paragraphs'] as List).cast<String>()),
        ],
      );
    } catch (error) {
      throw AccountException('이용약관 형식이 예상과 다릅니다.');
    }
  }

  @override
  Future<Session> login({required String credential, required String redirectUri}) {
    return _session(
      _client.post(
        Uri.parse('$base/v1/accounts/login'),
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode({'provider': 'google', 'credential': credential, 'redirect_uri': redirectUri}),
      ),
    );
  }

  @override
  Future<Member> view(String token) async {
    final body = await _ok(_client.get(Uri.parse('$base/v1/accounts/me'), headers: _auth(token)));
    return _member(body);
  }

  @override
  Future<Member> correctMarketing(String token, bool marketingOptIn) async {
    final body = await _ok(
      _client.patch(
        Uri.parse('$base/v1/accounts/me'),
        headers: {..._auth(token), 'Content-Type': 'application/json'},
        body: jsonEncode({'marketing_opt_in': marketingOptIn}),
      ),
    );
    return _member(body);
  }

  @override
  Future<Member> setSuspended(String token, bool suspended) async {
    final uri = Uri.parse('$base/v1/accounts/me/suspension');
    final sent = suspended ? _client.post(uri, headers: _auth(token)) : _client.delete(uri, headers: _auth(token));
    return _member(await _ok(sent));
  }

  @override
  Future<void> logout(String token) {
    return _empty(_client.delete(Uri.parse('$base/v1/accounts/session'), headers: _auth(token)));
  }

  @override
  Future<void> withdraw(String token) {
    return _empty(_client.delete(Uri.parse('$base/v1/accounts/me'), headers: _auth(token)));
  }

  Map<String, String> _auth(String token) => {'Authorization': 'Bearer $token'};

  Future<Session> _session(Future<http.Response> sent) async {
    final body = await _ok(sent);
    final token = body['token'];
    final member = body['member'];
    if (token is! String || member is! Map<String, dynamic>) {
      throw AccountException('로그인 응답 형식이 예상과 다릅니다.');
    }
    return Session(token, _member(member));
  }

  Member _member(Map<String, dynamic> body) {
    final access = body['access'];
    final items = <AccessItem>[];
    if (access is List) {
      for (final item in access) {
        if (item is Map<String, dynamic>) {
          items.add(AccessItem('${item['action'] ?? ''}', '${item['at'] ?? ''}'));
        }
      }
    }
    final settings = <SavedSetting>[];
    final saved = body['settings'];
    if (saved is List) {
      for (final item in saved) {
        if (item is Map<String, dynamic>) settings.add(_saved(item));
      }
    }
    final email = body['email'];
    final china = body['china_notice_at'];
    return Member(
      provider: '${body['provider'] ?? ''}',
      subject: '${body['subject'] ?? ''}',
      email: email is String ? email : null,
      marketingOptIn: body['marketing_opt_in'] == true,
      processingSuspended: body['processing_suspended'] == true,
      ageAffirmedAt: '${body['age_affirmed_at'] ?? ''}',
      chinaNoticeAt: china is String ? china : null,
      policyVersion: '${body['policy_version'] ?? ''}',
      createdAt: '${body['created_at'] ?? ''}',
      access: items,
      settings: settings,
      termsVersion: body['terms_version'] is String ? body['terms_version'] as String : null,
      termsAgreedAt: body['terms_agreed_at'] is String ? body['terms_agreed_at'] as String : null,
    );
  }

  SavedSetting _saved(Map<String, dynamic> body) {
    final overrides = body['overrides'];
    final alerts = body['alerts'];
    return SavedSetting(
      scope: '${body['scope'] ?? ''}',
      name: '${body['name'] ?? ''}',
      overrides: [
        if (overrides is List)
          for (final item in overrides)
            if (item is Map<String, dynamic>) SavedValue('${item['name'] ?? ''}', '${item['text'] ?? ''}'),
      ],
      hasConditions: body['has_conditions'] == true,
      alerts: alerts is List
          ? [
              for (final item in alerts)
                if (item is Map<String, dynamic>) '${item['name'] ?? ''}',
            ]
          : null,
      updatedAt: '${body['updated_at'] ?? ''}',
    );
  }

  Future<Map<String, dynamic>> _ok(Future<http.Response> sent) async {
    final response = await _read(sent);
    final body = _json(response);
    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw AccountException(_detail(body, response.statusCode));
    }
    if (body is Map<String, dynamic>) {
      return body;
    }
    throw AccountException('응답 형식이 예상과 다릅니다.');
  }

  Future<void> _empty(Future<http.Response> sent) async {
    final response = await _read(sent);
    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw AccountException(_detail(_json(response), response.statusCode));
    }
  }

  Future<http.Response> _read(Future<http.Response> sent) async {
    try {
      return await sent;
    } catch (error) {
      throw AccountException('서버에 연결하지 못했습니다.');
    }
  }

  Object? _json(http.Response response) {
    if (response.body.isEmpty) {
      return null;
    }
    try {
      return jsonDecode(response.body);
    } catch (error) {
      return null;
    }
  }

  String _detail(Object? body, int status) {
    if (body is Map && body['detail'] is String) {
      return body['detail'] as String;
    }
    return '요청을 처리하지 못했습니다. ($status)';
  }
}
