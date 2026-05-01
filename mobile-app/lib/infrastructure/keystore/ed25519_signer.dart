import 'dart:convert';

import 'package:cryptography/cryptography.dart';

import '../../core/errors.dart';
import '../../domain/approval_request.dart';
import '../../domain/decision.dart';
import 'device_key_store.dart';

/// Karar'ı backend'in beklediği canonical form'a getirip device key ile imzalar.
class Ed25519Signer {
  Ed25519Signer(this._keyStore);
  final DeviceKeyStore _keyStore;

  /// Onaylanmış / reddedilmiş bir karar için imzalı payload üret.
  ///
  /// [approvedAt] açıkça dışarıdan alınır → test edilebilir.
  Future<SignedDecision> sign({
    required ApprovalRequest request,
    required DecisionKind decision,
    required String deviceId,
    required DateTime approvedAt,
  }) async {
    final ts = approvedAt.toUtc().toIso8601String();
    final canonical = _canonicalMessage(
      authReqId: request.authReqId,
      decision: decision,
      deviceId: deviceId,
      ts: ts,
    );
    final canonicalBytes = utf8.encode(canonical);
    final signature = await _keyStore.sign(canonicalBytes);
    return SignedDecision(
      authReqId: request.authReqId,
      decision: decision,
      ts: ts,
      deviceId: deviceId,
      signatureBase64Url: _b64u(signature),
    );
  }

  static Future<String> computeBindingHash(String bindingMessage) async {
    try {
      final hash = await Sha256().hash(utf8.encode(bindingMessage));
      return hash.bytes
          .map((b) => b.toRadixString(16).padLeft(2, '0'))
          .join();
    } catch (e, st) {
      Error.throwWithStackTrace(
        CryptoFailure('binding_hash_failed', cause: e),
        st,
      );
    }
  }

  static String _canonicalMessage({
    required String authReqId,
    required DecisionKind decision,
    required String deviceId,
    required String ts,
  }) {
    final ordered = <String, dynamic>{
      'auth_req_id': authReqId,
      'decision': decision.wireValue,
      'device_id': deviceId,
      'ts': ts,
    };
    return jsonEncode(ordered);
  }

  static String _b64u(List<int> bytes) =>
      base64UrlEncode(bytes).replaceAll('=', '');
}
