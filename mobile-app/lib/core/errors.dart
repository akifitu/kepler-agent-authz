/// Domain-seviyesi hata sınıfları.
///
/// Infrastructure hataları (Dio, Platform) buraya çevrilir; UI ve
/// controller katmanları sadece bu sınıfları görür.
library;

/// Tüm uygulama hatalarının kökü.
sealed class AppFailure implements Exception {
  const AppFailure(this.message, {this.cause});

  final String message;
  final Object? cause;

  @override
  String toString() => message;
}

/// Ağ hatası — timeout, DNS, bağlantı koptu vb.
class NetworkFailure extends AppFailure {
  const NetworkFailure(super.message, {super.cause});
}

/// Auth Server 4xx döndü — session süresi dolmuş, istek geçersiz, vb.
class AuthFailure extends AppFailure {
  const AuthFailure(super.message, {this.statusCode, this.code, super.cause});

  /// HTTP status (401, 403, 410, ...).
  final int? statusCode;

  /// Server tarafından dönen error code (`invalid_grant`, `expired`, ...).
  final String? code;
}

/// Server 5xx döndü.
class ServerFailure extends AppFailure {
  const ServerFailure(super.message, {this.statusCode, super.cause});
  final int? statusCode;
}

/// Crypto katmanında bir şey ters gitti (key yok, imza oluşturulamadı, vb.).
class CryptoFailure extends AppFailure {
  const CryptoFailure(super.message, {super.cause});
}

/// Yerel storage (keychain, drift) hatası.
class StorageFailure extends AppFailure {
  const StorageFailure(super.message, {super.cause});
}

/// Biometric/PIN doğrulaması başarısız — kullanıcı iptal etti veya
/// max deneme sayısı aşıldı.
class AuthenticationFailure extends AppFailure {
  const AuthenticationFailure(super.message, {this.locked = false, super.cause});
  final bool locked;
}

/// Approval isteği süresi dolmuş.
class ExpiredApprovalFailure extends AppFailure {
  const ExpiredApprovalFailure(super.message, {super.cause});
}

/// Binding hash uyuşmazlığı — gösterilen mesaj ile server'ın beklediği
/// arasında tutarsızlık var (MITM veya client bug).
class BindingMismatchFailure extends AppFailure {
  const BindingMismatchFailure(super.message, {super.cause});
}

/// Cihaz bu kullanıcıya kayıtlı değil.
class DeviceNotEnrolledFailure extends AppFailure {
  const DeviceNotEnrolledFailure(super.message, {super.cause});
}

String userMessageForError(Object error) {
  if (error is ExpiredApprovalFailure) {
    return 'Bu onay isteginin suresi dolmus.';
  }
  if (error is NetworkFailure) {
    return 'Auth Server\'a ulasilamadi. Baglantini kontrol et.';
  }
  if (error is DeviceNotEnrolledFailure) {
    return 'Bu cihaz kullaniciya kayitli degil. Tekrar giris yap.';
  }
  if (error is BindingMismatchFailure) {
    return 'Guvenlik kontrolu basarisiz oldu. Istek reddedildi.';
  }
  if (error is AuthenticationFailure) {
    return error.locked
        ? 'Cok fazla hatali deneme yapildi. Tekrar giris yap.'
        : 'Dogrulama tamamlanamadi.';
  }
  if (error is AuthFailure) {
    switch (error.code ?? error.message) {
      case 'mobile_invalid_credentials':
        return 'Ogrenci numarasi veya sifre hatali.';
      case 'mobile_session_invalid':
      case 'not_authenticated':
        return 'Oturum bulunamadi. Lutfen tekrar giris yap.';
      case 'mobile_session_expired':
        return 'Oturumun suresi doldu. Tekrar giris yap.';
      case 'mobile_session_revoked':
        return 'Oturum gecersiz kilinmis. Tekrar giris yap.';
      case 'approval_not_found':
        return 'Onay istegi bulunamadi.';
      case 'device_not_bound_to_user':
        return 'Bu cihaz bu kullaniciya ait degil.';
      case 'device_inactive':
        return 'Cihaz kaydi artik aktif degil.';
      case 'bad_signature':
        return 'Karar imzasi dogrulanamadi.';
      case 'expired_token':
        return 'Onay isteginin suresi dolmus.';
    }
    if ((error.message).startsWith('approval_not_pending:')) {
      return 'Bu istek daha once karara baglanmis.';
    }
    if ((error.message).contains('not found')) {
      return 'Istenen kaynak bulunamadi.';
    }
    return 'Istek tamamlanamadi. Lutfen tekrar dene.';
  }
  if (error is ServerFailure) {
    return 'Sunucuda beklenmeyen bir hata olustu.';
  }
  return 'Bir seyler ters gitti.';
}
