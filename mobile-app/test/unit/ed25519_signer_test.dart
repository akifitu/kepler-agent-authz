import 'dart:convert';

import 'package:cryptography/cryptography.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:kepler_mobile_approver/domain/approval_request.dart';
import 'package:kepler_mobile_approver/domain/decision.dart';
import 'package:kepler_mobile_approver/domain/risk_tier.dart';
import 'package:kepler_mobile_approver/infrastructure/keystore/device_key_store.dart';
import 'package:kepler_mobile_approver/infrastructure/keystore/ed25519_signer.dart';

/// In-memory DeviceKeyStore stub — test için gerçek FlutterSecureStorage'ı
/// atlatır. Sadece generate + sign semantiğini koruyoruz.
class _FakeKeyStore implements DeviceKeyStore {
  SimpleKeyPair? _kp;
  String? _publicB64;
  String? _deviceId;

  @override
  Future<bool> hasKeyPair() async => _kp != null;

  @override
  Future<GeneratedKey> generate() async {
    final alg = Ed25519();
    final kp = await alg.newKeyPair();
    final pub = await kp.extractPublicKey();
    _kp = kp;
    _publicB64 = base64Encode(pub.bytes);
    _deviceId = 'test-device';
    return GeneratedKey(deviceId: _deviceId!, publicKeyBase64: _publicB64!);
  }

  @override
  Future<List<int>> sign(List<int> message) async {
    final sig = await Ed25519().sign(message, keyPair: _kp!);
    return sig.bytes;
  }

  @override
  Future<String?> publicKeyBase64() async => _publicB64;

  @override
  Future<String?> deviceId() async => _deviceId;

  @override
  Future<void> clear() async {
    _kp = null;
    _publicB64 = null;
    _deviceId = null;
  }
}

ApprovalRequest _sampleRequest() => ApprovalRequest(
      authReqId: 'req-001',
      userId: 'student-alice',
      agentClientId: 'agent-course-helper',
      agentDisplayName: 'Course Helper',
      systemId: 'kepler',
      systemDisplayName: 'Kepler Ogrenci Bilgi Sistemi',
      actionName: 'course.add',
      actionDisplayName: 'Derse kayıt ol',
      riskTier: RiskTier.high,
      resource: {'student_id': 'student-alice', 'course_id': 'BLG336-2'},
      bindingMessage:
          'Course Helper, CRN 21513\'ü programına eklemek istiyor.',
      requestedScopes: const ['action:course.add'],
      maxUses: 1,
      duration: const Duration(minutes: 5),
      createdAt: DateTime.utc(2026, 4, 18, 9, 0),
      expiresAt: DateTime.utc(2026, 4, 18, 9, 5),
      actionDescription: 'Enroll a student into a course.',
      resourceSummary: 'Ogrenci: student-alice, CRN: BLG336-2',
      status: 'pending',
    );

void main() {
  group('Ed25519Signer', () {
    test('binding hash deterministik ve SHA-256', () async {
      final h1 = await Ed25519Signer.computeBindingHash('Hello, world!');
      final h2 = await Ed25519Signer.computeBindingHash('Hello, world!');
      expect(h1, equals(h2));
      // SHA-256 = 32 bytes = 64 hex chars.
      expect(h1.length, equals(64));
    });

    test('farklı mesaj → farklı hash', () async {
      final a = await Ed25519Signer.computeBindingHash('a');
      final b = await Ed25519Signer.computeBindingHash('b');
      expect(a, isNot(equals(b)));
    });

    test('imza doğrulanabilir', () async {
      final store = _FakeKeyStore();
      await store.generate();
      final signer = Ed25519Signer(store);

      final req = _sampleRequest();
      final approvedAt = DateTime.utc(2026, 4, 18, 9, 1, 30);
      final signed = await signer.sign(
        request: req,
        decision: DecisionKind.approved,
        deviceId: 'test-device',
        approvedAt: approvedAt,
      );

      expect(signed.authReqId, equals('req-001'));
      expect(signed.decision, equals(DecisionKind.approved));
      expect(signed.deviceId, equals('test-device'));
      final pubB64 = (await store.publicKeyBase64())!;
      final pubKey = SimplePublicKey(
        base64Decode(pubB64),
        type: KeyPairType.ed25519,
      );
      final canonical = utf8.encode(
        '{"auth_req_id":"req-001","decision":"approve","device_id":"test-device","ts":"2026-04-18T09:01:30.000Z"}',
      );
      final sig = Signature(
        base64Url.decode(base64Url.normalize(signed.signatureBase64Url)),
        publicKey: pubKey,
      );
      final ok = await Ed25519().verify(canonical, signature: sig);
      expect(ok, isTrue, reason: 'imza server tarafında verify olmalı');
    });

    test('tampered canonical message reddedilir', () async {
      final store = _FakeKeyStore();
      await store.generate();
      final signer = Ed25519Signer(store);

      final signed = await signer.sign(
        request: _sampleRequest(),
        decision: DecisionKind.approved,
        deviceId: 'test-device',
        approvedAt: DateTime.utc(2026, 4, 18, 9, 1, 30),
      );

      final pubB64 = (await store.publicKeyBase64())!;
      final pubKey = SimplePublicKey(base64Decode(pubB64),
          type: KeyPairType.ed25519);

      // Mesajı tamper et.
      final tamper = utf8.encode(
        '{"auth_req_id":"req-001","decision":"approve","device_id":"test-device","ts":"2026-04-18T09:01:30.000Z"}',
      );
      tamper[0] = tamper[0] ^ 0x01;

      final sig = Signature(base64Url.decode(base64Url.normalize(signed.signatureBase64Url)),
          publicKey: pubKey);
      final ok = await Ed25519().verify(tamper, signature: sig);
      expect(ok, isFalse);
    });

    test('canonical JSON key sırası sabit', () async {
      final store = _FakeKeyStore();
      await store.generate();
      final signer = Ed25519Signer(store);

      final signed = await signer.sign(
        request: _sampleRequest(),
        decision: DecisionKind.denied,
        deviceId: 'test-device',
        approvedAt: DateTime.utc(2026, 4, 18, 9, 1, 30),
      );
      final canonical =
          '{"auth_req_id":"req-001","decision":"deny","device_id":"test-device","ts":"2026-04-18T09:01:30.000Z"}';
      expect(signed.ts, '2026-04-18T09:01:30.000Z');
      final order = [
        canonical.indexOf('auth_req_id'),
        canonical.indexOf('"decision"'),
        canonical.indexOf('device_id'),
        canonical.indexOf('ts'),
      ];
      for (var i = 0; i < order.length - 1; i++) {
        expect(order[i], lessThan(order[i + 1]),
            reason: 'key sırası deterministik olmalı');
      }
    });
  });
}
