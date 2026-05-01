import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:logging/logging.dart';

import '../../core/errors.dart';
import '../../domain/approval_request.dart';
import '../../domain/decision.dart';
import '../../domain/history_entry.dart';
import '../../infrastructure/api/auth_server_api.dart';
import '../../infrastructure/biometric/biometric_gate.dart';
import '../../infrastructure/biometric/pin_store.dart';
import '../../infrastructure/history/history_repository.dart';
import '../../infrastructure/keystore/ed25519_signer.dart';
import 'inbox_controller.dart';
import '../auth/auth_controller.dart';
import '../auth/auth_state.dart';
import '../grants/active_grants_controller.dart';
import '../history/action_history_controller.dart';
import '../providers.dart';

/// Onay detayı + karar gönderme state'i.
class DetailState {
  const DetailState({
    this.request,
    this.loading = true,
    this.error,
    this.submitting = false,
    this.submitted = false,
    this.submittedKind,
  });

  final ApprovalRequest? request;
  final bool loading;
  final Object? error;
  final bool submitting;
  final bool submitted;
  final DecisionKind? submittedKind;

  DetailState copyWith({
    ApprovalRequest? request,
    bool? loading,
    Object? error,
    bool clearError = false,
    bool? submitting,
    bool? submitted,
    DecisionKind? submittedKind,
  }) =>
      DetailState(
        request: request ?? this.request,
        loading: loading ?? this.loading,
        error: clearError ? null : (error ?? this.error),
        submitting: submitting ?? this.submitting,
        submitted: submitted ?? this.submitted,
        submittedKind: submittedKind ?? this.submittedKind,
      );
}

/// Tek bir approval isteğini fetch eder ve karar submit eder.
class DetailController extends StateNotifier<DetailState> {
  DetailController({
    required this.ref,
    required AuthServerApi api,
    required Ed25519Signer signer,
    required BiometricGate biometric,
    required PinStore pinStore,
    required HistoryRepository history,
    required String sessionToken,
    required String deviceId,
    required String authReqId,
  })  : _api = api,
        _signer = signer,
        _biometric = biometric,
        _pinStore = pinStore,
        _history = history,
        _sessionToken = sessionToken,
        _deviceId = deviceId,
        _authReqId = authReqId,
        _log = Logger('DetailController'),
        super(const DetailState()) {
    // ignore: discarded_futures
    _fetch();
  }

  final Ref ref;
  final AuthServerApi _api;
  final Ed25519Signer _signer;
  final BiometricGate _biometric;
  final PinStore _pinStore;
  final HistoryRepository _history;
  final String _sessionToken;
  final String _deviceId;
  final String _authReqId;
  final Logger _log;

  Future<void> _fetch() async {
    state = state.copyWith(loading: true, clearError: true);
    try {
      final req = await _api.fetchApproval(
        sessionToken: _sessionToken,
        authReqId: _authReqId,
      );
      state = state.copyWith(request: req, loading: false);
    } on ExpiredApprovalFailure catch (e) {
      state = state.copyWith(loading: false, error: e);
    } on AuthFailure catch (e) {
      if (e.statusCode == 401) {
        await ref.read(authControllerProvider.notifier).markExpired();
      }
      state = state.copyWith(loading: false, error: e);
    } catch (e) {
      state = state.copyWith(loading: false, error: e);
    }
  }

  /// Approve veya deny et. [authenticatedBy] = `biometric` veya `pin`.
  Future<void> submit({
    required DecisionKind decision,
    required AuthMethod authenticatedBy,
  }) async {
    final req = state.request;
    if (req == null) return;
    if (req.isExpired) {
      state = state.copyWith(
        error: const ExpiredApprovalFailure('expired'),
      );
      return;
    }
    state = state.copyWith(submitting: true, clearError: true);
    try {
      final signed = await _signer.sign(
        request: req,
        decision: decision,
        deviceId: _deviceId,
        approvedAt: DateTime.now().toUtc(),
      );
      await _api.submitDecision(
        sessionToken: _sessionToken,
        decision: signed,
      );
      await _history.record(
        HistoryEntry(
          authReqId: req.authReqId,
          decidedAt: signed.submittedAt,
          decision: decision,
          agentDisplayName: req.agentDisplayName,
          actionName: req.actionName,
          actionDisplayName: req.actionDisplayName,
          riskTier: req.riskTier,
          bindingMessage: req.bindingMessage,
          resource: req.resource,
        ),
      );
      // Yeni onay kararı server-side grant ve action history listelerini de
      // değiştirir; sekmeler arasında stale state kalmaması için anında yenile.
      // ignore: discarded_futures
      ref.read(inboxControllerProvider.notifier).refresh();
      // ignore: discarded_futures
      ref.read(activeGrantsControllerProvider.notifier).refresh();
      // ignore: discarded_futures
      ref.read(actionHistoryControllerProvider.notifier).refresh();
      state = state.copyWith(
        submitting: false,
        submitted: true,
        submittedKind: decision,
      );
      _log.info('decision submitted: $decision via ${authenticatedBy.name}');
    } on ExpiredApprovalFailure catch (e) {
      state = state.copyWith(submitting: false, error: e);
    } on AuthFailure catch (e) {
      if (e.statusCode == 401) {
        await ref.read(authControllerProvider.notifier).markExpired();
      }
      state = state.copyWith(submitting: false, error: e);
    } catch (e, st) {
      _log.severe('submit failed', e, st);
      state = state.copyWith(submitting: false, error: e);
    }
  }

  Future<bool> authenticateBiometric() async {
    final avail = await _biometric.availability();
    if (!avail.canUse) return false;
    return _biometric.authenticate(
      reason: 'Kararını imzalamak için cihazını doğrula',
    );
  }

  Future<bool> authenticatePin(String pin) => _pinStore.verify(pin);

  Future<bool> isPinConfigured() => _pinStore.isSet();

  Future<void> setPin(String pin) => _pinStore.setPin(pin);

  Future<BiometricAvailability> biometricAvailability() =>
      _biometric.availability();

  void dismissError() {
    state = state.copyWith(clearError: true);
  }
}

enum AuthMethod { biometric, pin }

/// Family provider: her auth_req_id için ayrı controller.
final detailControllerProvider = StateNotifierProvider.autoDispose
    .family<DetailController, DetailState, String>((ref, authReqId) {
  final auth = ref.watch(authControllerProvider);
  if (auth is! AuthReady) {
    throw StateError('detail_requires_auth_ready');
  }
  return DetailController(
    ref: ref,
    api: ref.watch(authServerApiProvider),
    signer: ref.watch(signerProvider),
    biometric: ref.watch(biometricGateProvider),
    pinStore: ref.watch(pinStoreProvider),
    history: ref.watch(historyRepositoryProvider),
    sessionToken: auth.session.sessionToken,
    deviceId: auth.device.deviceId,
    authReqId: authReqId,
  );
});
