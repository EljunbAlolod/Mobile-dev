import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:student_document_ms/api.dart';

class MemoryStore implements SessionStore {
  String? value;

  @override
  Future<String?> read() async => value;
  @override
  Future<void> write(String? value) async => this.value = value;
}

class FakeHttp implements HttpClientAdapter {
  FakeHttp(this.handle);
  final FutureOr<ResponseBody> Function(RequestOptions) handle;

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? stream,
    Future<void>? cancel,
  ) async => handle(options);

  @override
  void close({bool force = false}) {}
}

ResponseBody jsonReply(Object data, [int status = 200]) =>
    ResponseBody.fromString(
      jsonEncode(data),
      status,
      headers: {
        Headers.contentTypeHeader: [Headers.jsonContentType],
      },
    );
ResponseBody failure(String message, int status, {Json fields = const {}}) =>
    jsonReply({
      'error': {'message': message, 'details': fields},
    }, status);

ApiClient fakeClient(
  MemoryStore store,
  FutureOr<ResponseBody> Function(RequestOptions) handle,
) {
  final dio = Dio(BaseOptions(baseUrl: 'https://school.example.test/api/v1/'))
    ..httpClientAdapter = FakeHttp(handle);
  return ApiClient(store: store, dio: dio);
}

const studentSession = Session('access-a', 'refresh-a', 'STUDENT');
const staffSession = Session('access-a', 'refresh-a', 'RECORDS');

Json page(List<Json> rows, {int? unread}) => {
  'count': rows.length,
  'next': null,
  'previous': null,
  'results': rows,
  'unread_count': ?unread,
};
