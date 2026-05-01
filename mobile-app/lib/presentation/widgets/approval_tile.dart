import 'package:flutter/material.dart';

import '../../domain/approval_request.dart';
import 'risk_badge.dart';

class ApprovalTile extends StatelessWidget {
  const ApprovalTile({
    super.key,
    required this.request,
    required this.onTap,
  });

  final ApprovalRequest request;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final ttl = request.timeToLive;
    final ttlText = ttl.isNegative
        ? 'Süresi dolmuş'
        : '${ttl.inMinutes}:${(ttl.inSeconds % 60).toString().padLeft(2, '0')} kaldı';
    final scopeText = request.requestedScopes.isEmpty
        ? 'Ek izin yok'
        : request.requestedScopes.join(', ');

    return Card(
      margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Expanded(
                    child: Text(
                      request.actionDisplayName,
                      style: theme.textTheme.titleMedium
                          ?.copyWith(fontWeight: FontWeight.w700),
                    ),
                  ),
                  RiskBadge(tier: request.riskTier, compact: true),
                ],
              ),
              const SizedBox(height: 4),
              Text(
                '${request.agentDisplayName} • ${request.systemDisplayName}',
                style: theme.textTheme.bodyMedium?.copyWith(
                  color: theme.colorScheme.onSurfaceVariant,
                ),
              ),
              const SizedBox(height: 8),
              Text(
                scopeText,
                style: theme.textTheme.bodySmall,
              ),
              const SizedBox(height: 12),
              Row(
                children: [
                  Icon(Icons.schedule,
                      size: 14,
                      color: theme.colorScheme.onSurfaceVariant),
                  const SizedBox(width: 4),
                  Text(
                    ttlText,
                    style: theme.textTheme.labelSmall?.copyWith(
                      color: theme.colorScheme.onSurfaceVariant,
                    ),
                  ),
                  const Spacer(),
                  Icon(Icons.chevron_right,
                      color: theme.colorScheme.onSurfaceVariant),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}
