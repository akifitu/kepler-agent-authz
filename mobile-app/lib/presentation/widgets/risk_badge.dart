import 'package:flutter/material.dart';

import '../../core/strings_tr.dart';
import '../../core/theme.dart';
import '../../domain/risk_tier.dart';

class RiskBadge extends StatelessWidget {
  const RiskBadge({super.key, required this.tier, this.compact = false});
  final RiskTier tier;
  final bool compact;

  Color _color() => switch (tier) {
        RiskTier.low => AppTheme.riskLow,
        RiskTier.medium => AppTheme.riskMedium,
        RiskTier.high => AppTheme.riskHigh,
      };

  String _label() => switch (tier) {
        RiskTier.low => Strings.approvalDetailRiskLow,
        RiskTier.medium => Strings.approvalDetailRiskMedium,
        RiskTier.high => Strings.approvalDetailRiskHigh,
      };

  @override
  Widget build(BuildContext context) {
    final color = _color();
    return Container(
      padding: EdgeInsets.symmetric(
        horizontal: compact ? 8 : 12,
        vertical: compact ? 4 : 6,
      ),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(8),
        border: Border.all(color: color.withValues(alpha: 0.35), width: 1),
      ),
      child: Text(
        _label(),
        style: TextStyle(
          color: color,
          fontWeight: FontWeight.w800,
          fontSize: compact ? 11 : 13,
          letterSpacing: 0.8,
        ),
      ),
    );
  }
}
