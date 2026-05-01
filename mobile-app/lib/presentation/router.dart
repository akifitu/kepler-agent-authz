import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../application/auth/auth_controller.dart';
import '../application/auth/auth_state.dart';
import 'screens/approval_detail_screen.dart';
import 'screens/inbox_screen.dart';
import 'screens/login_screen.dart';
import 'screens/splash_screen.dart';

/// Tüm route tanımları + auth state'e göre redirect.
class AppRoutes {
  const AppRoutes._();
  static const splash = '/';
  static const login = '/login';
  static const inbox = '/inbox';
  static const approvalDetail = '/approval/:id';
}

final routerProvider = Provider<GoRouter>((ref) {
  final auth = ValueNotifier<AuthState>(ref.read(authControllerProvider));
  ref.listen<AuthState>(authControllerProvider, (_, next) {
    auth.value = next;
  });

  final router = GoRouter(
    initialLocation: AppRoutes.splash,
    refreshListenable: auth,
    redirect: (ctx, s) {
      final state = auth.value;
      final loc = s.matchedLocation;

      if (state is AuthBooting) {
        return loc == AppRoutes.splash ? null : AppRoutes.splash;
      }
      if (state is AuthLoggedOut || state is AuthExpired) {
        return loc == AppRoutes.login ? null : AppRoutes.login;
      }
      if (state is AuthReady) {
        // Auth'tan önce bulunduğumuz ekranlardan birindeysek inbox'a.
        if (loc == AppRoutes.splash || loc == AppRoutes.login) {
          return AppRoutes.inbox;
        }
      }
      return null;
    },
    routes: [
      GoRoute(
        path: AppRoutes.splash,
        builder: (_, __) => const SplashScreen(),
      ),
      GoRoute(
        path: AppRoutes.login,
        builder: (_, __) => const LoginScreen(),
      ),
      GoRoute(
        path: AppRoutes.inbox,
        builder: (_, __) => const InboxScreen(),
      ),
      GoRoute(
        path: '/approval/:id',
        builder: (_, s) =>
            ApprovalDetailScreen(authReqId: s.pathParameters['id']!),
      ),
    ],
  );
  ref.onDispose(router.dispose);
  return router;
});
