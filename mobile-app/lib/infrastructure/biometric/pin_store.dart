import 'dart:convert';
import 'dart:math';
import 'dart:typed_data';

import 'package:cryptography/cryptography.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

import '../../core/config.dart';
import '../../core/errors.dart';

/// PIN'i PBKDF2 ile hash'leyip secure storage'da tutar. Biometric fallback.
///
/// Saklanan: `{salt, iterations, hash}` — tümü base64. PIN plain-text
/// asla disk'e düşmez.
class PinStore {
  PinStore([FlutterSecureStorage? storage])
      : _storage = storage ??
            const FlutterSecureStorage(
              aOptions: AndroidOptions(encryptedSharedPreferences: true),
              iOptions: IOSOptions(
                accessibility: KeychainAccessibility.first_unlock_this_device,
                synchronizable: false,
              ),
            );

  final FlutterSecureStorage _storage;
  static const String _kHash = 'pin.hash.v1';
  static const String _kAttempts = 'pin.attempts';

  Future<bool> isSet() async => (await _storage.read(key: _kHash)) != null;

  /// PIN kur / değiştir.
  Future<void> setPin(String pin) async {
    if (pin.length < AppConfig.pinMinLength) {
      throw const AuthenticationFailure('pin_too_short');
    }
    final salt = _randomSalt();
    final hash = await _pbkdf2(pin, salt);
    final record = jsonEncode({
      'salt': base64Encode(salt),
      'iterations': AppConfig.pbkdf2Iterations,
      'hash': base64Encode(hash),
      'version': 1,
    });
    await _storage.write(key: _kHash, value: record);
    await _storage.write(key: _kAttempts, value: '0');
  }

  /// PIN doğrula. Yanlışsa attempts arttırılır; limit aşılırsa
  /// [AuthenticationFailure.locked = true] fırlatılır.
  Future<bool> verify(String pin) async {
    final record = await _storage.read(key: _kHash);
    if (record == null) {
      throw const AuthenticationFailure('pin_not_set');
    }
    final map = jsonDecode(record) as Map<String, dynamic>;
    final salt = base64Decode(map['salt'] as String);
    final iterations = (map['iterations'] as num).toInt();
    final expected = base64Decode(map['hash'] as String);
    final candidate = await _pbkdf2(pin, salt, iterations: iterations);

    if (_constantTimeEquals(candidate, expected)) {
      await _storage.write(key: _kAttempts, value: '0');
      return true;
    }

    final attempts =
        int.tryParse(await _storage.read(key: _kAttempts) ?? '0') ?? 0;
    final next = attempts + 1;
    await _storage.write(key: _kAttempts, value: next.toString());
    if (next >= AppConfig.maxPinAttempts) {
      await clear();
      throw const AuthenticationFailure('pin_locked', locked: true);
    }
    return false;
  }

  Future<int> remainingAttempts() async {
    final used =
        int.tryParse(await _storage.read(key: _kAttempts) ?? '0') ?? 0;
    return (AppConfig.maxPinAttempts - used).clamp(0, AppConfig.maxPinAttempts);
  }

  Future<void> clear() async {
    await _storage.delete(key: _kHash);
    await _storage.delete(key: _kAttempts);
  }

  // ── Internal ───────────────────────────────────────────────────────────────

  Uint8List _randomSalt() {
    final rng = Random.secure();
    final salt = Uint8List(16);
    for (var i = 0; i < 16; i++) {
      salt[i] = rng.nextInt(256);
    }
    return salt;
  }

  Future<List<int>> _pbkdf2(
    String pin,
    List<int> salt, {
    int? iterations,
  }) async {
    final algorithm = Pbkdf2(
      macAlgorithm: Hmac.sha256(),
      iterations: iterations ?? AppConfig.pbkdf2Iterations,
      bits: 256,
    );
    final secret = SecretKey(utf8.encode(pin));
    final key = await algorithm.deriveKey(
      secretKey: secret,
      nonce: salt,
    );
    return key.extractBytes();
  }

  bool _constantTimeEquals(List<int> a, List<int> b) {
    if (a.length != b.length) return false;
    var diff = 0;
    for (var i = 0; i < a.length; i++) {
      diff |= a[i] ^ b[i];
    }
    return diff == 0;
  }
}
