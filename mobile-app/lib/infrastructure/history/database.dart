import 'dart:convert';
import 'dart:io';

import 'package:drift/drift.dart';
import 'package:drift/native.dart';
import 'package:path/path.dart' as p;
import 'package:path_provider/path_provider.dart';
import 'package:sqlite3_flutter_libs/sqlite3_flutter_libs.dart';

import '../../domain/decision.dart';
import '../../domain/history_entry.dart';
import '../../domain/risk_tier.dart';

part 'database.g.dart';

/// Yerel karar geçmişi tablosu.
@DataClassName('HistoryRow')
class HistoryTable extends Table {
  TextColumn get authReqId => text()();
  DateTimeColumn get decidedAt => dateTime()();
  TextColumn get decision => text()();
  TextColumn get agentDisplayName => text()();
  TextColumn get actionName => text()();
  TextColumn get actionDisplayName => text()();
  TextColumn get riskTier => text()();
  TextColumn get bindingMessage => text()();
  TextColumn get resourceJson => text()();
  BoolColumn get expired =>
      boolean().withDefault(const Constant(false))();
  BoolColumn get serverAccepted =>
      boolean().withDefault(const Constant(true))();

  @override
  Set<Column> get primaryKey => {authReqId};
}

@DriftDatabase(tables: [HistoryTable])
class AppDatabase extends _$AppDatabase {
  AppDatabase() : super(_openConnection());

  AppDatabase.forTesting(QueryExecutor exec) : super(exec);

  @override
  int get schemaVersion => 1;

  Future<void> insertEntry(HistoryEntry entry) async {
    await into(historyTable).insertOnConflictUpdate(
      HistoryRowCompanion.insert(
        authReqId: entry.authReqId,
        decidedAt: entry.decidedAt,
        decision: entry.decision.wireValue,
        agentDisplayName: entry.agentDisplayName,
        actionName: entry.actionName,
        actionDisplayName: entry.actionDisplayName,
        riskTier: entry.riskTier.wireValue,
        bindingMessage: entry.bindingMessage,
        resourceJson: jsonEncode(entry.resource),
        expired: Value(entry.expired),
        serverAccepted: Value(entry.serverAccepted),
      ),
    );
  }

  Future<List<HistoryEntry>> recent({int limit = 200}) async {
    final rows = await (select(historyTable)
          ..orderBy([(t) => OrderingTerm.desc(t.decidedAt)])
          ..limit(limit))
        .get();
    return rows.map(_fromRow).toList(growable: false);
  }

  Future<void> clearAll() async {
    await delete(historyTable).go();
  }

  HistoryEntry _fromRow(HistoryRow row) => HistoryEntry(
        authReqId: row.authReqId,
        decidedAt: row.decidedAt,
        decision: row.decision == 'approved'
            ? DecisionKind.approved
            : DecisionKind.denied,
        agentDisplayName: row.agentDisplayName,
        actionName: row.actionName,
        actionDisplayName: row.actionDisplayName,
        riskTier: RiskTier.fromString(row.riskTier),
        bindingMessage: row.bindingMessage,
        resource: (jsonDecode(row.resourceJson) as Map).cast<String, dynamic>(),
        expired: row.expired,
        serverAccepted: row.serverAccepted,
      );
}

LazyDatabase _openConnection() {
  return LazyDatabase(() async {
    final dir = await getApplicationDocumentsDirectory();
    final file = File(p.join(dir.path, 'kepler_approver_history.sqlite'));
    if (Platform.isAndroid) {
      await applyWorkaroundToOpenSqlite3OnOldAndroidVersions();
    }
    return NativeDatabase.createInBackground(file);
  });
}
