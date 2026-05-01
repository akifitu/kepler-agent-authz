import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../../core/strings_tr.dart';
import '../../domain/decision.dart';
import '../../domain/history_entry.dart';
import 'risk_badge.dart';

class HistoryTile extends StatelessWidget {
  const HistoryTile({super.key, required this.entry});
  final HistoryEntry entry;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final fmt = DateFormat('dd MMM HH:mm', 'tr');
    final approved = entry.decision == DecisionKind.approved;
    final icon = approved ? Icons.check_circle : Icons.cancel;
    final color = approved ? Colors.green : Colors.red;

    return Card(
      margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 4),
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Icon(icon, color: color, size: 28),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Expanded(
                        child: Text(
                          entry.agentDisplayName,
                          style: theme.textTheme.titleSmall
                              ?.copyWith(fontWeight: FontWeight.w700),
                        ),
                      ),
                      RiskBadge(tier: entry.riskTier, compact: true),
                    ],
                  ),
                  const SizedBox(height: 2),
                  Text(
                    entry.actionDisplayName,
                    style: theme.textTheme.bodySmall,
                  ),
                  const SizedBox(height: 6),
                  Row(
                    children: [
                      Text(
                        approved
                            ? Strings.historyApproved
                            : Strings.historyDenied,
                        style: theme.textTheme.labelSmall?.copyWith(
                          color: color,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                      const SizedBox(width: 8),
                      Text('·',
                          style: TextStyle(
                              color: theme.colorScheme.onSurfaceVariant)),
                      const SizedBox(width: 8),
                      Text(
                        fmt.format(entry.decidedAt.toLocal()),
                        style: theme.textTheme.labelSmall?.copyWith(
                          color: theme.colorScheme.onSurfaceVariant,
                        ),
                      ),
                      if (!entry.serverAccepted) ...[
                        const SizedBox(width: 8),
                        const Icon(Icons.warning_amber_rounded,
                            size: 14, color: Colors.orange),
                      ],
                    ],
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
