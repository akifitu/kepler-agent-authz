import 'package:flutter_test/flutter_test.dart';
import 'package:kepler_mobile_approver/domain/approval_request.dart';
import 'package:kepler_mobile_approver/domain/risk_tier.dart';

void main() {
  group('ApprovalRequest.fromJson', () {
    test('tüm alanları parse eder', () {
      final now = DateTime.utc(2026, 4, 18, 9, 0);
      final req = ApprovalRequest.fromJson({
        'auth_req_id': 'r1',
        'user_id': 'alice',
        'agent_client_id': 'agent-1',
        'agent_display_name': 'Course Helper',
        'system_id': 'kepler',
        'system_display_name': 'Kepler Ogrenci Bilgi Sistemi',
        'action': 'course.add',
        'action_display_name': 'Derse kayıt ol',
        'action_description': 'Enroll a student into a course.',
        'risk_tier': 'high',
        'resource': {'student_id': 'alice', 'course_id': 'C1'},
        'resource_summary': 'Ogrenci: alice, CRN: C1',
        'binding_message': 'test',
        'requested_scopes': ['action:course.add'],
        'max_uses': 1,
        'duration_seconds': 300,
        'created_at': now.toIso8601String(),
        'expires_at': now.add(const Duration(minutes: 5)).toIso8601String(),
      });

      expect(req.authReqId, 'r1');
      expect(req.riskTier, RiskTier.high);
      expect(req.isSingleUse, isTrue);
      expect(req.resource['student_id'], 'alice');
      expect(req.duration.inMinutes, 5);
    });

    test('timeToLive pozitif ve negatif durumlar', () {
      final past = DateTime.now().subtract(const Duration(seconds: 10));
      final req = ApprovalRequest(
        authReqId: 'x',
        userId: 'alice',
        agentClientId: 'a',
        agentDisplayName: 'A',
        systemId: 'kepler',
        systemDisplayName: 'Kepler Ogrenci Bilgi Sistemi',
        actionName: 'course.add',
        actionDisplayName: 'A',
        riskTier: RiskTier.low,
        resource: const {},
        bindingMessage: 'x',
        requestedScopes: const [],
        maxUses: 1,
        duration: const Duration(minutes: 5),
        createdAt: past,
        expiresAt: past,
        status: 'pending',
      );
      expect(req.isExpired, isTrue);
    });
  });

  test('RiskTier.fromString default=medium', () {
    expect(RiskTier.fromString('low'), RiskTier.low);
    expect(RiskTier.fromString('MEDIUM'), RiskTier.medium);
    expect(RiskTier.fromString('high'), RiskTier.high);
    expect(RiskTier.fromString('garbage'), RiskTier.medium);
  });
}
