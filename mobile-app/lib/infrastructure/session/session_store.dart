import 'dart:convert';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';

import '../../domain/user_session.dart';

/// Aktif kullanıcı oturumunu secure storage'da tutar.
///
/// Token sadece bu cihaza bağlı (Keychain first_unlock_this_device),
/// iCloud backup'a düşmez.
class SessionStore {
  SessionStore([FlutterSecureStorage? storage])
      : _storage = storage ??
            const FlutterSecureStorage(
              aOptions: AndroidOptions(encryptedSharedPreferences: true),
              iOptions: IOSOptions(
                accessibility: KeychainAccessibility.first_unlock_this_device,
                synchronizable: false,
              ),
            );

  final FlutterSecureStorage _storage;
  static const String _kSession = 'user.session.v1';

  Future<UserSession?> read() async {
    final raw = await _storage.read(key: _kSession);
    if (raw == null) return null;
    try {
      final map = jsonDecode(raw) as Map<String, dynamic>;
      return UserSession.fromJson(map);
    } catch (_) {
      await clear();
      return null;
    }
  }

  Future<void> write(UserSession session) async {
    await _storage.write(key: _kSession, value: jsonEncode(session.toJson()));
  }

  Future<void> clear() async {
    await _storage.delete(key: _kSession);
  }
}
