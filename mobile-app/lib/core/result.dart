/// Pure Dart Result tipi: ya başarı (ok) ya da hata (err).
///
/// Exception fırlatmadan katmanlar arası hata taşımak için kullanılır.
sealed class Result<T> {
  const Result();

  /// Kısa yol — başarılıysa değeri döner, değilse fallback.
  T getOrElse(T Function() fallback) => switch (this) {
        Ok<T>(:final value) => value,
        Err<T>() => fallback(),
      };

  /// Başarılıysa map uygular; hatayı aynen taşır.
  Result<R> map<R>(R Function(T value) transform) => switch (this) {
        Ok<T>(:final value) => Ok<R>(transform(value)),
        Err<T>(:final error) => Err<R>(error),
      };

  bool get isOk => this is Ok<T>;
  bool get isErr => this is Err<T>;
}

class Ok<T> extends Result<T> {
  const Ok(this.value);
  final T value;
}

class Err<T> extends Result<T> {
  const Err(this.error);
  final Object error;
}
