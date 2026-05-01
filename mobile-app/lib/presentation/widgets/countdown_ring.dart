import 'dart:async';

import 'package:flutter/material.dart';

import '../../core/config.dart';

/// Approval TTL'i için dairesel sayaç + kalan süre yazısı.
class CountdownRing extends StatefulWidget {
  const CountdownRing({
    super.key,
    required this.expiresAt,
    required this.totalDuration,
    this.onExpired,
  });

  final DateTime expiresAt;
  final Duration totalDuration;
  final VoidCallback? onExpired;

  @override
  State<CountdownRing> createState() => _CountdownRingState();
}

class _CountdownRingState extends State<CountdownRing> {
  Timer? _timer;
  Duration _remaining = Duration.zero;

  @override
  void initState() {
    super.initState();
    _tick();
    _timer = Timer.periodic(const Duration(seconds: 1), (_) => _tick());
  }

  void _tick() {
    final now = DateTime.now();
    final r = widget.expiresAt.difference(now);
    if (!mounted) return;
    setState(() {
      _remaining = r.isNegative ? Duration.zero : r;
    });
    if (r.isNegative) {
      _timer?.cancel();
      widget.onExpired?.call();
    }
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final progress =
        _remaining.inMilliseconds / widget.totalDuration.inMilliseconds;
    final critical = _remaining.inMilliseconds <
        AppConfig.approvalCriticalThresholdMs;
    final color = critical ? Colors.red : theme.colorScheme.primary;

    return SizedBox(
      width: 64,
      height: 64,
      child: Stack(
        alignment: Alignment.center,
        children: [
          SizedBox.expand(
            child: CircularProgressIndicator(
              value: progress.clamp(0, 1),
              strokeWidth: 4,
              color: color,
              backgroundColor: color.withValues(alpha: 0.15),
            ),
          ),
          Text(
            _format(_remaining),
            style: theme.textTheme.titleSmall?.copyWith(
              fontWeight: FontWeight.w700,
              color: color,
            ),
          ),
        ],
      ),
    );
  }

  String _format(Duration d) {
    final s = d.inSeconds;
    if (s >= 60) {
      final m = s ~/ 60;
      final r = s % 60;
      return '${m}:${r.toString().padLeft(2, '0')}';
    }
    return '${s}s';
  }
}
