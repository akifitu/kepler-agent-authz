import 'package:flutter_test/flutter_test.dart';
import 'package:kepler_mobile_approver/domain/decision.dart';

void main() {
  test('SignedDecision.toJson tam payload üretir', () {
    final d = SignedDecision(
      authReqId: 'r1',
      decision: DecisionKind.approved,
      ts: DateTime.utc(2026, 4, 18, 9, 1, 30).toIso8601String(),
      deviceId: 'dev-1',
      signatureBase64Url: 'sig',
    );
    final json = d.toJson();
    expect(d.authReqId, 'r1');
    expect(json['decision'], 'approve');
    expect(json['device_id'], 'dev-1');
    expect(json['ts'], startsWith('2026-04-18T09:01:30'));
    expect(json['signature'], 'sig');
    expect(json['signature_alg'], 'Ed25519');
  });
}
