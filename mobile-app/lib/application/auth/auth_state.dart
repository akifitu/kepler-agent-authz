import '../../domain/device_identity.dart';
import '../../domain/user_session.dart';

/// Uygulamanın çalışma durumu.
sealed class AuthState {
  const AuthState();
}

/// İlk açılış — secure storage'dan session + device okunuyor.
class AuthBooting extends AuthState {
  const AuthBooting();
}

/// Hiç login olunmamış.
class AuthLoggedOut extends AuthState {
  const AuthLoggedOut({this.message});
  final String? message;
}

/// Login oldu ama device henüz kayıt edilmemiş.
class AuthNeedsDeviceEnrollment extends AuthState {
  const AuthNeedsDeviceEnrollment(this.session);
  final UserSession session;
}

/// Session var, device enrolled — ancak PIN set edilmemiş (biometric
/// fallback için en az bir kez set'lenmesi lazım).
class AuthNeedsPinSetup extends AuthState {
  const AuthNeedsPinSetup({required this.session, required this.device});
  final UserSession session;
  final DeviceIdentity device;
}

/// Tam operasyonel.
class AuthReady extends AuthState {
  const AuthReady({required this.session, required this.device});
  final UserSession session;
  final DeviceIdentity device;
}

/// Session expired — relogin lazım.
class AuthExpired extends AuthState {
  const AuthExpired();
}
