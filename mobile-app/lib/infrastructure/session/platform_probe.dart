import 'dart:io';

/// Auth Server'a gönderilen `platform` + `model` metadata'sı.
/// device_info_plus eklemeden sade bir çözüm — Platform + env yeter.
class PlatformProbe {
  const PlatformProbe();

  String platform() {
    if (Platform.isAndroid) return 'android';
    if (Platform.isIOS) return 'ios';
    if (Platform.isMacOS) return 'macos';
    if (Platform.isWindows) return 'windows';
    if (Platform.isLinux) return 'linux';
    return 'unknown';
  }

  /// Host-level model bilgisi. Android'de env yoksa "android" döner.
  String model() {
    final env = Platform.environment;
    final name = env['HOSTNAME'] ?? env['COMPUTERNAME'] ?? '';
    if (name.isNotEmpty) return name;
    return platform();
  }
}
