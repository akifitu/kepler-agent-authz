import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/errors.dart';
import '../../domain/active_grant.dart';
import '../../infrastructure/api/auth_server_api.dart';
import '../auth/auth_controller.dart';
import '../auth/auth_state.dart';
import '../providers.dart';

class ActiveGrantsState {
  const ActiveGrantsState({
    this.items = const [],
    this.loading = false,
    this.error,
    this.revokingId,
  });

  final List<ActiveGrant> items;
  final bool loading;
  final Object? error;
  final String? revokingId;

  ActiveGrantsState copyWith({
    List<ActiveGrant>? items,
    bool? loading,
    Object? error,
    bool clearError = false,
    String? revokingId,
  }) {
    return ActiveGrantsState(
      items: items ?? this.items,
      loading: loading ?? this.loading,
      error: clearError ? null : (error ?? this.error),
      revokingId: revokingId,
    );
  }
}

class ActiveGrantsController extends StateNotifier<ActiveGrantsState> {
  ActiveGrantsController({
    required this.ref,
    required AuthServerApi api,
    required String sessionToken,
  })  : _api = api,
        _sessionToken = sessionToken,
        super(const ActiveGrantsState(loading: true)) {
    // ignore: discarded_futures
    refresh();
  }

  final Ref ref;
  final AuthServerApi _api;
  final String _sessionToken;

  Future<void> refresh() async {
    state = state.copyWith(loading: true, clearError: true, revokingId: null);
    try {
      final items = await _api.fetchActiveGrants(sessionToken: _sessionToken);
      state = ActiveGrantsState(items: items, loading: false);
    } catch (e) {
      if (e is AuthFailure && e.statusCode == 401) {
        await ref.read(authControllerProvider.notifier).markExpired();
      }
      state = state.copyWith(loading: false, error: e, revokingId: null);
    }
  }

  Future<void> revoke(String consentId) async {
    state = state.copyWith(revokingId: consentId, clearError: true);
    try {
      await _api.revokeGrant(sessionToken: _sessionToken, consentId: consentId);
      state = state.copyWith(
        items: state.items.where((item) => item.consentId != consentId).toList(growable: false),
        revokingId: null,
      );
    } catch (e) {
      if (e is AuthFailure && e.statusCode == 401) {
        await ref.read(authControllerProvider.notifier).markExpired();
      }
      state = state.copyWith(error: e, revokingId: null);
    }
  }
}

final activeGrantsControllerProvider =
    StateNotifierProvider.autoDispose<ActiveGrantsController, ActiveGrantsState>((ref) {
  final auth = ref.watch(authControllerProvider);
  if (auth is! AuthReady) {
    throw StateError('active_grants_requires_auth_ready');
  }
  return ActiveGrantsController(
    ref: ref,
    api: ref.watch(authServerApiProvider),
    sessionToken: auth.session.sessionToken,
  );
});
