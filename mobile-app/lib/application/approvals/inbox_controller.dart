import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:logging/logging.dart';

import '../../core/errors.dart';
import '../../domain/approval_request.dart';
import '../../infrastructure/api/auth_server_api.dart';
import '../../infrastructure/push/long_polling_transport.dart';
import '../auth/auth_controller.dart';
import '../auth/auth_state.dart';
import '../providers.dart';

class InboxState {
  const InboxState({
    required this.items,
    required this.loading,
    this.error,
  });

  const InboxState.empty()
      : items = const [],
        loading = false,
        error = null;

  final List<ApprovalRequest> items;
  final bool loading;
  final Object? error;

  InboxState copyWith({
    List<ApprovalRequest>? items,
    bool? loading,
    Object? error,
    bool clearError = false,
  }) =>
      InboxState(
        items: items ?? this.items,
        loading: loading ?? this.loading,
        error: clearError ? null : (error ?? this.error),
      );
}

/// Approval inbox'ı yönetir. Long-polling transport'unu başlatır,
/// gelen her batch'i state'e yansıtır.
class InboxController extends StateNotifier<InboxState> {
  InboxController({
    required this.ref,
    required AuthServerApi api,
    required String sessionToken,
  })  : _api = api,
        _sessionToken = sessionToken,
        _log = Logger('InboxController'),
        super(const InboxState.empty()) {
    _start();
  }

  final Ref ref;
  final AuthServerApi _api;
  final String _sessionToken;
  final Logger _log;

  LongPollingTransport? _transport;
  StreamSubscription<List<ApprovalRequest>>? _sub;

  void _start() {
    state = state.copyWith(loading: true, clearError: true);
    _transport = LongPollingTransport(
      api: _api,
      sessionToken: _sessionToken,
    );
    _sub = _transport!.stream.listen(
      (items) {
        // Server authoritative: gelen liste mevcut inbox'ı tamamen
        // replace eder (expired olanlar server tarafında zaten düşer).
        state = InboxState(items: items, loading: false);
      },
      onError: (Object e, StackTrace st) {
        _log.warning('inbox error: $e');
        if (e is AuthFailure && e.statusCode == 401) {
          ref.read(authControllerProvider.notifier).markExpired();
        }
        state = state.copyWith(loading: false, error: e);
      },
    );
    _transport!.start();
  }

  /// Manuel tek seferlik fetch — pull-to-refresh için.
  Future<void> refresh() async {
    state = state.copyWith(loading: true, clearError: true);
    try {
      final items = await _api.pollInbox(
        sessionToken: _sessionToken,
        wait: 0,
      );
      state = InboxState(items: items, loading: false);
    } catch (e) {
      if (e is AuthFailure && e.statusCode == 401) {
        await ref.read(authControllerProvider.notifier).markExpired();
      }
      state = state.copyWith(loading: false, error: e);
    }
  }

  @override
  void dispose() {
    _sub?.cancel();
    _transport?.stop();
    super.dispose();
  }
}

/// Sadece AuthReady iken alive.
final inboxControllerProvider =
    StateNotifierProvider.autoDispose<InboxController, InboxState>((ref) {
  final auth = ref.watch(authControllerProvider);
  if (auth is! AuthReady) {
    throw StateError('inbox_requires_auth_ready');
  }
  return InboxController(
    ref: ref,
    api: ref.watch(authServerApiProvider),
    sessionToken: auth.session.sessionToken,
  );
});
