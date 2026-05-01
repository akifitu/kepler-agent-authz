import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../domain/history_entry.dart';
import '../../infrastructure/history/history_repository.dart';
import '../providers.dart';

class HistoryState {
  const HistoryState({this.entries = const [], this.loading = false});
  final List<HistoryEntry> entries;
  final bool loading;

  HistoryState copyWith({List<HistoryEntry>? entries, bool? loading}) =>
      HistoryState(
        entries: entries ?? this.entries,
        loading: loading ?? this.loading,
      );
}

class HistoryController extends StateNotifier<HistoryState> {
  HistoryController(this._repo) : super(const HistoryState(loading: true)) {
    // ignore: discarded_futures
    refresh();
  }

  final HistoryRepository _repo;

  Future<void> refresh() async {
    state = state.copyWith(loading: true);
    final items = await _repo.recent();
    state = HistoryState(entries: items, loading: false);
  }

  Future<void> clear() async {
    await _repo.clear();
    state = const HistoryState(entries: [], loading: false);
  }
}

final historyControllerProvider =
    StateNotifierProvider<HistoryController, HistoryState>(
  (ref) => HistoryController(ref.watch(historyRepositoryProvider)),
);
