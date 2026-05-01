import 'dart:convert';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';

import '../../domain/device_identity.dart';

/// DeviceIdentity (public key, metadata, enrolled_at) snapshot'ını tutar.
/// Private key DeviceKeyStore'da; burada **sadece** kamuya açık meta.
class DeviceIdentityStore {
  DeviceIdentityStore([FlutterSecureStorage? storage])
      : _storage = storage ??
            const FlutterSecureStorage(
              aOptions: AndroidOptions(encryptedSharedPreferences: true),
              iOptions: IOSOptions(
                accessibility: KeychainAccessibility.first_unlock_this_device,
                synchronizable: false,
              ),
            );

  final FlutterSecureStorage _storage;
  static const String _kIdentity = 'device.identity.v1';

  Future<DeviceIdentity?> read() async {
    final raw = await _storage.read(key: _kIdentity);
    if (raw == null) return null;
    try {
      final map = jsonDecode(raw) as Map<String, dynamic>;
      return DeviceIdentity.fromJson(map);
    } catch (_) {
      await clear();
      return null;
    }
  }

  Future<void> write(DeviceIdentity identity) async {
    await _storage.write(
      key: _kIdentity,
      value: jsonEncode(identity.toJson()),
    );
  }

  Future<void> clear() async {
    await _storage.delete(key: _kIdentity);
  }
}
