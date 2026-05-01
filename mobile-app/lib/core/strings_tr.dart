/// Tüm kullanıcıya dönük Türkçe metinler tek yerde. Onay ekranı
/// özellikle phishing'e dayanıklı olmalı — metinler sabit ve kısa.
class Strings {
  const Strings._();

  // ── Genel ──────────────────────────────────────────────────────────────────
  static const String appTitle = 'Kepler Onay';
  static const String continueLabel = 'Devam';
  static const String cancelLabel = 'İptal';
  static const String confirmLabel = 'Onayla';
  static const String denyLabel = 'Reddet';
  static const String retryLabel = 'Tekrar dene';
  static const String closeLabel = 'Kapat';
  static const String loading = 'Yükleniyor…';
  static const String backLabel = 'Geri';

  // ── Login ──────────────────────────────────────────────────────────────────
  static const String loginTitle = 'Hesabına giriş yap';
  static const String loginSubtitle =
      'Kepler ogrenci numaran ve sifren ile giris yap. '
      'Bu cihaz ilk giriste otomatik kaydedilir.';
  static const String usernameLabel = 'Ogrenci numarasi';
  static const String passwordLabel = 'Şifre';
  static const String loginAction = 'Giriş yap';
  static const String loginInvalid = 'Kullanıcı adı veya şifre hatalı';
  static const String loginNetworkError =
      'Auth Server\'a ulaşılamadı. Bağlantını kontrol et.';

  // ── Device registration ────────────────────────────────────────────────────
  static const String registerDeviceTitle = 'Cihazını kaydet';
  static const String registerDeviceBody =
      'Bu cihazda kullanılmak üzere bir kimlik anahtarı oluşturulacak. '
      'Anahtar bu cihazdan dışarı çıkmaz.';
  static const String registerDeviceAction = 'Cihazı kaydet ve başla';
  static const String registerDeviceFailure =
      'Cihaz kaydedilemedi. Tekrar dene.';

  // ── Inbox ─────────────────────────────────────────────────────────────────
  static const String inboxTitle = 'Onay Bekleyenler';
  static const String inboxTab = 'Onaylar';
  static const String grantsTab = 'Aktif Izinler';
  static const String activityTab = 'Onay Gecmisi';
  static const String inboxEmpty = 'Şu anda onay bekleyen bir işlem yok.';
  static const String inboxEmptyHint =
      'Bir agent senin adına Kepler\'da işlem yapmak istediğinde burada göreceksin.';
  static const String inboxError =
      'Onay listesi alınamadı. Bağlantını kontrol et.';
  static const String inboxPullToRefresh = 'Aşağı çek → yenile';

  // ── Approval detail ───────────────────────────────────────────────────────
  static const String approvalDetailTitle = 'Onay İsteği';
  static const String approvalDetailAgent = 'Agent';
  static const String approvalDetailAction = 'Yapılmak istenen';
  static const String approvalDetailResource = 'Hedef';
  static const String approvalDetailValidity = 'Geçerlilik';
  static const String approvalDetailUses = 'Kullanım hakkı';
  static const String approvalDetailSingleUse = 'Tek kullanımlık';
  static const String approvalDetailExpiresIn = 'Kalan süre';
  static const String approvalDetailRiskLow = 'DÜŞÜK RİSK';
  static const String approvalDetailRiskMedium = 'ORTA RİSK';
  static const String approvalDetailRiskHigh = 'YÜKSEK RİSK';
  static const String approvalExpired = 'Bu istek süresi dolmuş.';
  static const String approvalNotForThisUser =
      'Bu istek senin hesabına ait değil.';

  // ── Result ───────────────────────────────────────────────────────────────
  static const String resultApprovedTitle = 'Onaylandı';
  static const String resultApprovedBody =
      'Agent artık bu işlemi sen adına yapabilir.';
  static const String resultDeniedTitle = 'Reddedildi';
  static const String resultDeniedBody =
      'Agent bu işlemi yapamayacak. Kayıtlı geçmişine bakabilirsin.';

  // ── Biometric / PIN ───────────────────────────────────────────────────────
  static const String biometricReason =
      'Kararını imzalamak için cihazını doğrula';
  static const String biometricNotAvailable =
      'Bu cihazda biometric doğrulama aktif değil.';
  static const String pinPromptTitle = 'PIN ile doğrula';
  static const String pinPromptBody = 'Kararı imzalamak için PIN\'ini gir.';
  static const String pinSetupTitle = 'Güvenlik PIN\'i oluştur';
  static const String pinSetupBody =
      'Biometric çalışmazsa fallback olarak kullanılacak. En az 6 haneli.';
  static const String pinConfirm = 'PIN\'i tekrar gir';
  static const String pinMismatch = 'PIN\'ler eşleşmedi.';
  static const String pinTooShort = 'PIN en az 6 hane olmalı.';
  static const String pinInvalid = 'PIN hatalı.';
  static const String pinLocked =
      'Çok fazla hatalı deneme. Tekrar giriş yapman gerekiyor.';

  // ── History ──────────────────────────────────────────────────────────────
  static const String historyTitle = 'Geçmiş';
  static const String historyEmpty = 'Henüz bir karar kaydın yok.';
  static const String historyApproved = 'Onaylandı';
  static const String historyDenied = 'Reddedildi';
  static const String historyExpired = 'Süresi dolmuş';
  static const String historyAgentActionsEmpty =
      'Agent kaynakli bir Kepler islemi henuz kayda dusmemis.';
  static const String historyGrantBasis = 'Dayandigi izin';
  static const String historyResultSuccess = 'Basarili';
  static const String historyResultFailure = 'Basarisiz';
  static const String historyExpand = 'Detaylari goster';
  static const String historyCollapse = 'Detaylari gizle';

  // ── Active grants ────────────────────────────────────────────────────────
  static const String grantsTitle = 'Verilen aktif izinler';
  static const String grantsEmpty =
      'Su anda agentler icin aktif bir izin bulunmuyor.';
  static const String grantsRevoke = 'Izni geri cek';
  static const String grantsRevoked = 'Izin geri cekildi.';
  static const String grantsScope = 'Izinler';
  static const String grantsValidity = 'Gecerlilik';
  static const String grantsUsage = 'Kullanim';
  static const String grantsRevokeConfirm =
      'Bu izni geri cekersen agent bu izinle yeni istek yapamaz. Emin misin?';

  // ── Settings ─────────────────────────────────────────────────────────────
  static const String settingsTitle = 'Ayarlar';
  static const String settingsDeviceSection = 'Cihaz';
  static const String settingsDeviceId = 'Cihaz ID';
  static const String settingsDevicePublicKey = 'Public Key (fingerprint)';
  static const String settingsRevoke = 'Cihaz kaydını kaldır';
  static const String settingsLogout = 'Çıkış yap';
  static const String settingsServerSection = 'Sunucu';
  static const String settingsChangePin = 'PIN değiştir';
  static const String settingsConfirmLogout = 'Çıkış yapmak istediğine emin misin?';
  static const String settingsConfirmRevoke =
      'Cihaz kaydını kaldırınca bu cihaza bir daha onay gelemez. Emin misin?';

  // ── Hata toast'ları ──────────────────────────────────────────────────────
  static const String errorGeneric = 'Bir şeyler ters gitti.';
  static const String errorNetwork = 'Bağlantı hatası.';
  static const String errorSignFailed = 'Karar imzalanamadı.';
  static const String errorBindingMismatch =
      'Güvenlik uyarısı: istek içeriği doğrulanamadı. Reddediyoruz.';
}
