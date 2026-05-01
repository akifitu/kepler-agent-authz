import 'dart:convert';
import 'dart:math';
import 'dart:typed_data';

import 'package:cryptography/cryptography.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

import '../../core/errors.dart';

/// Device-bound Ed25519 key'in oluşturulması, saklanması ve yüklenmesi.
///
/// Private key = 32 bytes seed. Seed secure storage'a base64 ile yazılır.
/// İmza anında seed okunur, Ed25519 keypair seed'den türetilir, imza
/// alınır, seed referansı scope dışına düşürülür.
///
/// iOS: `KeychainAccessibility.first_unlock_this_device` — cihaz ilk kez
///      açıldıktan sonra erişilebilir, iCloud backup'a DAHİL DEĞİL.
/// Android: `encryptedSharedPreferences: true` — AES-GCM + Android Keystore.
class DeviceKeyStore {
  DeviceKeyStore([FlutterSecureStorage? storage])
      : _storage = storage ??
            const FlutterSecureStorage(
              aOptions: AndroidOptions(encryptedSharedPreferences: true),
              iOptions: IOSOptions(
                accessibility: KeychainAccessibility.first_unlock_this_device,
                synchronizable: false,
              ),
            );

  final FlutterSecureStorage _storage;

  static const String _kSeed = 'device.ed25519.seed';
  static const String _kPublicKey = 'device.ed25519.public';
  static const String _kDeviceId = 'device.id';

  /// Keypair henüz oluşturulmuş mu?
  Future<bool> hasKeyPair() async {
    final seed = await _storage.read(key: _kSeed);
    return seed != null;
  }

  /// Yeni Ed25519 keypair üret + sakla. Return: public key (base64) +
  /// device id.
  Future<GeneratedKey> generate() async {
    try {
      final seed = _randomSeed();
      final algorithm = Ed25519();
      final keyPair = await algorithm.newKeyPairFromSeed(seed);
      final publicKey = await keyPair.extractPublicKey();
      final pubBase64 = base64Encode(publicKey.bytes);
      final deviceId = _generateDeviceId();

      await _storage.write(key: _kSeed, value: base64Encode(seed));
      await _storage.write(key: _kPublicKey, value: pubBase64);
      await _storage.write(key: _kDeviceId, value: deviceId);

      return GeneratedKey(
        deviceId: deviceId,
        publicKeyBase64: pubBase64,
      );
    } catch (e, st) {
      Error.throwWithStackTrace(
        CryptoFailure('generate_failed', cause: e),
        st,
      );
    }
  }

  /// Ed25519 ile verilen mesajı imzala. Seed scope sonu silinir.
  Future<List<int>> sign(List<int> message) async {
    final seedBase64 = await _storage.read(key: _kSeed);
    if (seedBase64 == null) {
      throw const CryptoFailure('device_key_missing');
    }
    try {
      final seed = base64Decode(seedBase64);
      final algorithm = Ed25519();
      final keyPair = await algorithm.newKeyPairFromSeed(seed);
      final signature = await algorithm.sign(message, keyPair: keyPair);
      return signature.bytes;
    } catch (e, st) {
      Error.throwWithStackTrace(CryptoFailure('sign_failed', cause: e), st);
    }
  }

  Future<String?> publicKeyBase64() => _storage.read(key: _kPublicKey);

  Future<String?> deviceId() => _storage.read(key: _kDeviceId);

  Future<void> clear() async {
    await _storage.delete(key: _kSeed);
    await _storage.delete(key: _kPublicKey);
    await _storage.delete(key: _kDeviceId);
  }

  Uint8List _randomSeed() {
    final rng = Random.secure();
    final seed = Uint8List(32);
    for (var i = 0; i < 32; i++) {
      seed[i] = rng.nextInt(256);
    }
    return seed;
  }

  String _generateDeviceId() {
    // UUID v4 — cryptographic RNG ile.
    final rng = Random.secure();
    final bytes = Uint8List(16);
    for (var i = 0; i < 16; i++) {
      bytes[i] = rng.nextInt(256);
    }
    bytes[6] = (bytes[6] & 0x0F) | 0x40;
    bytes[8] = (bytes[8] & 0x3F) | 0x80;
    String hex(int b) => b.toRadixString(16).padLeft(2, '0');
    final h = bytes.map(hex).join();
    return '${h.substring(0, 8)}-${h.substring(8, 12)}-'
        '${h.substring(12, 16)}-${h.substring(16, 20)}-${h.substring(20)}';
  }
}

class GeneratedKey {
  const GeneratedKey({required this.deviceId, required this.publicKeyBase64});
  final String deviceId;
  final String publicKeyBase64;
}
