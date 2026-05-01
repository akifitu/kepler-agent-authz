import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../infrastructure/api/auth_server_api.dart';
import '../infrastructure/api/dio_client.dart';
import '../infrastructure/biometric/biometric_gate.dart';
import '../infrastructure/biometric/pin_store.dart';
import '../infrastructure/history/database.dart';
import '../infrastructure/history/history_repository.dart';
import '../infrastructure/keystore/device_key_store.dart';
import '../infrastructure/keystore/ed25519_signer.dart';
import '../infrastructure/session/device_identity_store.dart';
import '../infrastructure/session/platform_probe.dart';
import '../infrastructure/session/session_store.dart';

/// Tüm dependency-injection provider'ları tek yerde.
///
/// Controller'lar buradan okur. Test'te override edilebilir.

// ── Infrastructure singletons ────────────────────────────────────────────────

final dioClientProvider = Provider<DioClient>((ref) => DioClient());

final authServerApiProvider = Provider<AuthServerApi>(
  (ref) => AuthServerApi(ref.watch(dioClientProvider)),
);

final deviceKeyStoreProvider =
    Provider<DeviceKeyStore>((ref) => DeviceKeyStore());

final signerProvider = Provider<Ed25519Signer>(
  (ref) => Ed25519Signer(ref.watch(deviceKeyStoreProvider)),
);

final sessionStoreProvider = Provider<SessionStore>((ref) => SessionStore());

final deviceIdentityStoreProvider =
    Provider<DeviceIdentityStore>((ref) => DeviceIdentityStore());

final biometricGateProvider =
    Provider<BiometricGate>((ref) => BiometricGate());

final pinStoreProvider = Provider<PinStore>((ref) => PinStore());

final platformProbeProvider =
    Provider<PlatformProbe>((ref) => const PlatformProbe());

final appDatabaseProvider = Provider<AppDatabase>((ref) {
  final db = AppDatabase();
  ref.onDispose(() {
    // Fire-and-forget — Drift.close() async ama dispose void bekliyor.
    // ignore: discarded_futures
    db.close();
  });
  return db;
});

final historyRepositoryProvider = Provider<HistoryRepository>(
  (ref) => HistoryRepository(ref.watch(appDatabaseProvider)),
);
