import 'package:dio/dio.dart';

import '../../core/config.dart';
import '../../core/errors.dart';
import '../../domain/active_grant.dart';
import '../../domain/agent_action_history_item.dart';
import '../../domain/approval_request.dart';
import '../../domain/decision.dart';
import '../../domain/device_identity.dart';
import '../../domain/history_entry.dart';
import '../../domain/risk_tier.dart';
import '../../domain/user_session.dart';
import 'dio_client.dart';

/// Auth Server ile konuşan tek port. Mobile uygulamasının Auth Server'a
/// açtığı bütün uçlar burada.
class AuthServerApi {
  AuthServerApi(this._client);

  final DioClient _client;

  // ── Auth ───────────────────────────────────────────────────────────────────

  /// Kullanıcı adı + şifre ile giriş. Auth Server mobile-only scope'lu bir
  /// session token döner.
  Future<UserSession> login({
    required String username,
    required String password,
  }) async {
    final dio = _client.anonymous();
    try {
      final resp = await dio.post<Map<String, dynamic>>(
        '/v1/mobile/login',
        data: {'username': username, 'password': password},
      );
      return UserSession.fromJson(resp.data!);
    } on DioException catch (e) {
      throw _unwrap(e);
    }
  }

  Future<void> logout({required String sessionToken}) async {
    final dio = _client.authorized(sessionToken);
    try {
      await dio.post<void>('/v1/mobile/logout');
    } on DioException catch (e) {
      throw _unwrap(e);
    }
  }

  // ── Device ─────────────────────────────────────────────────────────────────

  Future<void> registerDevice({
    required String sessionToken,
    required DeviceIdentity identity,
  }) async {
    final dio = _client.authorized(sessionToken);
    try {
      await dio.post<void>(
        '/v1/mobile/register-device',
        data: identity.toJson(),
      );
    } on DioException catch (e) {
      throw _unwrap(e);
    }
  }

  Future<void> revokeDevice({
    required String sessionToken,
    required String deviceId,
  }) async {
    final dio = _client.authorized(sessionToken);
    try {
      await dio.delete<void>('/v1/mobile/devices/$deviceId');
    } on DioException catch (e) {
      throw _unwrap(e);
    }
  }

  // ── Inbox & approvals ──────────────────────────────────────────────────────

  /// Long-polling: server [wait] saniyeye kadar bekler, yeni istek
  /// olmazsa boş liste döner.
  Future<List<ApprovalRequest>> pollInbox({
    required String sessionToken,
    int wait = AppConfig.inboxPollWaitSeconds,
    CancelToken? cancelToken,
  }) async {
    final dio = _client.authorized(sessionToken);
    try {
      final resp = await dio.get<Map<String, dynamic>>(
        '/v1/mobile/inbox',
        queryParameters: {'wait': wait},
        cancelToken: cancelToken,
        options: Options(
          // Long-polling: sunucu bekleyebilir, receive timeout'u esnet.
          receiveTimeout: Duration(seconds: wait + 10),
        ),
      );
      final items =
          (resp.data!['items'] as List).cast<Map<String, dynamic>>();
      return items.map(ApprovalRequest.fromJson).toList(growable: false);
    } on DioException catch (e) {
      if (CancelToken.isCancel(e)) {
        return const [];
      }
      throw _unwrap(e);
    }
  }

  Future<ApprovalRequest> fetchApproval({
    required String sessionToken,
    required String authReqId,
  }) async {
    final dio = _client.authorized(sessionToken);
    try {
      final resp = await dio.get<Map<String, dynamic>>(
        '/v1/approvals/$authReqId',
      );
      return ApprovalRequest.fromJson(resp.data!);
    } on DioException catch (e) {
      throw _unwrap(e);
    }
  }

  Future<void> submitDecision({
    required String sessionToken,
    required SignedDecision decision,
  }) async {
    final dio = _client.authorized(sessionToken);
    try {
      await dio.post<void>(
        '/v1/approvals/${decision.authReqId}/decision',
        data: decision.toJson(),
      );
    } on DioException catch (e) {
      throw _unwrap(e);
    }
  }

  // ── History ───────────────────────────────────────────────────────────────

  Future<List<ActiveGrant>> fetchActiveGrants({
    required String sessionToken,
  }) async {
    final dio = _client.authorized(sessionToken);
    try {
      final resp = await dio.get<Map<String, dynamic>>('/v1/mobile/grants');
      final items = (resp.data!['items'] as List).cast<Map<String, dynamic>>();
      return items.map(ActiveGrant.fromJson).toList(growable: false);
    } on DioException catch (e) {
      throw _unwrap(e);
    }
  }

  Future<void> revokeGrant({
    required String sessionToken,
    required String consentId,
  }) async {
    final dio = _client.authorized(sessionToken);
    try {
      await dio.post<void>('/v1/mobile/grants/$consentId/revoke');
    } on DioException catch (e) {
      throw _unwrap(e);
    }
  }

  Future<List<AgentActionHistoryItem>> fetchActionHistory({
    required String sessionToken,
    int limit = 100,
  }) async {
    final dio = _client.authorized(sessionToken);
    try {
      final resp = await dio.get<Map<String, dynamic>>(
        '/v1/mobile/history',
        queryParameters: {'limit': limit},
      );
      final items = (resp.data!['items'] as List).cast<Map<String, dynamic>>();
      return items
          .map(AgentActionHistoryItem.fromJson)
          .toList(growable: false);
    } on DioException catch (e) {
      throw _unwrap(e);
    }
  }

  /// Auth Server'daki authoritative history. Yerel DB ile eşleştirmek
  /// için. Network yoksa yerele düşeriz.
  Future<List<HistoryEntry>> fetchHistory({
    required String sessionToken,
  }) async {
    final dio = _client.authorized(sessionToken);
    try {
      final resp = await dio.get<Map<String, dynamic>>('/v1/mobile/history');
      final items =
          (resp.data!['items'] as List).cast<Map<String, dynamic>>();
      return items
          .map(_historyFromJson)
          .whereType<HistoryEntry>()
          .toList(growable: false);
    } on DioException catch (e) {
      throw _unwrap(e);
    }
  }

  Future<void> revokeConsent({
    required String sessionToken,
    required String consentId,
  }) async {
    final dio = _client.authorized(sessionToken);
    try {
      await dio.post<void>('/v1/consents/$consentId/revoke');
    } on DioException catch (e) {
      throw _unwrap(e);
    }
  }

  // ── Helpers ───────────────────────────────────────────────────────────────

  HistoryEntry? _historyFromJson(Map<String, dynamic> json) {
    final happenedAt = json['happened_at'];
    final action = json['action'];
    if (happenedAt is! String || action is! String) {
      return null;
    }
    return HistoryEntry(
      authReqId: json['request_id'] as String? ?? json['event_id'] as String? ?? action,
      decidedAt: DateTime.parse(happenedAt),
      decision: (json['result'] as String? ?? 'success') == 'success'
          ? DecisionKind.approved
          : DecisionKind.denied,
      agentDisplayName: json['agent_display_name'] as String? ?? 'agent',
      actionName: action,
      actionDisplayName:
          json['action_display_name'] as String? ?? action,
      riskTier: RiskTier.low,
      bindingMessage: json['action_description'] as String? ?? '',
      resource: (json['resource'] as Map?)?.cast<String, dynamic>() ??
          const <String, dynamic>{},
      serverAccepted: (json['result'] as String? ?? 'success') == 'success',
    );
  }

  Object _unwrap(DioException e) {
    if (e.error is AppFailure) return e.error as AppFailure;
    return NetworkFailure(e.message ?? 'network_error');
  }
}
