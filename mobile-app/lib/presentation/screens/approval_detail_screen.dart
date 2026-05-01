import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../application/approvals/detail_controller.dart';
import '../../application/auth/auth_controller.dart';
import '../../application/auth/auth_state.dart';
import '../../core/errors.dart';
import '../../core/strings_tr.dart';
import '../../domain/approval_request.dart';
import '../../domain/decision.dart';
import '../widgets/binding_message_card.dart';
import '../widgets/countdown_ring.dart';
import '../widgets/risk_badge.dart';

class ApprovalDetailScreen extends ConsumerStatefulWidget {
  const ApprovalDetailScreen({
    super.key,
    required this.authReqId,
    this.embedded = false,
  });

  final String authReqId;
  final bool embedded;

  @override
  ConsumerState<ApprovalDetailScreen> createState() =>
      _ApprovalDetailScreenState();
}

class _ApprovalDetailScreenState extends ConsumerState<ApprovalDetailScreen> {
  @override
  Widget build(BuildContext context) {
    final state = ref.watch(detailControllerProvider(widget.authReqId));

    ref.listen(detailControllerProvider(widget.authReqId), (prev, next) {
      if (!next.submitted) return;
      final approved = next.submittedKind == DecisionKind.approved;
      if (widget.embedded) {
        Navigator.of(context).pop(approved);
        return;
      }
      context.go('/inbox');
    });

    if (!widget.embedded) {
      return Scaffold(
        appBar: AppBar(
          title: const Text(Strings.approvalDetailTitle),
          leading: IconButton(
            icon: const Icon(Icons.close),
            onPressed: () => context.go('/inbox'),
          ),
        ),
        body: _Body(state: state, authReqId: widget.authReqId),
      );
    }

    return Material(
      color: Theme.of(context).colorScheme.surface,
      child: SafeArea(
        child: Column(
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 10, 8, 8),
              child: Row(
                children: [
                  Container(
                    width: 40,
                    height: 4,
                    decoration: BoxDecoration(
                      color: Theme.of(context).colorScheme.outlineVariant,
                      borderRadius: BorderRadius.circular(999),
                    ),
                  ),
                  const Spacer(),
                  IconButton(
                    icon: const Icon(Icons.close),
                    onPressed: () => Navigator.of(context).pop(),
                  ),
                ],
              ),
            ),
            Expanded(child: _Body(state: state, authReqId: widget.authReqId)),
          ],
        ),
      ),
    );
  }
}

class _Body extends ConsumerWidget {
  const _Body({required this.state, required this.authReqId});

  final DetailState state;
  final String authReqId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    if (state.loading) {
      return const Center(child: CircularProgressIndicator());
    }
    if (state.error is ExpiredApprovalFailure) {
      return _expired(context);
    }
    if (state.request == null) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Text(state.error?.toString() ?? Strings.errorGeneric),
        ),
      );
    }

    final req = state.request!;
    final auth = ref.watch(authControllerProvider);
    final userId = auth is AuthReady ? auth.session.userId : null;
    if (userId != null && userId != req.userId) {
      return _wrongUser(context);
    }
    if (req.isExpired || req.status == 'expired') {
      return _expired(context);
    }

    return SingleChildScrollView(
      padding: const EdgeInsets.fromLTRB(20, 8, 20, 24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              RiskBadge(tier: req.riskTier),
              const Spacer(),
              CountdownRing(
                expiresAt: req.expiresAt,
                totalDuration: req.duration,
                onExpired: () {
                  ref.read(detailControllerProvider(authReqId).notifier).dismissError();
                },
              ),
            ],
          ),
          const SizedBox(height: 20),
          Text(
            req.actionDisplayName,
            style: Theme.of(context).textTheme.headlineSmall,
          ),
          const SizedBox(height: 8),
          Text(
            req.actionDescription ?? 'Bu islem icin delegasyon onayi gerekiyor.',
            style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                  color: Theme.of(context).colorScheme.onSurfaceVariant,
                ),
          ),
          const SizedBox(height: 20),
          BindingMessageCard(message: req.bindingMessage),
          const SizedBox(height: 24),
          _detailRow(context, 'Hangi agent?', '${req.agentDisplayName} (${req.agentClientId})'),
          _detailRow(context, 'Hangi sistem?', req.systemDisplayName),
          _detailRow(context, 'Hangi izinler?', req.requestedScopes.join(', ')),
          _detailRow(context, 'Istenen islem', req.actionName),
          if ((req.resourceSummary ?? '').isNotEmpty)
            _detailRow(context, 'Hedef kaynak', req.resourceSummary!),
          _detailRow(context, Strings.approvalDetailValidity, '${req.duration.inMinutes} dk'),
          _detailRow(
            context,
            Strings.approvalDetailUses,
            req.isSingleUse ? Strings.approvalDetailSingleUse : '${req.maxUses} kez',
          ),
          const SizedBox(height: 28),
          Row(
            children: [
              Expanded(
                child: OutlinedButton(
                  onPressed: state.submitting
                      ? null
                      : () => _handle(context, ref, DecisionKind.denied, req),
                  style: OutlinedButton.styleFrom(
                    foregroundColor: Theme.of(context).colorScheme.error,
                    side: BorderSide(
                      color: Theme.of(context).colorScheme.error,
                      width: 1.4,
                    ),
                  ),
                  child: const Text(Strings.denyLabel),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: FilledButton(
                  onPressed: state.submitting
                      ? null
                      : () => _handle(context, ref, DecisionKind.approved, req),
                  child: state.submitting
                      ? const SizedBox(
                          height: 18,
                          width: 18,
                          child: CircularProgressIndicator(strokeWidth: 2.5),
                        )
                      : const Text(Strings.confirmLabel),
                ),
              ),
            ],
          ),
          if (state.error != null && state.error is! ExpiredApprovalFailure)
            Padding(
              padding: const EdgeInsets.only(top: 16),
              child: Text(
                userMessageForError(state.error!),
                textAlign: TextAlign.center,
                style: TextStyle(color: Theme.of(context).colorScheme.error),
              ),
            ),
        ],
      ),
    );
  }

  Future<void> _handle(
    BuildContext context,
    WidgetRef ref,
    DecisionKind kind,
    ApprovalRequest req,
  ) async {
    final ctrl = ref.read(detailControllerProvider(authReqId).notifier);

    if (kind == DecisionKind.denied) {
      HapticFeedback.mediumImpact();
      await ctrl.submit(decision: kind, authenticatedBy: AuthMethod.pin);
      return;
    }

    final avail = await ctrl.biometricAvailability();
    var authenticated = false;
    var method = AuthMethod.biometric;

    if (avail.canUse) {
      authenticated = await ctrl.authenticateBiometric();
    }

    if (!authenticated) {
      if (!context.mounted) return;
      final ok = await _pinDialog(context, ref);
      if (ok == true) {
        authenticated = true;
        method = AuthMethod.pin;
      }
    }

    if (!authenticated || !context.mounted) return;
    HapticFeedback.mediumImpact();
    await ctrl.submit(decision: kind, authenticatedBy: method);
    if (req.status == 'expired') {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text(Strings.approvalExpired)),
      );
    }
  }

  Future<bool?> _pinDialog(BuildContext context, WidgetRef ref) async {
    final ctrl = ref.read(detailControllerProvider(authReqId).notifier);
    final createMode = !(await ctrl.isPinConfigured());
    if (!context.mounted) return false;
    FocusManager.instance.primaryFocus?.unfocus();
    return showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      showDragHandle: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => _PinDialog(
        createMode: createMode,
        onCreate: ctrl.setPin,
        onVerify: ctrl.authenticatePin,
      ),
    );
  }

  Widget _detailRow(BuildContext context, String label, String value) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 120,
            child: Text(
              label,
              style: theme.textTheme.bodyMedium?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
            ),
          ),
          Expanded(
            child: Text(
              value,
              style: theme.textTheme.bodyMedium?.copyWith(
                fontWeight: FontWeight.w600,
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _expired(BuildContext context) => Center(
        child: Padding(
          padding: const EdgeInsets.all(32),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              const Icon(Icons.timer_off, size: 64, color: Colors.orange),
              const SizedBox(height: 16),
              Text(
                Strings.approvalExpired,
                style: Theme.of(context).textTheme.titleLarge,
              ),
              const SizedBox(height: 24),
              FilledButton(
                onPressed: () => Navigator.of(context).maybePop(),
                child: const Text(Strings.closeLabel),
              ),
            ],
          ),
        ),
      );

  Widget _wrongUser(BuildContext context) => Center(
        child: Padding(
          padding: const EdgeInsets.all(32),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              const Icon(
                Icons.warning_amber_rounded,
                size: 64,
                color: Colors.red,
              ),
              const SizedBox(height: 16),
              Text(
                Strings.approvalNotForThisUser,
                textAlign: TextAlign.center,
                style: Theme.of(context).textTheme.titleLarge,
              ),
              const SizedBox(height: 24),
              FilledButton(
                onPressed: () => Navigator.of(context).maybePop(),
                child: const Text(Strings.closeLabel),
              ),
            ],
          ),
        ),
      );
}

class _PinDialog extends StatefulWidget {
  const _PinDialog({
    required this.createMode,
    required this.onCreate,
    required this.onVerify,
  });

  final bool createMode;
  final Future<void> Function(String pin) onCreate;
  final Future<bool> Function(String pin) onVerify;

  @override
  State<_PinDialog> createState() => _PinDialogState();
}

class _PinDialogState extends State<_PinDialog> {
  final _pinCtrl = TextEditingController();
  final _confirmCtrl = TextEditingController();
  bool _submitting = false;
  String? _error;
  bool _editingConfirm = false;

  @override
  void dispose() {
    _pinCtrl.dispose();
    _confirmCtrl.dispose();
    super.dispose();
  }

  TextEditingController get _activeController =>
      widget.createMode && _editingConfirm ? _confirmCtrl : _pinCtrl;

  void _appendDigit(String digit) {
    if (_submitting) return;
    final ctrl = _activeController;
    if (ctrl.text.length >= 6) return;
    setState(() {
      ctrl.text = '${ctrl.text}$digit';
      _error = null;
      if (widget.createMode && !_editingConfirm && _pinCtrl.text.length >= 6) {
        _editingConfirm = true;
      }
    });
  }

  void _backspace() {
    if (_submitting) return;
    final ctrl = _activeController;
    if (ctrl.text.isEmpty) {
      if (widget.createMode && _editingConfirm) {
        setState(() => _editingConfirm = false);
      }
      return;
    }
    setState(() {
      ctrl.text = ctrl.text.substring(0, ctrl.text.length - 1);
      _error = null;
    });
  }

  Future<void> _submit() async {
    setState(() {
      _submitting = true;
      _error = null;
    });
    try {
      final pin = _pinCtrl.text.trim();
      if (pin.length < 6) {
        setState(() => _error = Strings.pinTooShort);
        return;
      }

      if (widget.createMode) {
        if (_confirmCtrl.text.length < 6) {
          setState(() {
            _editingConfirm = true;
            _error = null;
          });
          return;
        }
        if (pin != _confirmCtrl.text.trim()) {
          setState(() => _error = Strings.pinMismatch);
          return;
        }
        await widget.onCreate(pin);
        if (!mounted) return;
        Navigator.of(context).pop(true);
        return;
      }

      final ok = await widget.onVerify(pin);
      if (!mounted) return;
      if (ok) {
        Navigator.of(context).pop(true);
      } else {
        setState(() => _error = Strings.pinInvalid);
      }
    } on AuthenticationFailure catch (e) {
      if (!mounted) return;
      setState(() => _error = e.locked ? Strings.pinLocked : Strings.pinInvalid);
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return AnimatedPadding(
      duration: const Duration(milliseconds: 180),
      curve: Curves.easeOut,
      padding: EdgeInsets.only(
        left: 16,
        right: 16,
        bottom: MediaQuery.viewInsetsOf(context).bottom + 16,
        top: 16,
      ),
      child: Material(
        color: theme.colorScheme.surface,
        elevation: 10,
        borderRadius: BorderRadius.circular(28),
        clipBehavior: Clip.antiAlias,
        child: Padding(
          padding: const EdgeInsets.fromLTRB(20, 18, 20, 20),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(
                widget.createMode ? Strings.pinSetupTitle : Strings.pinPromptTitle,
                style: theme.textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w700),
              ),
              const SizedBox(height: 8),
              Text(widget.createMode ? Strings.pinSetupBody : Strings.pinPromptBody),
              const SizedBox(height: 16),
              _PinEntryCard(
                label: 'PIN',
                active: !widget.createMode || !_editingConfirm,
                value: _pinCtrl.text,
                icon: Icons.lock_outline,
                onTap: widget.createMode
                    ? () => setState(() => _editingConfirm = false)
                    : null,
              ),
              if (widget.createMode) ...[
                const SizedBox(height: 12),
                _PinEntryCard(
                  label: Strings.pinConfirm,
                  active: _editingConfirm,
                  value: _confirmCtrl.text,
                  icon: Icons.lock_reset_outlined,
                  onTap: () => setState(() => _editingConfirm = true),
                ),
              ],
              if (_error != null) ...[
                const SizedBox(height: 12),
                Text(
                  _error!,
                  style: TextStyle(color: theme.colorScheme.error),
                ),
              ],
              const SizedBox(height: 18),
              _PinKeypad(
                onDigit: _appendDigit,
                onBackspace: _backspace,
              ),
              const SizedBox(height: 20),
              Row(
                children: [
                  Expanded(
                    child: TextButton(
                      onPressed: _submitting ? null : () => Navigator.of(context).pop(false),
                      child: const Text(Strings.cancelLabel),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: FilledButton(
                      onPressed: _submitting ? null : _submit,
                      child: _submitting
                          ? const SizedBox(
                              height: 16,
                              width: 16,
                              child: CircularProgressIndicator(strokeWidth: 2),
                            )
                          : const Text(Strings.continueLabel),
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _PinEntryCard extends StatelessWidget {
  const _PinEntryCard({
    required this.label,
    required this.active,
    required this.value,
    required this.icon,
    this.onTap,
  });

  final String label;
  final bool active;
  final String value;
  final IconData icon;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return InkWell(
      borderRadius: BorderRadius.circular(14),
      onTap: onTap,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 180),
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 14),
        decoration: BoxDecoration(
          color: theme.colorScheme.surfaceContainerHighest,
          borderRadius: BorderRadius.circular(14),
          border: Border.all(
            color: active ? theme.colorScheme.primary : theme.colorScheme.outlineVariant,
            width: active ? 1.8 : 1,
          ),
        ),
        child: Row(
          children: [
            Icon(icon, color: theme.colorScheme.onSurfaceVariant),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    label,
                    style: theme.textTheme.labelMedium?.copyWith(
                      color: active ? theme.colorScheme.primary : theme.colorScheme.onSurfaceVariant,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  const SizedBox(height: 8),
                  Wrap(
                    spacing: 8,
                    children: List.generate(6, (index) {
                      final filled = index < value.length;
                      return AnimatedContainer(
                        duration: const Duration(milliseconds: 120),
                        width: 12,
                        height: 12,
                        decoration: BoxDecoration(
                          shape: BoxShape.circle,
                          color: filled
                              ? (active
                                  ? theme.colorScheme.primary
                                  : theme.colorScheme.onSurfaceVariant)
                              : Colors.transparent,
                          border: Border.all(
                            color: filled
                                ? (active
                                    ? theme.colorScheme.primary
                                    : theme.colorScheme.onSurfaceVariant)
                                : theme.colorScheme.outline,
                          ),
                        ),
                      );
                    }),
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

class _PinKeypad extends StatelessWidget {
  const _PinKeypad({
    required this.onDigit,
    required this.onBackspace,
  });

  final ValueChanged<String> onDigit;
  final VoidCallback onBackspace;

  @override
  Widget build(BuildContext context) {
    const layout = [
      '1', '2', '3',
      '4', '5', '6',
      '7', '8', '9',
      '', '0', '<',
    ];
    return GridView.builder(
      shrinkWrap: true,
      physics: const NeverScrollableScrollPhysics(),
      itemCount: layout.length,
      gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
        crossAxisCount: 3,
        mainAxisSpacing: 10,
        crossAxisSpacing: 10,
        childAspectRatio: 1.5,
      ),
      itemBuilder: (context, index) {
        final item = layout[index];
        if (item.isEmpty) {
          return const SizedBox.shrink();
        }
        final isBackspace = item == '<';
        return FilledButton.tonal(
          onPressed: isBackspace ? onBackspace : () => onDigit(item),
          child: isBackspace
              ? const Icon(Icons.backspace_outlined)
              : Text(
                  item,
                  style: Theme.of(context).textTheme.titleMedium?.copyWith(
                        fontWeight: FontWeight.w700,
                      ),
                ),
        );
      },
    );
  }
}
