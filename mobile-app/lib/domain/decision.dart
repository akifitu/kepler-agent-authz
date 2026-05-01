/// Kullanıcının verdiği karar.
enum DecisionKind {
  approved,
  denied;

  String get wireValue => this == approved ? 'approve' : 'deny';
}

/// İmzalanmış karar — Auth Server'a bu yollanır.
class SignedDecision {
  const SignedDecision({
    required this.authReqId,
    required this.decision,
    required this.ts,
    required this.deviceId,
    required this.signatureBase64Url,
    this.signatureAlgorithm = 'Ed25519',
  });

  final String authReqId;
  final DecisionKind decision;
  final String ts;
  final String deviceId;
  final String signatureBase64Url;
  final String signatureAlgorithm;

  DateTime get submittedAt => DateTime.parse(ts);

  Map<String, dynamic> toJson() => {
        'decision': decision.wireValue,
        'device_id': deviceId,
        'ts': ts,
        'signature': signatureBase64Url,
        'signature_alg': signatureAlgorithm,
      };
}
