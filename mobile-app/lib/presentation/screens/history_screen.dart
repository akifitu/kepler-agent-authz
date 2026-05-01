import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../application/history/history_controller.dart';
import '../../core/strings_tr.dart';
import '../widgets/empty_state.dart';
import '../widgets/history_tile.dart';

class HistoryScreen extends ConsumerWidget {
  const HistoryScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final state = ref.watch(historyControllerProvider);
    return Scaffold(
      appBar: AppBar(title: const Text(Strings.historyTitle)),
      body: RefreshIndicator(
        onRefresh: () =>
            ref.read(historyControllerProvider.notifier).refresh(),
        child: Builder(builder: (_) {
          if (state.loading && state.entries.isEmpty) {
            return const Center(child: CircularProgressIndicator());
          }
          if (state.entries.isEmpty) {
            return ListView(
              physics: const AlwaysScrollableScrollPhysics(),
              children: const [
                SizedBox(height: 200),
                EmptyState(
                  icon: Icons.history,
                  title: Strings.historyEmpty,
                ),
              ],
            );
          }
          return ListView.builder(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.symmetric(vertical: 8),
            itemCount: state.entries.length,
            itemBuilder: (_, i) => HistoryTile(entry: state.entries[i]),
          );
        }),
      ),
    );
  }
}
