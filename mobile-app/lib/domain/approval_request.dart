import 'risk_tier.dart';

/// Auth Server'dan mobile'a gelen bir onay isteği.
///
/// Bir "auth_req_id" tek seferlik — bir kez `decide` edildikten sonra
/// server tarafında idempotent.
class ApprovalRequest {
  const ApprovalRequest({
    required this.authReqId,
    required this.userId,
    required this.agentClientId,
    required this.agentDisplayName,
    required this.systemId,
    required this.systemDisplayName,
    required this.actionName,
    required this.actionDisplayName,
    required this.riskTier,
    required this.resource,
    required this.bindingMessage,
    required this.requestedScopes,
    required this.maxUses,
    required this.duration,
    required this.createdAt,
    required this.expiresAt,
    this.agentModel,
    this.agentVersion,
    this.actionDescription,
    this.resourceSummary,
    this.status,
  });

  /// CIBA auth_req_id — server tarafında pending record'un anahtarı.
  final String authReqId;

  /// İsteğin yöneltildiği kullanıcı. Mobile buna bakıp yanlış hesap
  /// warning'i gösterebilir.
  final String userId;

  /// Agent OAuth client_id.
  final String agentClientId;

  /// Agent insan-okunaklı adı ("Course Helper", "Schedule Assistant").
  final String agentDisplayName;
  final String? agentModel;
  final String? agentVersion;
  final String systemId;
  final String systemDisplayName;

  /// Catalog action adı (`course.add`, `schedule.read`).
  final String actionName;

  /// UI için action'ın insan-okunaklı karşılığı ("Derse kayıt ol").
  final String actionDisplayName;
  final String? actionDescription;

  final RiskTier riskTier;

  /// Action'ın hedefi: `{student_id: "...", course_id: "..."}` gibi.
  final Map<String, dynamic> resource;
  final String? resourceSummary;

  /// Auth Server'ın mobile ekranına göstermesini istediği **tam** binding
  /// metni. Hash'i imzaya dahil edilir.
  final String bindingMessage;

  /// Verilecek token'ın scope'ları.
  final List<String> requestedScopes;

  /// Token kaç kez kullanılabilecek.
  final int maxUses;

  /// Token'ın geçerlilik süresi (saniye).
  final Duration duration;

  final DateTime createdAt;
  final DateTime expiresAt;
  final String? status;

  Duration get timeToLive => expiresAt.difference(DateTime.now());
  bool get isExpired => timeToLive.isNegative || timeToLive == Duration.zero;
  bool get isSingleUse => maxUses == 1;

  factory ApprovalRequest.fromJson(Map<String, dynamic> json) {
    return ApprovalRequest(
      authReqId: json['auth_req_id'] as String,
      userId: json['user_id'] as String,
      agentClientId: json['agent_client_id'] as String,
      agentDisplayName: json['agent_display_name'] as String? ??
          json['agent_client_id'] as String,
      agentModel: json['agent_model'] as String?,
      agentVersion: json['agent_version'] as String?,
      systemId: json['system_id'] as String? ?? 'kepler',
      systemDisplayName:
          json['system_display_name'] as String? ?? 'Kepler Ogrenci Bilgi Sistemi',
      actionName: json['action'] as String,
      actionDisplayName:
          json['action_display_name'] as String? ?? json['action'] as String,
      actionDescription: json['action_description'] as String?,
      riskTier: RiskTier.fromString(json['risk_tier'] as String? ?? 'medium'),
      resource: (json['resource'] as Map?)?.cast<String, dynamic>() ??
          const <String, dynamic>{},
      resourceSummary: json['resource_summary'] as String?,
      bindingMessage: json['binding_message'] as String,
      requestedScopes:
          ((json['requested_scopes'] ?? json['scope']) as List?)?.cast<String>() ?? const [],
      maxUses: (json['max_uses'] as num?)?.toInt() ?? 1,
      duration: Duration(
          seconds: (json['duration_seconds'] as num?)?.toInt() ?? 300),
      createdAt: DateTime.parse(json['created_at'] as String),
      expiresAt: DateTime.parse(json['expires_at'] as String),
      status: json['status'] as String?,
    );
  }
}
