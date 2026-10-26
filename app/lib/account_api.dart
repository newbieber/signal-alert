import 'dart:convert';

import 'package:http/http.dart' as http;

class AccountApiException implements Exception {
  AccountApiException(this.message);

  final String message;

  @override
  String toString() => message;
}

class AccessItem {
  const AccessItem(this.action, this.at);

  final String action;
  final String at;
}

class Member {
  const Member({
    required this.provider,
    required this.subject,
    required this.email,
    required this.marketingOptIn,
    required this.processingSuspended,
    required this.ageAffirmedAt,
    required this.chinaNoticeAt,
    required this.policyVersion,
    required this.createdAt,
    required this.access,
  });

  final String provider;
  final String subject;
  final String? email;
  final bool marketingOptIn;
  final bool processingSuspended;
  final String ageAffirmedAt;
  final String? chinaNoticeAt;
  final String policyVersion;
  final String createdAt;
  final List<AccessItem> access;
}

class Session {
  const Session(this.token, this.member);

  final String token;
  final Member member;
}

class AccountApi {
  AccountApi({this.base = 'http://127.0.0.1:8010', http.Client? client}) : _client = client ?? http.Client();

  final String base;
  final http.Client _client;

  Future<Session> signup({
    required String credential,
    required String redirectUri,
    required bool ageAffirmed,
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
          'marketing_opt_in': marketingOptIn,
          'region': region,
          'china_notice_accepted': chinaNoticeAccepted,
        }),
      ),
    );
  }

  Future<Session> login({required String credential, required String redirectUri}) {
    return _session(
      _client.post(
        Uri.parse('$base/v1/accounts/login'),
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode({
          'provider': 'google',
          'credential': credential,
          'redirect_uri': redirectUri,
        }),
      ),
    );
  }

  Future<Member> view(String token) async {
    final body = await _ok(_client.get(Uri.parse('$base/v1/accounts/me'), headers: _auth(token)));
    return _member(body);
  }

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

  Future<Member> setSuspended(String token, bool suspended) async {
    final uri = Uri.parse('$base/v1/accounts/me/suspension');
    final sent = suspended
        ? _client.post(uri, headers: _auth(token))
        : _client.delete(uri, headers: _auth(token));
    return _member(await _ok(sent));
  }

  Future<void> logout(String token) {
    return _empty(_client.delete(Uri.parse('$base/v1/accounts/session'), headers: _auth(token)));
  }

  Future<void> withdraw(String token) {
    return _empty(_client.delete(Uri.parse('$base/v1/accounts/me'), headers: _auth(token)));
  }

  Map<String, String> _auth(String token) => {'Authorization': 'Bearer $token'};

  Future<Session> _session(Future<http.Response> sent) async {
    final body = await _ok(sent);
    final token = body['token'];
    final member = body['member'];
    if (token is! String || member is! Map<String, dynamic>) {
      throw AccountApiException('로그인 응답 형식이 예상과 다릅니다.');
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
    );
  }

  Future<Map<String, dynamic>> _ok(Future<http.Response> sent) async {
    final response = await _read(sent);
    final body = _json(response);
    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw AccountApiException(_detail(body, response.statusCode));
    }
    if (body is Map<String, dynamic>) {
      return body;
    }
    throw AccountApiException('응답 형식이 예상과 다릅니다.');
  }

  Future<void> _empty(Future<http.Response> sent) async {
    final response = await _read(sent);
    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw AccountApiException(_detail(_json(response), response.statusCode));
    }
  }

  Future<http.Response> _read(Future<http.Response> sent) async {
    try {
      return await sent;
    } catch (error) {
      throw AccountApiException('서버에 연결하지 못했습니다.');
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
