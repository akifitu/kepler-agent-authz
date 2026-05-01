/// Kullanıcının Auth Server'daki oturumu (mobile-only).
///
/// Bu token sadece mobile uygulamanın Auth Server ile konuşması içindir.
/// Agent token'larından tamamen ayrı; scope'u da dar (mobile inbox,
/// device management, decide).
class UserSession {
  const UserSession({
    required this.userId,
    required this.username,
    required this.sessionToken,
    required this.issuedAt,
    required this.expiresAt,
    this.displayName,
  });

  final String userId;
  final String username;
  final String? displayName;
  final String sessionToken;
  final DateTime issuedAt;
  final DateTime expiresAt;

  bool get isExpired => DateTime.now().isAfter(expiresAt);

  Duration get remaining => expiresAt.difference(DateTime.now());

  factory UserSession.fromJson(Map<String, dynamic> json) {
    return UserSession(
      userId: json['user_id'] as String,
      username: json['username'] as String,
      displayName: json['display_name'] as String?,
      sessionToken: json['session_token'] as String,
      issuedAt: DateTime.parse(json['issued_at'] as String),
      expiresAt: DateTime.parse(json['expires_at'] as String),
    );
  }

  Map<String, dynamic> toJson() => {
        'user_id': userId,
        'username': username,
        'display_name': displayName,
        'session_token': sessionToken,
        'issued_at': issuedAt.toUtc().toIso8601String(),
        'expires_at': expiresAt.toUtc().toIso8601String(),
      };
}
