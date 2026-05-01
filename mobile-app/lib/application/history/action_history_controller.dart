import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/errors.dart';
import '../../domain/agent_action_history_item.dart';
import '../../infrastructure/api/auth_server_api.dart';
import '../auth/auth_controller.dart';
import '../auth/auth_state.dart';
import '../providers.dart';

class ActionHistoryState {
  const ActionHistoryState({
    this.items = const [],
    this.loading = false,
    this.error,
  });

  final List<AgentActionHistoryItem> items;
  final bool loading;
  final Object? error;

  ActionHistoryState copyWith({
    List<AgentActionHistoryItem>? items,
    bool? loading,
    Object? error,
    bool clearError = false,
  }) {
    return ActionHistoryState(
      items: items ?? this.items,
      loading: loading ?? this.loading,
      error: clearError ? null : (error ?? this.error),
    );
  }
}

class ActionHistoryController extends StateNotifier<ActionHistoryState> {
  ActionHistoryController({
    required this.ref,
    required AuthServerApi api,
    required String sessionToken,
  })  : _api = api,
        _sessionToken = sessionToken,
        super(const ActionHistoryState(loading: true)) {
    // ignore: discarded_futures
    refresh();
  }

  final Ref ref;
  final AuthServerApi _api;
  final String _sessionToken;

  Future<void> refresh() async {
    state = state.copyWith(loading: true, clearError: true);
    try {
      final items = await _api.fetchActionHistory(sessionToken: _sessionToken);
      state = ActionHistoryState(items: items, loading: false);
    } catch (e) {
      if (e is AuthFailure && e.statusCode == 401) {
        await ref.read(authControllerProvider.notifier).markExpired();
      }
      state = state.copyWith(loading: false, error: e);
    }
  }
}

final actionHistoryControllerProvider =
    StateNotifierProvider.autoDispose<ActionHistoryController, ActionHistoryState>((ref) {
  final auth = ref.watch(authControllerProvider);
  if (auth is! AuthReady) {
    throw StateError('action_history_requires_auth_ready');
  }
  return ActionHistoryController(
    ref: ref,
    api: ref.watch(authServerApiProvider),
    sessionToken: auth.session.sessionToken,
  );
});
