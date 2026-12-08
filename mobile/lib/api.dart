import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

const apiBaseUrl = String.fromEnvironment(
  'API_BASE_URL',
  defaultValue: kDebugMode ? 'http://10.0.2.2:8000/api/v1/' : '',
);

typedef Json = Map<String, dynamic>;

class ApiFailure implements Exception {
  const ApiFailure(
    this.message, {
    this.status,
    this.fields = const {},
    this.offline = false,
  });

  final String message;
  final int? status;
  final Map<String, String> fields;
  final bool offline;

  factory ApiFailure.fromDio(DioException error) {
    final status = error.response?.statusCode;
    Object? data = error.response?.data;
    if (data is List<int> &&
        error.response?.headers
                .value(Headers.contentTypeHeader)
                ?.startsWith(Headers.jsonContentType) ==
            true) {
      try {
        data = jsonDecode(utf8.decode(data));
      } on FormatException {
        /* Fall back to a generic message. */
      }
    }
    final envelope = data is Map ? data['error'] : null;
    if (envelope is Map) {
      final rawFields = envelope['details'];
      final fields = <String, String>{};
      if (rawFields is Map) {
        for (final entry in rawFields.entries) {
          final value = entry.value;
          fields[entry.key.toString()] = value is List
              ? value.join(' ')
              : value.toString();
        }
      }
      return ApiFailure(
        envelope['message'] as String? ?? 'The request failed.',
        status: status,
        fields: fields,
      );
    }
    final offline = switch (error.type) {
      DioExceptionType.connectionError ||
      DioExceptionType.connectionTimeout ||
      DioExceptionType.sendTimeout ||
      DioExceptionType.receiveTimeout => true,
      _ => false,
    };
    return ApiFailure(
      offline
          ? 'Could not reach the server. Check your connection and try again.'
          : switch (status) {
              403 => 'You do not have permission to open this item.',
              404 => 'This item could not be found.',
              _ => 'The server could not complete this request. Try again.',
            },
      status: status,
      offline: offline,
    );
  }
}

class Session {
  const Session(this.access, this.refresh, this.role);

  factory Session.fromJson(Json json) => Session(
    json['access'] as String,
    json['refresh'] as String,
    json['role'] as String,
  );

  final String access;
  final String refresh;
  final String role;

  Json toJson() => {'access': access, 'refresh': refresh, 'role': role};
}

abstract interface class SessionStore {
  Future<String?> read();
  Future<void> write(String? value);
}

class SecureSessionStore implements SessionStore {
  static const _storage = FlutterSecureStorage();
  static const _key = 'student_documents_session';

  @override
  Future<String?> read() => _storage.read(key: _key);

  @override
  Future<void> write(String? value) => value == null
      ? _storage.delete(key: _key)
      : _storage.write(key: _key, value: value);
}

class ApiClient extends ChangeNotifier {
  ApiClient({SessionStore? store, Dio? dio})
    : _store = store ?? SecureSessionStore(),
      _dio =
          dio ??
          Dio(
            BaseOptions(
              baseUrl: apiBaseUrl,
              connectTimeout: const Duration(seconds: 10),
              receiveTimeout: const Duration(seconds: 20),
              sendTimeout: const Duration(seconds: 20),
              followRedirects: false,
            ),
          );

  final Dio _dio;
  final SessionStore _store;
  Session? _session;
  Session? get session => _session;
  bool restoring = true;
  String? loginNotice;
  int _generation = 0;
  int get generation => _generation;
  Future<void>? _refreshing;
  Future<void> _writes = Future.value();

  Future<void> _persist(Session? session) {
    final write = _writes.then(
      (_) =>
          _store.write(session == null ? null : jsonEncode(session.toJson())),
    );
    _writes = write.then<void>((_) {}, onError: (Object _, StackTrace _) {});
    return write;
  }

  Future<void> restore() async {
    try {
      final raw = await _store.read();
      if (raw != null) {
        final session = Session.fromJson(jsonDecode(raw) as Json);
        if ({'STUDENT', 'RECORDS'}.contains(session.role)) {
          _session = session;
        } else {
          await _persist(null);
        }
      }
    } on Object {
      loginNotice = 'Could not restore your session. Sign in again.';
      try {
        await _persist(null);
      } on Object {
        /* Storage is unavailable. */
      }
    } finally {
      restoring = false;
      notifyListeners();
    }
  }

  Future<void> signIn(String username, String password) async {
    final response = await _send(
      'POST',
      'auth/login/',
      body: {'username': username, 'password': password},
    );
    final next = Session.fromJson(response.data as Json);
    if (!{'STUDENT', 'RECORDS'}.contains(next.role)) {
      await _revoke(next);
      throw const ApiFailure('Administrators sign in through the web console.');
    }
    try {
      await _persist(next);
    } on Object {
      await _revoke(next);
      throw const ApiFailure(
        'Secure storage is unavailable. Could not sign in.',
      );
    }
    _generation++;
    loginNotice = null;
    _session = next;
    notifyListeners();
  }

  Future<void> _clear({String? notice}) async {
    _generation++;
    _refreshing = null;
    _session = null;
    loginNotice = notice;
    final write = _persist(null);
    notifyListeners();
    try {
      await write;
    } on Object {
      loginNotice ??= 'Could not clear secure storage. Restart the app before signing in again.';
      notifyListeners();
    }
  }

  Future<void> signOut() async {
    final previous = _session;
    final refresh = _refreshing;
    await _clear();
    if (previous != null) await _revoke(previous, pendingRefresh: refresh);
  }

  Future<void> _revoke(Session previous, {Future<void>? pendingRefresh}) async {
    try {
      if (pendingRefresh != null) await pendingRefresh;
      try {
        await _send(
          'POST',
          'auth/logout/',
          access: previous.access,
          body: {'refresh': previous.refresh},
        );
      } on ApiFailure catch (error) {
        if (error.status != 401) return;
        final rotated =
            (await _send(
                  'POST',
                  'auth/refresh/',
                  body: {'refresh': previous.refresh},
                )).data
                as Json;
        await _send(
          'POST',
          'auth/logout/',
          access: rotated['access'] as String,
          body: {'refresh': rotated['refresh']},
        );
      }
    } on Object {
      // Local sign-out does not depend on the network.
    }
  }

  Future<Response<dynamic>> _send(
    String method,
    String path, {
    String? access,
    Object? body,
    Map<String, dynamic>? query,
    ResponseType responseType = ResponseType.json,
  }) async {
    final base = Uri.tryParse(_dio.options.baseUrl);
    if (base == null ||
        !base.hasAuthority ||
        base.userInfo.isNotEmpty ||
        base.hasQuery ||
        base.hasFragment ||
        !(base.scheme == 'https' || base.scheme == 'http') ||
        base.path != '/api/v1/') {
      throw const ApiFailure(
        'API_BASE_URL must use HTTP or HTTPS and end with exactly /api/v1/.',
      );
    }
    try {
      return await _dio.request<dynamic>(
        path,
        data: body,
        queryParameters: query,
        options: Options(
          method: method,
          responseType: responseType,
          followRedirects: false,
          headers: {if (access != null) 'Authorization': 'Bearer $access'},
        ),
      );
    } on DioException catch (error) {
      throw ApiFailure.fromDio(error);
    }
  }

  Future<void> _renew(Session sent, int generation) async {
    try {
      final response = await _send(
        'POST',
        'auth/refresh/',
        body: {'refresh': sent.refresh},
      );
      final tokens = response.data as Json;
      if (generation != _generation) {
        await _revoke(
          Session(
            tokens['access'] as String,
            tokens['refresh'] as String,
            sent.role,
          ),
        );
        return;
      }
      final next = Session(
        tokens['access'] as String,
        tokens['refresh'] as String,
        sent.role,
      );
      _session = next;
      await _persist(next);
    } on ApiFailure catch (error) {
      if (error.status == 400 || error.status == 401 || error.status == 403) {
        if (generation == _generation) {
          await _clear(notice: 'Session expired. Sign in again.');
        }
        throw const ApiFailure('Session expired. Sign in again.', status: 401);
      }
      rethrow;
    } on Object {
      if (generation == _generation) {
        await _clear(notice: 'Could not restore your session. Sign in again.');
      }
      throw const ApiFailure('Could not restore your session.', status: 401);
    }
  }

  Future<dynamic> _request(
    String method,
    String path, {
    Future<Object?> Function()? body,
    Map<String, dynamic>? query,
    ResponseType type = ResponseType.json,
  }) async {
    final sent = _session;
    final generation = _generation;
    if (sent == null) throw const ApiFailure('Sign in again.', status: 401);
    Future<dynamic> send(Session session) async {
      final data = await body?.call();
      if (generation != _generation) {
        throw const ApiFailure('Sign in again.', status: 401);
      }
      return (await _send(
        method,
        path,
        access: session.access,
        body: data,
        query: query,
        responseType: type,
      )).data;
    }

    try {
      return await send(sent);
    } on ApiFailure catch (error) {
      if (error.status != 401 || generation != _generation) rethrow;
      if (_session?.access == sent.access) {
        final renewal = _refreshing ??= _renew(sent, generation);
        try {
          await renewal;
        } finally {
          if (identical(_refreshing, renewal)) _refreshing = null;
        }
      }
      final next = _session;
      if (next == null || generation != _generation) rethrow;
      try {
        return await send(next);
      } on ApiFailure catch (retryError) {
        if (retryError.status == 401 && generation == _generation) {
          await _clear(notice: 'Session expired. Sign in again.');
        }
        rethrow;
      }
    }
  }

  Future<Json> get(String path, {Map<String, dynamic>? query}) async =>
      await _request('GET', path, query: query) as Json;

  Future<dynamic> post(String path, Json data) =>
      _request('POST', path, body: () async => data);

  Future<Json> multipart(
    String path,
    Future<FormData> Function() build,
  ) async => await _request('POST', path, body: build) as Json;

  Future<Uint8List> attachment(int requestId, int attachmentId) async {
    final bytes = await _request(
      'GET',
      'requests/$requestId/attachments/$attachmentId/download/',
      type: ResponseType.bytes,
    );
    return Uint8List.fromList(bytes as List<int>);
  }
}
