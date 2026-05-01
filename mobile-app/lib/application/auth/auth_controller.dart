import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:logging/logging.dart';

import '../../core/errors.dart';
import '../../domain/device_identity.dart';
import '../../domain/user_session.dart';
import '../../infrastructure/api/auth_server_api.dart';
import '../../infrastructure/biometric/pin_store.dart';
import '../../infrastructure/keystore/device_key_store.dart';
import '../../infrastructure/session/device_identity_store.dart';
import '../../infrastructure/session/platform_probe.dart';
import '../../infrastructure/session/session_store.dart';
import '../providers.dart';
import 'auth_state.dart';

/// Uygulamanın oturum durumunu yöneten merkezi controller.
class AuthController extends StateNotifier<AuthState> {
  AuthController({
    required AuthServerApi api,
    required SessionStore sessionStore,
    required DeviceKeyStore keyStore,
    required DeviceIdentityStore identityStore,
    required PinStore pinStore,
    required PlatformProbe platformProbe,
  })  : _api = api,
        _sessionStore = sessionStore,
        _keyStore = keyStore,
        _identityStore = identityStore,
        _pinStore = pinStore,
        _platformProbe = platformProbe,
        _log = Logger('AuthController'),
        super(const AuthBooting()) {
    // ignore: discarded_futures
    _bootstrap();
  }

  final AuthServerApi _api;
  final SessionStore _sessionStore;
  final DeviceKeyStore _keyStore;
  final DeviceIdentityStore _identityStore;
  final PinStore _pinStore;
  final PlatformProbe _platformProbe;
  final Logger _log;

  Future<void> _bootstrap() async {
    final session = await _sessionStore.read();
    if (session == null) {
      state = const AuthLoggedOut();
      return;
    }
    if (session.isExpired) {
      await _sessionStore.clear();
      state = const AuthExpired();
      return;
    }
    try {
      final device = await _ensureDevice(session);
      state = AuthReady(session: session, device: device);
    } catch (e, st) {
      _log.warning('bootstrap mobile enrollment failed', e, st);
      await _sessionStore.clear();
      await _identityStore.clear();
      await _keyStore.clear();
      state = const AuthLoggedOut(
          message: 'Cihaz kaydi yenilenemedi. Lutfen tekrar giris yap.');
    }
  }

  Future<void> login({
    required String username,
    required String password,
  }) async {
    try {
      final session =
          await _api.login(username: username, password: password);
      await _sessionStore.write(session);
      final device = await _ensureDevice(session);
      state = AuthReady(session: session, device: device);
    } on AuthFailure catch (e) {
      _log.warning('login failed: ${e.message}');
      state = AuthLoggedOut(message: userMessageForError(e));
      rethrow;
    } on NetworkFailure catch (e) {
      _log.warning('login network: ${e.message}');
      state = AuthLoggedOut(message: userMessageForError(e));
      rethrow;
    }
  }

  Future<DeviceIdentity> enrollDevice({required UserSession session}) async {
    final identity = await _forceEnrollDevice(session);
    state = AuthReady(session: session, device: identity);
    return identity;
  }

  Future<void> completePinSetup() async {}

  Future<void> logout() async {
    final s = state;
    if (s is AuthReady) {
      try {
        await _api.logout(sessionToken: s.session.sessionToken);
      } catch (_) {
        // server'a ulaşılamasa bile lokalde temizleyelim
      }
    }
    await _sessionStore.clear();
    state = const AuthLoggedOut();
  }

  /// Device kaydını kaldır — Auth Server'a bildir + local wipe.
  Future<void> revokeDevice() async {
    final s = state;
    if (s is! AuthReady) return;
    try {
      await _api.revokeDevice(
        sessionToken: s.session.sessionToken,
        deviceId: s.device.deviceId,
      );
    } catch (_) {/* fail-open: lokalde yine de sil */}
    await _keyStore.clear();
    await _identityStore.clear();
    await _pinStore.clear();
    await _sessionStore.clear();
    state = const AuthLoggedOut();
  }

  /// Session expired (401) → global handler bunu çağırır.
  Future<void> markExpired() async {
    await _sessionStore.clear();
    state = const AuthExpired();
  }

  Future<DeviceIdentity> _ensureDevice(UserSession session) async {
    final device = await _identityStore.read();
    final hasKey = await _keyStore.hasKeyPair();
    if (device != null && hasKey && device.userId == session.userId) {
      return device;
    }

    await _identityStore.clear();
    await _keyStore.clear();
    return _forceEnrollDevice(session);
  }

  Future<DeviceIdentity> _forceEnrollDevice(UserSession session) async {
    final generated = await _keyStore.generate();
    final identity = DeviceIdentity(
      deviceId: generated.deviceId,
      publicKeyBase64: generated.publicKeyBase64,
      userId: session.userId,
      enrolledAt: DateTime.now().toUtc(),
      platform: _platformProbe.platform(),
      model: _platformProbe.model(),
    );
    try {
      await _api.registerDevice(
        sessionToken: session.sessionToken,
        identity: identity,
      );
    } catch (e) {
      await _keyStore.clear();
      rethrow;
    }
    await _identityStore.write(identity);
    return identity;
  }
}

final authControllerProvider =
    StateNotifierProvider<AuthController, AuthState>((ref) {
  return AuthController(
    api: ref.watch(authServerApiProvider),
    sessionStore: ref.watch(sessionStoreProvider),
    keyStore: ref.watch(deviceKeyStoreProvider),
    identityStore: ref.watch(deviceIdentityStoreProvider),
    pinStore: ref.watch(pinStoreProvider),
    platformProbe: ref.watch(platformProbeProvider),
  );
});
