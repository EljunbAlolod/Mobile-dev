import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:student_document_ms/api.dart';
import 'package:student_document_ms/student.dart';

import 'fake_api.dart';

void main() {
  test('concurrent 401s use one rotating refresh, including a rebuilt multipart body', () async {
    final store = MemoryStore()..value = jsonEncode(studentSession.toJson());
    var refreshes = 0, multipartBuilds = 0;
    final api = fakeClient(store, (options) async {
      if (options.path == 'auth/refresh/') {
        refreshes++;
        expect(options.data, {'refresh': 'refresh-a'});
        await Future<void>.delayed(const Duration(milliseconds: 10));
        return jsonReply({'access': 'access-b', 'refresh': 'refresh-b'});
      }
      if (options.headers['Authorization'] == 'Bearer access-a') {
        return failure('Expired access', 401);
      }
      expect(options.headers['Authorization'], 'Bearer access-b');
      return jsonReply({'ok': true});
    });
    await api.restore();
    final responses = await Future.wait([
      api.get('me/'),
      api.multipart('requests/', () async {
        multipartBuilds++;
        return FormData();
      }),
    ]);
    expect(responses, [
      {'ok': true},
      {'ok': true},
    ]);
    expect(refreshes, 1);
    expect(multipartBuilds, 2);
    expect(jsonDecode(store.value!)['refresh'], 'refresh-b');
  });

  test(
    'another 401 after retry clears the session instead of retrying again',
    () async {
      final store = MemoryStore()..value = jsonEncode(studentSession.toJson());
      var attempts = 0, refreshes = 0;
      final api = fakeClient(store, (options) {
        if (options.path == 'auth/refresh/') {
          refreshes++;
          return jsonReply({'access': 'access-b', 'refresh': 'refresh-b'});
        }
        attempts++;
        return failure('Invalid access', 401);
      });
      await api.restore();
      await expectLater(api.get('me/'), throwsA(isA<ApiFailure>()));
      expect(refreshes, 1);
      expect(attempts, 2);
      expect(api.session, isNull);
      expect(api.loginNotice, 'Session expired. Sign in again.');
      expect(store.value, isNull);
    },
  );

  test(
    'logout clears stored tokens even when network is unavailable',
    () async {
      final store = MemoryStore()..value = jsonEncode(studentSession.toJson());
      final api = fakeClient(store, (options) {
        expect(options.path, 'auth/logout/');
        expect(options.data, {'refresh': 'refresh-a'});
        throw DioException(
          requestOptions: options,
          type: DioExceptionType.connectionError,
        );
      });
      await api.restore();
      await api.signOut();
      expect(api.session, isNull);
      expect(store.value, isNull);
    },
  );

  test('attachment validation checks signature and builds aligned repeated multipart fields', () async {
    final pdf = validateAttachmentBytes(
      'fake-id.pdf',
      utf8.encode('%PDF-1.4\n%%EOF'),
    );
    final jpeg = validateAttachmentBytes('fake-form.JPEG', [
      255,
      216,
      255,
      224,
      255,
      217,
    ]);
    final first = pdf..requirement = 4;
    final second = jpeg;
    final multipart = await requestFormData(2, 1, 'Demo purpose', [
      first,
      second,
    ]);
    expect(
      multipart.fields
          .where((entry) => entry.key == 'file_requirements')
          .map((entry) => entry.value),
      ['4', ''],
    );
    expect(
      multipart.files.map(
        (entry) => (
          entry.key,
          entry.value.filename,
          entry.value.contentType.toString(),
        ),
      ),
      [
        ('files', 'fake-id.pdf', 'application/pdf'),
        ('files', 'fake-form.JPEG', 'image/jpeg'),
      ],
    );
    await expectLater(
      Future.sync(
        () => validateAttachmentBytes(
          'mismatch.png',
          utf8.encode('%PDF-1.4\n%%EOF'),
        ),
      ),
      throwsA(isA<ApiFailure>()),
    );
    await expectLater(
      Future.sync(() => validateAttachmentBytes('bad.zip', [1])),
      throwsA(isA<ApiFailure>()),
    );
    await expectLater(
      Future.sync(
        () => validateAttachmentBytes(
          'large.pdf',
          Uint8List(attachmentSizeLimit + 1),
        ),
      ),
      throwsA(isA<ApiFailure>()),
    );
  });
}
