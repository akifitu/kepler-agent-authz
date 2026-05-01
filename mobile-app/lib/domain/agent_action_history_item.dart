class AgentActionHistoryItem {
  const AgentActionHistoryItem({
    required this.eventId,
    required this.requestId,
    required this.happenedAt,
    required this.agentClientId,
    required this.agentDisplayName,
    required this.systemDisplayName,
    required this.result,
    required this.reasons,
    this.actionName,
    this.actionDisplayName,
    this.actionDescription,
    this.resource = const <String, dynamic>{},
    this.resourceSummary,
    this.agentModel,
    this.agentVersion,
    this.httpStatus,
    this.consentId,
    this.grantStatus,
    this.grantGrantedAt,
    this.grantExpiresAt,
    this.grantMaxUses,
    this.grantCurrentUses,
    this.tokenJtiPrefix,
  });

  final String eventId;
  final String requestId;
  final DateTime happenedAt;
  final String? actionName;
  final String? actionDisplayName;
  final String? actionDescription;
  final String agentClientId;
  final String agentDisplayName;
  final String systemDisplayName;
  final Map<String, dynamic> resource;
  final String? resourceSummary;
  final String? agentModel;
  final String? agentVersion;
  final String result;
  final int? httpStatus;
  final String? consentId;
  final String? grantStatus;
  final DateTime? grantGrantedAt;
  final DateTime? grantExpiresAt;
  final int? grantMaxUses;
  final int? grantCurrentUses;
  final String? tokenJtiPrefix;
  final List<String> reasons;

  bool get isSuccess => result == 'success';

  factory AgentActionHistoryItem.fromJson(Map<String, dynamic> json) {
    return AgentActionHistoryItem(
      eventId: json['event_id'] as String,
      requestId: json['request_id'] as String,
      happenedAt: DateTime.parse(json['happened_at'] as String),
      actionName: json['action'] as String?,
      actionDisplayName: json['action_display_name'] as String?,
      actionDescription: json['action_description'] as String?,
      agentClientId: json['agent_client_id'] as String,
      agentDisplayName:
          json['agent_display_name'] as String? ?? json['agent_client_id'] as String,
      systemDisplayName:
          json['system_display_name'] as String? ?? 'Kepler Ogrenci Bilgi Sistemi',
      resource: (json['resource'] as Map?)?.cast<String, dynamic>() ??
          const <String, dynamic>{},
      resourceSummary: json['resource_summary'] as String?,
      agentModel: json['agent_model'] as String?,
      agentVersion: json['agent_version'] as String?,
      result: json['result'] as String? ?? 'success',
      httpStatus: (json['http_status'] as num?)?.toInt(),
      consentId: json['consent_id'] as String?,
      grantStatus: json['grant_status'] as String?,
      grantGrantedAt: json['grant_granted_at'] == null
          ? null
          : DateTime.parse(json['grant_granted_at'] as String),
      grantExpiresAt: json['grant_expires_at'] == null
          ? null
          : DateTime.parse(json['grant_expires_at'] as String),
      grantMaxUses: (json['grant_max_uses'] as num?)?.toInt(),
      grantCurrentUses: (json['grant_current_uses'] as num?)?.toInt(),
      tokenJtiPrefix: json['token_jti_prefix'] as String?,
      reasons: (json['reasons'] as List?)?.cast<String>() ?? const <String>[],
    );
  }
}
