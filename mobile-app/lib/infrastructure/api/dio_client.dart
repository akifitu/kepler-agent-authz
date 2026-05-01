import 'package:dio/dio.dart';

import '../../core/config.dart';
import '../../core/errors.dart';

/// Dio factory. Session token gerektiren request'ler için
/// `authorizedClient()` kullanılır; sessionToken değişirse yeni instance
/// üretilir (stateless adapter).
class DioClient {
  DioClient({String? baseUrl})
      : _baseUrl = baseUrl ?? AppConfig.authServerBaseUrl;

  final String _baseUrl;

  Dio anonymous() => _build(sessionToken: null);
  Dio authorized(String sessionToken) => _build(sessionToken: sessionToken);

  Dio _build({required String? sessionToken}) {
    final dio = Dio(
      BaseOptions(
        baseUrl: _baseUrl,
        connectTimeout: AppConfig.httpTimeout,
        sendTimeout: AppConfig.httpTimeout,
        // Long-polling endpoint'i için receiveTimeout override edilir.
        receiveTimeout: AppConfig.httpTimeout,
        responseType: ResponseType.json,
        contentType: 'application/json',
        headers: {
          'Accept': 'application/json',
          'X-App-Client-Id': AppConfig.appClientId,
          if (sessionToken != null) 'Authorization': 'Bearer $sessionToken',
        },
        validateStatus: (status) => status != null && status < 500,
      ),
    );
    dio.interceptors.add(_ErrorInterceptor());
    return dio;
  }
}

/// 4xx/5xx response'ları AppFailure'a çevirir. Bağlantı hatası ise
/// NetworkFailure fırlatır.
class _ErrorInterceptor extends Interceptor {
  @override
  void onResponse(Response<dynamic> response, ResponseInterceptorHandler h) {
    final code = response.statusCode ?? 0;
    if (code >= 200 && code < 300) {
      h.next(response);
      return;
    }
    final data = response.data;
    final errorCode =
        data is Map ? data['error'] as String? ?? data['code'] as String? : null;
    final detail = data is Map
        ? data['detail'] as String? ?? data['message'] as String? ?? ''
        : response.statusMessage ?? '';

    if (code == 410) {
      h.reject(
        DioException(
          requestOptions: response.requestOptions,
          response: response,
          error: ExpiredApprovalFailure(detail.isEmpty ? 'expired' : detail),
          type: DioExceptionType.badResponse,
        ),
      );
      return;
    }

    if (code >= 400 && code < 500) {
      h.reject(
        DioException(
          requestOptions: response.requestOptions,
          response: response,
          error: AuthFailure(
            detail.isEmpty ? 'unauthorized' : detail,
            statusCode: code,
            code: errorCode,
          ),
          type: DioExceptionType.badResponse,
        ),
      );
      return;
    }

    h.reject(
      DioException(
        requestOptions: response.requestOptions,
        response: response,
        error: ServerFailure('server_error', statusCode: code),
        type: DioExceptionType.badResponse,
      ),
    );
  }

  @override
  void onError(DioException err, ErrorInterceptorHandler h) {
    final wrapped = _wrap(err);
    h.next(DioException(
      requestOptions: err.requestOptions,
      response: err.response,
      error: wrapped,
      type: err.type,
      message: err.message,
    ));
  }

  Object _wrap(DioException err) {
    if (err.error is AppFailure) return err.error as AppFailure;
    return switch (err.type) {
      DioExceptionType.connectionTimeout ||
      DioExceptionType.sendTimeout ||
      DioExceptionType.receiveTimeout =>
        const NetworkFailure('timeout'),
      DioExceptionType.connectionError ||
      DioExceptionType.unknown =>
        NetworkFailure(err.message ?? 'connection_error'),
      DioExceptionType.cancel => const NetworkFailure('cancelled'),
      DioExceptionType.badCertificate =>
        const NetworkFailure('bad_certificate'),
      DioExceptionType.badResponse =>
        ServerFailure(err.message ?? 'bad_response',
            statusCode: err.response?.statusCode),
    };
  }
}
