import 'risk_tier.dart';

class ActiveGrant {
  const ActiveGrant({
    required this.consentId,
    required this.userId,
    required this.agentClientId,
    required this.agentDisplayName,
    required this.systemDisplayName,
    required this.requestedScopes,
    required this.riskTier,
    required this.status,
    required this.grantedAt,
    required this.expiresAt,
    required this.maxUses,
    required this.currentUses,
    required this.revocable,
    this.agentModel,
    this.agentVersion,
    this.actionName,
    this.actionDisplayName,
    this.actionDescription,
    this.resource = const <String, dynamic>{},
    this.resourceSummary,
  });

  final String consentId;
  final String userId;
  final String agentClientId;
  final String agentDisplayName;
  final String? agentModel;
  final String? agentVersion;
  final String systemDisplayName;
  final List<String> requestedScopes;
  final String? actionName;
  final String? actionDisplayName;
  final String? actionDescription;
  final Map<String, dynamic> resource;
  final String? resourceSummary;
  final RiskTier riskTier;
  final String status;
  final DateTime grantedAt;
  final DateTime expiresAt;
  final int maxUses;
  final int currentUses;
  final bool revocable;

  Duration get timeRemaining => expiresAt.difference(DateTime.now().toUtc());
  bool get isExpired => timeRemaining.isNegative;

  factory ActiveGrant.fromJson(Map<String, dynamic> json) {
    return ActiveGrant(
      consentId: json['consent_id'] as String,
      userId: json['user_id'] as String,
      agentClientId: json['agent_client_id'] as String,
      agentDisplayName:
          json['agent_display_name'] as String? ?? json['agent_client_id'] as String,
      systemDisplayName:
          json['system_display_name'] as String? ?? 'Kepler Ogrenci Bilgi Sistemi',
      requestedScopes: ((json['requested_scopes'] ?? json['scope']) as List?)
              ?.cast<String>() ??
          const <String>[],
      riskTier: RiskTier.fromString(json['risk_tier'] as String? ?? 'medium'),
      status: json['status'] as String? ?? 'active',
      grantedAt: DateTime.parse(json['granted_at'] as String),
      expiresAt: DateTime.parse(json['expires_at'] as String),
      maxUses: (json['max_uses'] as num?)?.toInt() ?? 1,
      currentUses: (json['current_uses'] as num?)?.toInt() ?? 0,
      revocable: json['revocable'] as bool? ?? true,
      agentModel: json['agent_model'] as String?,
      agentVersion: json['agent_version'] as String?,
      actionName: json['action'] as String?,
      actionDisplayName: json['action_display_name'] as String?,
      actionDescription: json['action_description'] as String?,
      resource: (json['resource'] as Map?)?.cast<String, dynamic>() ??
          const <String, dynamic>{},
      resourceSummary: json['resource_summary'] as String?,
    );
  }
}
