import 'decision.dart';
import 'risk_tier.dart';

/// Kullanıcının verdiği kararların yerel kaydı.
///
/// Tezin "accountability + transparency" argümanı için. Sadece
/// kullanıcının kendi kararları; token/consent gibi server-state
/// burada tutulmaz.
class HistoryEntry {
  const HistoryEntry({
    required this.authReqId,
    required this.decidedAt,
    required this.decision,
    required this.agentDisplayName,
    required this.actionName,
    required this.actionDisplayName,
    required this.riskTier,
    required this.bindingMessage,
    required this.resource,
    this.expired = false,
    this.serverAccepted = true,
  });

  final String authReqId;
  final DateTime decidedAt;
  final DecisionKind decision;
  final String agentDisplayName;
  final String actionName;
  final String actionDisplayName;
  final RiskTier riskTier;
  final String bindingMessage;
  final Map<String, dynamic> resource;

  /// Karar verirken istek zaten expired olmuşsa true.
  final bool expired;

  /// Auth Server imzayı kabul etti mi.
  final bool serverAccepted;

  HistoryEntry copyWith({
    bool? expired,
    bool? serverAccepted,
  }) =>
      HistoryEntry(
        authReqId: authReqId,
        decidedAt: decidedAt,
        decision: decision,
        agentDisplayName: agentDisplayName,
        actionName: actionName,
        actionDisplayName: actionDisplayName,
        riskTier: riskTier,
        bindingMessage: bindingMessage,
        resource: resource,
        expired: expired ?? this.expired,
        serverAccepted: serverAccepted ?? this.serverAccepted,
      );
}
