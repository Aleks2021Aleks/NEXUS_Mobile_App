import 'dart:convert';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;

class NexusApi {
  NexusApi({http.Client? client, FlutterSecureStorage? storage})
      : _client = client ?? http.Client(),
        _storage = storage ?? const FlutterSecureStorage();

  static const baseUrl =
      'https://nexus-mobile-api-production.up.railway.app';
  static const _tokenKey = 'nexus_access_token';

  final http.Client _client;
  final FlutterSecureStorage _storage;

  Future<bool> health() async {
    final response = await _client
        .get(Uri.parse('$baseUrl/health'))
        .timeout(const Duration(seconds: 10));
    if (response.statusCode != 200) return false;
    final body = jsonDecode(response.body);
    return body is Map && body['status'] == 'ok';
  }

  Future<Map<String, dynamic>> telegramLoginConfig() async {
    final response = await _client
        .get(Uri.parse('$baseUrl/api/v1/auth/telegram/config'))
        .timeout(const Duration(seconds: 10));
    if (response.statusCode != 200) {
      throw Exception('Telegram Login is not configured (${response.statusCode})');
    }
    final decoded = jsonDecode(response.body);
    if (decoded is! Map<String, dynamic>) {
      throw const FormatException('Invalid Telegram Login configuration');
    }
    return decoded;
  }

  Future<String> exchangeTelegramCode({
    required String code,
    required String codeVerifier,
    required String nonce,
    required String redirectUri,
  }) async {
    final response = await _client
        .post(
          Uri.parse('$baseUrl/api/v1/auth/telegram/exchange'),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({
            'code': code,
            'code_verifier': codeVerifier,
            'nonce': nonce,
            'redirect_uri': redirectUri,
          }),
        )
        .timeout(const Duration(seconds: 15));
    if (response.statusCode != 200) {
      throw Exception('Telegram sign-in failed (${response.statusCode})');
    }
    final decoded = jsonDecode(response.body);
    if (decoded is! Map<String, dynamic> ||
        decoded['access_token'] is! String) {
      throw const FormatException('Invalid NEXUS session response');
    }
    final token = decoded['access_token'] as String;
    await saveAccessToken(token);
    return token;
  }

  Future<void> saveAccessToken(String token) =>
      _storage.write(key: _tokenKey, value: token);

  Future<String?> readAccessToken() =>
      _storage.read(key: _tokenKey);

  Future<void> clearSession() => _storage.delete(key: _tokenKey);

  Future<Map<String, dynamic>?> loadProfile() async {
    final token = await readAccessToken();
    if (token == null || token.isEmpty) return null;

    final response = await _client
        .get(
          Uri.parse('$baseUrl/api/v1/me'),
          headers: {'Authorization': 'Bearer $token'},
        )
        .timeout(const Duration(seconds: 12));

    if (response.statusCode == 401) {
      await clearSession();
      return null;
    }
    if (response.statusCode != 200) {
      throw Exception('NEXUS profile request failed (${response.statusCode})');
    }

    final decoded = jsonDecode(response.body);
    if (decoded is! Map<String, dynamic>) {
      throw const FormatException('Invalid NEXUS profile response');
    }
    return decoded;
  }

  Future<Map<String, dynamic>> loadTasks() =>
      _getAuthenticated('/api/v1/tasks');

  Future<Map<String, dynamic>> loadReferrals() =>
      _getAuthenticated('/api/v1/referrals');

  Future<Map<String, dynamic>> loadGoldReactor() =>
      _getAuthenticated('/api/v1/gold-reactor');

  Future<Map<String, dynamic>> _getAuthenticated(String path) async {
    final token = await readAccessToken();
    if (token == null || token.isEmpty) {
      throw StateError('Telegram session is not connected');
    }

    final response = await _client
        .get(
          Uri.parse('$baseUrl$path'),
          headers: {'Authorization': 'Bearer $token'},
        )
        .timeout(const Duration(seconds: 12));

    if (response.statusCode != 200) {
      throw Exception('NEXUS request failed (${response.statusCode})');
    }
    final decoded = jsonDecode(response.body);
    if (decoded is! Map<String, dynamic>) {
      throw const FormatException('Invalid NEXUS response');
    }
    return decoded;
  }

  void dispose() => _client.close();
}
