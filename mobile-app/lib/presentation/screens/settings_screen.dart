import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../application/auth/auth_controller.dart';
import '../../application/auth/auth_state.dart';
import '../../application/providers.dart';
import '../../core/config.dart';
import '../../core/strings_tr.dart';

class SettingsScreen extends ConsumerWidget {
  const SettingsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final auth = ref.watch(authControllerProvider);
    return Scaffold(
      appBar: AppBar(title: const Text(Strings.settingsTitle)),
      body: ListView(
        children: [
          if (auth is AuthReady) ...[
            _section(context, Strings.settingsDeviceSection),
            ListTile(
              leading: const Icon(Icons.fingerprint),
              title: const Text(Strings.settingsDeviceId),
              subtitle: Text(auth.device.deviceId),
            ),
            ListTile(
              leading: const Icon(Icons.key_outlined),
              title: const Text(Strings.settingsDevicePublicKey),
              subtitle: Text(auth.device.publicKeyFingerprint),
            ),
            ListTile(
              leading: const Icon(Icons.person_outline),
              title: const Text('Kullanıcı'),
              subtitle: Text(
                  auth.session.displayName ?? auth.session.username),
            ),
          ],
          _section(context, Strings.settingsServerSection),
          ListTile(
            leading: const Icon(Icons.dns_outlined),
            title: const Text('Auth Server'),
            subtitle: Text(AppConfig.authServerBaseUrl),
          ),
          const Divider(),
          ListTile(
            leading: const Icon(Icons.password),
            title: const Text(Strings.settingsChangePin),
            onTap: () async {
              await ref.read(pinStoreProvider).clear();
              if (context.mounted) {
                ScaffoldMessenger.of(context).showSnackBar(
                  const SnackBar(
                    content:
                        Text('PIN temizlendi. Bir sonraki adımda yeniden oluşturulacak.'),
                  ),
                );
              }
            },
          ),
          ListTile(
            leading: const Icon(Icons.logout),
            title: const Text(Strings.settingsLogout),
            onTap: () => _confirmLogout(context, ref),
          ),
          ListTile(
            leading: Icon(Icons.delete_forever,
                color: Theme.of(context).colorScheme.error),
            title: Text(
              Strings.settingsRevoke,
              style:
                  TextStyle(color: Theme.of(context).colorScheme.error),
            ),
            onTap: () => _confirmRevoke(context, ref),
          ),
        ],
      ),
    );
  }

  Widget _section(BuildContext ctx, String title) => Padding(
        padding: const EdgeInsets.fromLTRB(16, 24, 16, 8),
        child: Text(
          title.toUpperCase(),
          style: TextStyle(
            color: Theme.of(ctx).colorScheme.primary,
            fontWeight: FontWeight.w700,
            fontSize: 12,
            letterSpacing: 0.8,
          ),
        ),
      );

  Future<void> _confirmLogout(BuildContext ctx, WidgetRef ref) async {
    final ok = await showDialog<bool>(
      context: ctx,
      builder: (c) => AlertDialog(
        title: const Text(Strings.settingsLogout),
        content: const Text(Strings.settingsConfirmLogout),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(c, false),
            child: const Text(Strings.cancelLabel),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(c, true),
            child: const Text(Strings.confirmLabel),
          ),
        ],
      ),
    );
    if (ok == true) {
      await ref.read(authControllerProvider.notifier).logout();
    }
  }

  Future<void> _confirmRevoke(BuildContext ctx, WidgetRef ref) async {
    final ok = await showDialog<bool>(
      context: ctx,
      builder: (c) => AlertDialog(
        title: const Text(Strings.settingsRevoke),
        content: const Text(Strings.settingsConfirmRevoke),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(c, false),
            child: const Text(Strings.cancelLabel),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(c, true),
            style: FilledButton.styleFrom(
                backgroundColor: Theme.of(c).colorScheme.error),
            child: const Text(Strings.confirmLabel),
          ),
        ],
      ),
    );
    if (ok == true) {
      await ref.read(authControllerProvider.notifier).revokeDevice();
    }
  }
}
