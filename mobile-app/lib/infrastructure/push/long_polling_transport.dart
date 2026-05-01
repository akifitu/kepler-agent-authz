import 'dart:async';
import 'dart:math';

import 'package:dio/dio.dart';
import 'package:logging/logging.dart';

import '../../core/config.dart';
import '../../core/errors.dart';
import '../../domain/approval_request.dart';
import '../api/auth_server_api.dart';

/// Yeni approval istekleri için Auth Server'a sürekli long-poll yapar.
/// Her item Stream'e yazılır; UI bunu dinler.
///
/// Production'da FCM/APNs push ile değiştirilebilir — API aynı.
class LongPollingTransport {
  LongPollingTransport({
    required AuthServerApi api,
    required String sessionToken,
  })  : _api = api,
        _sessionToken = sessionToken,
        _log = Logger('LongPollingTransport');

  final AuthServerApi _api;
  final String _sessionToken;
  final Logger _log;

  final _controller = StreamController<List<ApprovalRequest>>.broadcast();
  CancelToken? _cancel;
  bool _running = false;

  Stream<List<ApprovalRequest>> get stream => _controller.stream;
  bool get isRunning => _running;

  Future<void> start() async {
    if (_running) return;
    _running = true;
    unawaited(_loop());
  }

  Future<void> stop() async {
    _running = false;
    _cancel?.cancel('transport_stopped');
    await _controller.close();
  }

  Future<void> _loop() async {
    var attempt = 0;
    while (_running) {
      _cancel = CancelToken();
      try {
        final items = await _api.pollInbox(
          sessionToken: _sessionToken,
          wait: AppConfig.inboxPollWaitSeconds,
          cancelToken: _cancel,
        );
        if (items.isNotEmpty) {
          _controller.add(items);
        } else {
          _controller.add(const []);
        }
        attempt = 0;
      } on NetworkFailure catch (e) {
        _log.warning('inbox poll network error: ${e.message}');
        attempt++;
        await _backoff(attempt);
      } on AuthFailure catch (e) {
        _log.severe('inbox poll auth error: ${e.message}');
        _controller.addError(e);
        _running = false;
        return;
      } catch (e, st) {
        _log.severe('inbox poll unexpected error', e, st);
        _controller.addError(e);
        attempt++;
        await _backoff(attempt);
      }
    }
  }

  Future<void> _backoff(int attempt) async {
    // Exponential backoff + jitter, tavan 30s.
    final base = AppConfig.pollErrorBackoff.inMilliseconds;
    final exp = (base * pow(1.5, attempt - 1)).toInt().clamp(base, 30000);
    final jitter = Random().nextInt(500);
    await Future<void>.delayed(Duration(milliseconds: exp + jitter));
  }
}
