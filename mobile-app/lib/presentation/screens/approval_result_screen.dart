import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../core/strings_tr.dart';

class ApprovalResultScreen extends StatelessWidget {
  const ApprovalResultScreen({super.key, required this.approved});
  final bool approved;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final icon = approved ? Icons.check_circle : Icons.cancel;
    final color = approved ? Colors.green : Colors.red;
    final title = approved
        ? Strings.resultApprovedTitle
        : Strings.resultDeniedTitle;
    final body =
        approved ? Strings.resultApprovedBody : Strings.resultDeniedBody;

    return Scaffold(
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const Spacer(),
              Icon(icon, size: 96, color: color),
              const SizedBox(height: 24),
              Text(
                title,
                textAlign: TextAlign.center,
                style: theme.textTheme.headlineMedium,
              ),
              const SizedBox(height: 12),
              Text(
                body,
                textAlign: TextAlign.center,
                style: theme.textTheme.bodyLarge?.copyWith(
                  color: theme.colorScheme.onSurfaceVariant,
                ),
              ),
              const Spacer(),
              FilledButton(
                onPressed: () => context.go('/inbox'),
                child: const Text(Strings.closeLabel),
              ),
              const SizedBox(height: 8),
              TextButton(
                onPressed: () => context.go('/inbox/history'),
                child: const Text(Strings.historyTitle),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
