import '../../domain/history_entry.dart';
import 'database.dart';

/// Drift database üstüne ince bir repository katmanı — Controller bunu
/// kullanır, drift API'si Controller'a kadar sızmaz.
class HistoryRepository {
  HistoryRepository(this._db);
  final AppDatabase _db;

  Future<void> record(HistoryEntry entry) => _db.insertEntry(entry);
  Future<List<HistoryEntry>> recent({int limit = 200}) =>
      _db.recent(limit: limit);
  Future<void> clear() => _db.clearAll();
}
