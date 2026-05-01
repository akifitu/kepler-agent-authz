import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:logging/logging.dart';

import 'app.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await initializeDateFormatting('tr');
  _setupLogging();
  runApp(const ProviderScope(child: KeplerApproverApp()));
}

void _setupLogging() {
  Logger.root.level = kDebugMode ? Level.ALL : Level.WARNING;
  Logger.root.onRecord.listen((rec) {
    if (!kDebugMode) return;
    debugPrint('[${rec.level.name}] ${rec.loggerName}: ${rec.message}'
        '${rec.error != null ? ' err=${rec.error}' : ''}');
  });
}
