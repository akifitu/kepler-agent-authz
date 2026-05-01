import 'package:local_auth/local_auth.dart';
import 'package:local_auth_android/local_auth_android.dart';
import 'package:local_auth_darwin/local_auth_darwin.dart';

import '../../core/errors.dart';

/// Biometric (Face ID / Touch ID / parmak izi) gate.
///
/// Settings:
///   - biometricOnly: true  → PIN/password fallback'i **yok**
///   - sensitiveTransaction: true → iOS'ta güvenlik uyarısı göster
///
/// Not: biometric yoksa `isAvailable()` false döner ve çağıran PIN
/// fallback'ine düşer.
class BiometricGate {
  BiometricGate([LocalAuthentication? auth])
      : _auth = auth ?? LocalAuthentication();

  final LocalAuthentication _auth;

  /// Cihaz biometric destekliyor mu (hardware + enrolled)?
  Future<BiometricAvailability> availability() async {
    try {
      final supported = await _auth.isDeviceSupported();
      if (!supported) return BiometricAvailability.notSupported;
      final canCheck = await _auth.canCheckBiometrics;
      if (!canCheck) return BiometricAvailability.notEnrolled;
      final types = await _auth.getAvailableBiometrics();
      if (types.isEmpty) return BiometricAvailability.notEnrolled;
      return BiometricAvailability.ready;
    } catch (_) {
      return BiometricAvailability.notSupported;
    }
  }

  /// Biometric doğrulama. Başarılı/başarısız/iptal→bool.
  Future<bool> authenticate({required String reason}) async {
    try {
      return await _auth.authenticate(
        localizedReason: reason,
        authMessages: const [
          AndroidAuthMessages(
            signInTitle: 'Kepler Onay',
            cancelButton: 'İptal',
          ),
          IOSAuthMessages(
            cancelButton: 'İptal',
            localizedFallbackTitle: 'PIN kullan',
          ),
        ],
        biometricOnly: true,
        sensitiveTransaction: true,
        persistAcrossBackgrounding: true,
      );
    } on LocalAuthException catch (e) {
      if (e.code == LocalAuthExceptionCode.userCanceled ||
          e.code == LocalAuthExceptionCode.systemCanceled ||
          e.code == LocalAuthExceptionCode.userRequestedFallback) {
        return false;
      }
      throw AuthenticationFailure('biometric_error: ${e.code.name}', cause: e);
    }
  }
}

enum BiometricAvailability {
  ready,
  notEnrolled,
  notSupported;

  bool get canUse => this == BiometricAvailability.ready;
}
