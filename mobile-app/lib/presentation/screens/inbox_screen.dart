import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../../application/approvals/inbox_controller.dart';
import '../../application/auth/auth_controller.dart';
import '../../application/auth/auth_state.dart';
import '../../application/grants/active_grants_controller.dart';
import '../../application/history/action_history_controller.dart';
import '../../core/errors.dart';
import '../../core/strings_tr.dart';
import '../../domain/active_grant.dart';
import '../../domain/agent_action_history_item.dart';
import 'approval_detail_screen.dart';
import '../widgets/approval_tile.dart';
import '../widgets/empty_state.dart';
import '../widgets/protocol_logo.dart';
import '../widgets/risk_badge.dart';

class InboxScreen extends ConsumerStatefulWidget {
  const InboxScreen({super.key});

  @override
  ConsumerState<InboxScreen> createState() => _InboxScreenState();
}

class _InboxScreenState extends ConsumerState<InboxScreen> {
  int _selectedIndex = 0;

  @override
  Widget build(BuildContext context) {
    final auth = ref.watch(authControllerProvider);
    final ready = auth is AuthReady ? auth : null;
    final displayName = ready?.session.displayName ?? 'Kepler Onay';
    final studentNo = ready?.session.username ?? '';

    return Scaffold(
      body: SafeArea(
        bottom: false,
        child: Column(
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 12, 16, 8),
              child: Row(
                children: [
                  const Padding(
                    padding: EdgeInsets.only(right: 12),
                    child: ProtocolLogo(size: 40),
                  ),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          displayName,
                          style: Theme.of(context).textTheme.titleLarge?.copyWith(
                                fontWeight: FontWeight.w700,
                              ),
                        ),
                        if (studentNo.isNotEmpty)
                          Text(
                            studentNo,
                            style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                                  color: Theme.of(context)
                                      .colorScheme
                                      .onSurfaceVariant,
                                ),
                          ),
                      ],
                    ),
                  ),
                  IconButton(
                    icon: const Icon(Icons.logout),
                    tooltip: Strings.settingsLogout,
                    onPressed: () =>
                        ref.read(authControllerProvider.notifier).logout(),
                  ),
                ],
              ),
            ),
            Expanded(
              child: IndexedStack(
                index: _selectedIndex,
                children: const [
                  _InboxPane(),
                  _ActiveGrantsPane(),
                  _ActionHistoryPane(),
                ],
              ),
            ),
          ],
        ),
      ),
      bottomNavigationBar: SafeArea(
        top: false,
        minimum: const EdgeInsets.fromLTRB(16, 8, 16, 18),
        child: _TopIslandNav(
          selectedIndex: _selectedIndex,
          onChanged: (value) => setState(() => _selectedIndex = value),
        ),
      ),
    );
  }
}

class _TopIslandNav extends StatelessWidget {
  const _TopIslandNav({
    required this.selectedIndex,
    required this.onChanged,
  });

  final int selectedIndex;
  final ValueChanged<int> onChanged;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final labels = const [
      (Icons.notifications_active_outlined, Strings.inboxTab),
      (Icons.verified_user_outlined, Strings.grantsTab),
      (Icons.history_outlined, Strings.activityTab),
    ];

    return LayoutBuilder(
      builder: (context, constraints) {
        final width = constraints.maxWidth;
        final segmentWidth = (width - 8) / labels.length;
        return Container(
          height: 72,
          decoration: BoxDecoration(
            color: theme.colorScheme.surfaceContainerHighest,
            borderRadius: BorderRadius.circular(999),
            border: Border.all(color: theme.colorScheme.outlineVariant),
          ),
          child: Stack(
            children: [
              AnimatedPositioned(
                duration: const Duration(milliseconds: 260),
                curve: Curves.easeOutCubic,
                left: 4 + (segmentWidth * selectedIndex),
                top: 4,
                bottom: 4,
                width: segmentWidth,
                child: DecoratedBox(
                  decoration: BoxDecoration(
                    color: theme.colorScheme.primary,
                    borderRadius: BorderRadius.circular(999),
                    boxShadow: [
                      BoxShadow(
                        color: theme.colorScheme.primary.withValues(alpha: 0.24),
                        blurRadius: 20,
                        offset: const Offset(0, 8),
                      ),
                    ],
                  ),
                ),
              ),
              Row(
                children: List.generate(labels.length, (index) {
                  final item = labels[index];
                  final selected = index == selectedIndex;
                  return Expanded(
                    child: InkWell(
                      borderRadius: BorderRadius.circular(999),
                      onTap: () => onChanged(index),
                      child: AnimatedDefaultTextStyle(
                        duration: const Duration(milliseconds: 180),
                        style: theme.textTheme.labelMedium!.copyWith(
                          color: selected
                              ? theme.colorScheme.onPrimary
                              : theme.colorScheme.onSurfaceVariant,
                          fontWeight: FontWeight.w700,
                        ),
                        child: Padding(
                          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 8),
                          child: Column(
                            mainAxisAlignment: MainAxisAlignment.center,
                            children: [
                              Icon(
                                item.$1,
                                size: 18,
                                color: selected
                                    ? theme.colorScheme.onPrimary
                                    : theme.colorScheme.onSurfaceVariant,
                              ),
                              const SizedBox(height: 3),
                              Flexible(
                                child: Text(
                                  item.$2,
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                  softWrap: false,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ),
                  );
                }),
              ),
            ],
          ),
        );
      },
    );
  }
}

class _InboxPane extends ConsumerWidget {
  const _InboxPane();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final state = ref.watch(inboxControllerProvider);
    return RefreshIndicator(
      onRefresh: () => ref.read(inboxControllerProvider.notifier).refresh(),
      child: Builder(
        builder: (context) {
          if (state.loading && state.items.isEmpty) {
            return const Center(child: CircularProgressIndicator());
          }
          if (state.error != null && state.items.isEmpty) {
            return ListView(
              physics: const AlwaysScrollableScrollPhysics(),
              children: [
                const SizedBox(height: 160),
                EmptyState(
                  icon: Icons.wifi_off,
                  title: Strings.inboxError,
                  subtitle: userMessageForError(state.error!),
                ),
              ],
            );
          }
          if (state.items.isEmpty) {
            return ListView(
              physics: const AlwaysScrollableScrollPhysics(),
              children: const [
                SizedBox(height: 160),
                EmptyState(
                  icon: Icons.inbox_outlined,
                  title: Strings.inboxEmpty,
                  subtitle: Strings.inboxEmptyHint,
                ),
              ],
            );
          }
          return ListView.builder(
            physics: const AlwaysScrollableScrollPhysics(),
            itemCount: state.items.length,
            itemBuilder: (ctx, i) {
              final r = state.items[i];
              return ApprovalTile(
                request: r,
                onTap: () async {
                  final approved = await showModalBottomSheet<bool>(
                    context: ctx,
                    useSafeArea: true,
                    isScrollControlled: true,
                    builder: (_) => FractionallySizedBox(
                      heightFactor: 0.95,
                      child: ApprovalDetailScreen(
                        authReqId: r.authReqId,
                        embedded: true,
                      ),
                    ),
                  );
                  if (!ctx.mounted || approved == null) return;
                  ScaffoldMessenger.of(ctx).showSnackBar(
                    SnackBar(
                      content: Text(
                        approved
                            ? 'Onay Auth Server\'a gonderildi.'
                            : 'Talep reddedildi.',
                      ),
                    ),
                  );
                },
              );
            },
          );
        },
      ),
    );
  }
}

class _ActiveGrantsPane extends ConsumerWidget {
  const _ActiveGrantsPane();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final state = ref.watch(activeGrantsControllerProvider);
    return RefreshIndicator(
      onRefresh: () => ref.read(activeGrantsControllerProvider.notifier).refresh(),
      child: Builder(
        builder: (context) {
          if (state.loading && state.items.isEmpty) {
            return const Center(child: CircularProgressIndicator());
          }
          if (state.error != null && state.items.isEmpty) {
            return ListView(
              physics: const AlwaysScrollableScrollPhysics(),
              children: [
                const SizedBox(height: 160),
                EmptyState(
                  icon: Icons.verified_user_outlined,
                  title: Strings.grantsTitle,
                  subtitle: userMessageForError(state.error!),
                ),
              ],
            );
          }
          if (state.items.isEmpty) {
            return ListView(
              physics: const AlwaysScrollableScrollPhysics(),
              children: const [
                SizedBox(height: 160),
                EmptyState(
                  icon: Icons.verified_user_outlined,
                  title: Strings.grantsEmpty,
                ),
              ],
            );
          }
          return ListView.builder(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.only(bottom: 24),
            itemCount: state.items.length,
            itemBuilder: (_, i) => _GrantCard(
              grant: state.items[i],
              revoking: state.revokingId == state.items[i].consentId,
            ),
          );
        },
      ),
    );
  }
}

class _GrantCard extends ConsumerWidget {
  const _GrantCard({required this.grant, required this.revoking});

  final ActiveGrant grant;
  final bool revoking;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final theme = Theme.of(context);
    final fmt = DateFormat('dd MMM HH:mm', 'tr');
    return Card(
      margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    grant.actionDisplayName ?? grant.actionName ?? grant.agentDisplayName,
                    style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
                  ),
                ),
                RiskBadge(tier: grant.riskTier),
              ],
            ),
            const SizedBox(height: 4),
            Text(
              '${grant.agentDisplayName} • ${grant.systemDisplayName}',
              style: theme.textTheme.bodyMedium?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
            ),
            if ((grant.actionDescription ?? '').isNotEmpty) ...[
              const SizedBox(height: 8),
              Text(grant.actionDescription!, style: theme.textTheme.bodySmall),
            ],
            const SizedBox(height: 14),
            _MetaRow(label: Strings.grantsScope, value: grant.requestedScopes.join(', ')),
            if ((grant.resourceSummary ?? '').isNotEmpty)
              _MetaRow(label: Strings.approvalDetailResource, value: grant.resourceSummary!),
            _MetaRow(
              label: Strings.grantsValidity,
              value:
                  '${fmt.format(grant.grantedAt.toLocal())} → ${fmt.format(grant.expiresAt.toLocal())}',
            ),
            _MetaRow(
              label: Strings.grantsUsage,
              value: '${grant.currentUses} / ${grant.maxUses}',
            ),
            const SizedBox(height: 16),
            Align(
              alignment: Alignment.centerRight,
              child: OutlinedButton.icon(
                onPressed: !grant.revocable || revoking
                    ? null
                    : () async {
                        final ok = await showDialog<bool>(
                          context: context,
                          builder: (ctx) => AlertDialog(
                            title: const Text(Strings.grantsRevoke),
                            content: const Text(Strings.grantsRevokeConfirm),
                            actions: [
                              TextButton(
                                onPressed: () => Navigator.of(ctx).pop(false),
                                child: const Text(Strings.cancelLabel),
                              ),
                              FilledButton(
                                onPressed: () => Navigator.of(ctx).pop(true),
                                child: const Text(Strings.grantsRevoke),
                              ),
                            ],
                          ),
                        );
                        if (ok != true || !context.mounted) return;
                        await ref
                            .read(activeGrantsControllerProvider.notifier)
                            .revoke(grant.consentId);
                        if (!context.mounted) return;
                        ScaffoldMessenger.of(context).showSnackBar(
                          const SnackBar(content: Text(Strings.grantsRevoked)),
                        );
                        ref.read(inboxControllerProvider.notifier).refresh();
                      },
                icon: revoking
                    ? const SizedBox(
                        width: 14,
                        height: 14,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Icon(Icons.block_outlined),
                label: const Text(Strings.grantsRevoke),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _ActionHistoryPane extends ConsumerWidget {
  const _ActionHistoryPane();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final state = ref.watch(actionHistoryControllerProvider);
    return RefreshIndicator(
      onRefresh: () => ref.read(actionHistoryControllerProvider.notifier).refresh(),
      child: Builder(
        builder: (context) {
          if (state.loading && state.items.isEmpty) {
            return const Center(child: CircularProgressIndicator());
          }
          if (state.error != null && state.items.isEmpty) {
            return ListView(
              physics: const AlwaysScrollableScrollPhysics(),
              children: [
                const SizedBox(height: 160),
                EmptyState(
                  icon: Icons.history,
                  title: Strings.historyTitle,
                  subtitle: userMessageForError(state.error!),
                ),
              ],
            );
          }
          if (state.items.isEmpty) {
            return ListView(
              physics: const AlwaysScrollableScrollPhysics(),
              children: const [
                SizedBox(height: 160),
                EmptyState(
                  icon: Icons.history,
                  title: Strings.historyAgentActionsEmpty,
                ),
              ],
            );
          }
          return ListView.builder(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.only(bottom: 24),
            itemCount: state.items.length,
            itemBuilder: (_, i) => _HistoryActionCard(item: state.items[i]),
          );
        },
      ),
    );
  }
}

class _HistoryActionCard extends StatefulWidget {
  const _HistoryActionCard({required this.item});

  final AgentActionHistoryItem item;

  @override
  State<_HistoryActionCard> createState() => _HistoryActionCardState();
}

class _HistoryActionCardState extends State<_HistoryActionCard> {
  bool _expanded = false;

  @override
  Widget build(BuildContext context) {
    final item = widget.item;
    final theme = Theme.of(context);
    final fmt = DateFormat('dd MMM HH:mm', 'tr');
    final success = item.isSuccess;
    return Card(
      margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
      clipBehavior: Clip.antiAlias,
      child: Column(
        children: [
          InkWell(
            onTap: () => setState(() => _expanded = !_expanded),
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Icon(
                    success ? Icons.check_circle : Icons.error_outline,
                    color: success ? Colors.green : theme.colorScheme.error,
                    size: 28,
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          item.actionDisplayName ?? item.actionName ?? 'Islem',
                          style: theme.textTheme.titleSmall?.copyWith(
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                        const SizedBox(height: 4),
                        Text(
                          '${item.agentDisplayName} • ${item.systemDisplayName}',
                          style: theme.textTheme.bodySmall?.copyWith(
                            color: theme.colorScheme.onSurfaceVariant,
                          ),
                        ),
                        if ((item.resourceSummary ?? '').isNotEmpty) ...[
                          const SizedBox(height: 6),
                          Text(item.resourceSummary!, style: theme.textTheme.bodyMedium),
                        ],
                        const SizedBox(height: 8),
                        Wrap(
                          crossAxisAlignment: WrapCrossAlignment.center,
                          spacing: 8,
                          children: [
                            Text(
                              success
                                  ? Strings.historyResultSuccess
                                  : Strings.historyResultFailure,
                              style: theme.textTheme.labelMedium?.copyWith(
                                color: success ? Colors.green : theme.colorScheme.error,
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                            Text(
                              fmt.format(item.happenedAt.toLocal()),
                              style: theme.textTheme.labelSmall?.copyWith(
                                color: theme.colorScheme.onSurfaceVariant,
                              ),
                            ),
                            if (item.consentId != null)
                              Text(
                                'İzin: ${item.consentId}',
                                style: theme.textTheme.labelSmall?.copyWith(
                                  color: theme.colorScheme.onSurfaceVariant,
                                ),
                              ),
                          ],
                        ),
                      ],
                    ),
                  ),
                  AnimatedRotation(
                    duration: const Duration(milliseconds: 180),
                    turns: _expanded ? 0.5 : 0,
                    child: const Icon(Icons.expand_more),
                  ),
                ],
              ),
            ),
          ),
          AnimatedCrossFade(
            duration: const Duration(milliseconds: 220),
            firstChild: const SizedBox.shrink(),
            secondChild: Container(
              width: double.infinity,
              color: theme.colorScheme.surfaceContainerLowest,
              padding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Divider(height: 1),
                  const SizedBox(height: 12),
                  if ((item.actionDescription ?? '').isNotEmpty)
                    Text(item.actionDescription!, style: theme.textTheme.bodySmall),
                  if ((item.actionDescription ?? '').isNotEmpty) const SizedBox(height: 12),
                  _MetaRow(label: Strings.historyGrantBasis, value: item.consentId ?? 'Yok'),
                  _MetaRow(
                    label: 'İzin durumu',
                    value: item.grantStatus ?? 'Bilinmiyor',
                  ),
                  _MetaRow(
                    label: 'Kullanim',
                    value: item.grantMaxUses == null
                        ? 'Bilinmiyor'
                        : '${item.grantCurrentUses ?? 0} / ${item.grantMaxUses}',
                  ),
                  if (item.grantGrantedAt != null)
                    _MetaRow(
                      label: 'İzin veriliş',
                      value: fmt.format(item.grantGrantedAt!.toLocal()),
                    ),
                  if (item.grantExpiresAt != null)
                    _MetaRow(
                      label: 'İzin bitiş',
                      value: fmt.format(item.grantExpiresAt!.toLocal()),
                    ),
                  if (item.httpStatus != null)
                    _MetaRow(label: 'HTTP', value: item.httpStatus.toString()),
                  if ((item.tokenJtiPrefix ?? '').isNotEmpty)
                    _MetaRow(label: 'Token JTI', value: item.tokenJtiPrefix!),
                  if (item.reasons.isNotEmpty)
                    _MetaRow(label: 'Policy reasons', value: item.reasons.join(', ')),
                ],
              ),
            ),
            crossFadeState:
                _expanded ? CrossFadeState.showSecond : CrossFadeState.showFirst,
          ),
        ],
      ),
    );
  }
}

class _MetaRow extends StatelessWidget {
  const _MetaRow({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 104,
            child: Text(
              label,
              style: theme.textTheme.bodySmall?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
            ),
          ),
          Expanded(
            child: Text(
              value,
              style: theme.textTheme.bodySmall?.copyWith(
                fontWeight: FontWeight.w600,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
