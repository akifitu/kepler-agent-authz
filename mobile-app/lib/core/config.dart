/// Uygulama-çapında sabitler ve yapılandırma.
///
/// Auth Server endpoint'i `--dart-define=AUTH_SERVER_URL=...` ile build
/// zamanında verilebilir; verilmezse default (geliştirme) adresi kullanılır.
class AppConfig {
  const AppConfig._();

  /// Auth Server base URL.
  ///
  /// Fiziksel cihazdan test için Mac'in LAN IP'sine yönlendir:
  ///   flutter run --dart-define=AUTH_SERVER_URL=http://192.168.1.45:8001
  ///
  /// Android emulator için 10.0.2.2 Mac'in localhost'una karşılık gelir.
  static const String authServerBaseUrl = String.fromEnvironment(
    'AUTH_SERVER_URL',
    defaultValue: 'http://10.0.2.2:8001',
  );

  /// Uygulama kimliği — Auth Server'da device record'unu ve audit'i
  /// kullanıcıya bağlarken kullanılır.
  static const String appClientId = 'kepler-mobile-approver';

  /// Long-polling bekleme süresi (saniye). Auth Server en fazla bu kadar
  /// bekler, sonra boş liste döner.
  static const int inboxPollWaitSeconds = 25;

  /// Long-polling hataları arasında bekleme (jitter ile).
  static const Duration pollErrorBackoff = Duration(seconds: 3);

  /// Approval detay ekranı geri sayımının kritik eşiği (ms).
  static const int approvalCriticalThresholdMs = 10 * 1000;

  /// PIN denemeleri maksimum sayısı — bu sayı aşıldığında uygulama
  /// kilitlenir ve yeniden login gerekir.
  static const int maxPinAttempts = 5;

  /// PBKDF2 iterasyon sayısı. OWASP 2023 önerisi SHA-256 için >= 600_000.
  static const int pbkdf2Iterations = 600000;

  /// PIN minimum uzunluk.
  static const int pinMinLength = 6;

  /// HTTP genel timeout (long-poll dışında).
  static const Duration httpTimeout = Duration(seconds: 15);

  /// Uygulama versiyonu (Auth Server'a device registration'da gönderilir).
  static const String appVersion = '0.1.0';
}
