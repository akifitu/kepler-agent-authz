import 'package:flutter/material.dart';

class ProtocolLogo extends StatelessWidget {
  const ProtocolLogo({
    super.key,
    this.size = 96,
  });

  final double size;

  static const String _assetPath = 'assets/branding/mobile-app-logo.png';

  @override
  Widget build(BuildContext context) {
    return SizedBox.square(
      dimension: size,
      child: Image.asset(
        _assetPath,
        fit: BoxFit.contain,
        filterQuality: FilterQuality.high,
      ),
    );
  }
}
