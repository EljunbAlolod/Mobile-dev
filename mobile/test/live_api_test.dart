import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:student_document_ms/api.dart';
import 'package:student_document_ms/student.dart';
import 'package:student_document_ms/ui.dart';

import 'fake_api.dart' show MemoryStore;

void main() {
  final env = Platform.environment;
  test(
    'local API: student submits and tracks a request with an attachment',
    () async {
      ApiClient client() => ApiClient(
        store: MemoryStore(),
        dio: Dio(BaseOptions(baseUrl: 'http://127.0.0.1:8000/api/v1/')),
      );
      final student = client();
      await student.restore();
      try {
        await student.signIn(
          env['S11_SMOKE_STUDENT']!,
          env['S11_SMOKE_PASSWORD']!,
        );
        expect(student.session!.role, 'STUDENT');

        final typeId = int.parse(env['S11_SMOKE_TYPE']!);
        final type = await student.get('document-types/$typeId/');
        final requirement = records(type['requirements']).single['id'] as int;
        final pdf = Uint8List.fromList(
          utf8.encode('%PDF-1.4\nFake test attachment\n%%EOF'),
        );
        final file = validateAttachmentBytes('fake-proof.pdf', pdf)
          ..requirement = requirement;
        final request = await student.multipart(
          'requests/',
          () =>
              requestFormData(typeId, 1, 'Demo mobile API smoke check', [file]),
        );
        final id = request['id'] as int;
        final attachment = records(request['attachments']).single;
        final attachmentId = attachment['id'] as int;
        expect(attachment['requirement'], requirement);
        expect(await student.attachment(id, attachmentId), pdf);
        final tracked = await student.get('requests/$id/');
        expect(tracked['request_number'], request['request_number']);
        final inbox = await student.get('notifications/');
        expect(inbox['unread_count'], greaterThanOrEqualTo(0));
        await student.post('notifications/read-all/', {});
        expect((await student.get('notifications/'))['unread_count'], 0);
      } finally {
        await student.signOut();
      }
    },
    skip: env['S11_SMOKE_STUDENT'] == null
        ? 'Requires disposable local API fixtures.'
        : false,
  );
}
