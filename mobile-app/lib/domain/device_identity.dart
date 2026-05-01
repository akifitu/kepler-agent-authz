/// Bu cihazın kimliği.
///
/// Private key `flutter_secure_storage`'da; burada tuttuğumuz sadece
/// kamuya açık kısmı + metadata.
class DeviceIdentity {
  const DeviceIdentity({
    required this.deviceId,
    required this.publicKeyBase64,
    required this.userId,
    required this.enrolledAt,
    required this.platform,
    required this.model,
  });

  final String deviceId;
  final String publicKeyBase64;
  final String userId;
  final DateTime enrolledAt;
  final String platform;
  final String model;

  /// Kısa fingerprint — UI'da göstermek için.
  String get publicKeyFingerprint {
    if (publicKeyBase64.length < 16) return publicKeyBase64;
    final head = publicKeyBase64.substring(0, 8);
    final tail = publicKeyBase64.substring(publicKeyBase64.length - 8);
    return '$head…$tail';
  }

  Map<String, dynamic> toJson() => {
        'device_id': deviceId,
        'public_key_ed25519': publicKeyBase64,
        'user_id': userId,
        'enrolled_at': enrolledAt.toUtc().toIso8601String(),
        'platform': platform,
        'model': model,
        'app_client_id': 'kepler-mobile-approver',
      };

  factory DeviceIdentity.fromJson(Map<String, dynamic> json) {
    return DeviceIdentity(
      deviceId: json['device_id'] as String,
      publicKeyBase64: json['public_key_ed25519'] as String,
      userId: json['user_id'] as String,
      enrolledAt: DateTime.parse(json['enrolled_at'] as String),
      platform: json['platform'] as String,
      model: json['model'] as String,
    );
  }
}
