import 'dart:async';
import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:student_document_ms/api.dart';
import 'package:student_document_ms/main.dart';
import 'package:student_document_ms/staff.dart';
import 'package:student_document_ms/student.dart';
import 'package:student_document_ms/ui.dart';

import 'fake_api.dart';

const document = <String, dynamic>{
  'id': 1,
  'name': 'Demo Certificate of Grades',
  'max_copies': 5,
  'requirements': [
    {'id': 4, 'label': 'Fake school ID', 'requires_upload': true},
  ],
};

const request = <String, dynamic>{
  'id': 12,
  'request_number': 'DR-2026-001234',
  'status': 'SUBMITTED',
  'document_type': {'id': 1, 'name': 'Demo Certificate of Grades'},
  'submitted_at': '2026-11-25T10:00:00+08:00',
  'copies': 1,
  'assigned_to': null,
};

Future<void> signIn(WidgetTester tester) async {
  await tester.enterText(find.byType(TextFormField).at(0), 'demo.user');
  await tester.enterText(find.byType(TextFormField).at(1), 'fake-password');
  await tester.tap(find.widgetWithText(FilledButton, 'Sign in'));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets(
    'inbox refreshes on return to foreground and updates unread after marking read',
    (tester) async {
      final store = MemoryStore()..value = jsonEncode(studentSession.toJson());
      var unread = false;
      final api = fakeClient(store, (options) {
        if (options.path == 'notifications/1/read/') {
          unread = false;
          return jsonReply({});
        }
        if (options.path == 'notifications/') {
          return jsonReply(
            page([
              {
                'id': 1,
                'title': 'Fake request ready',
                'body': 'Collect at the test counter.',
                'read_at': unread ? null : '2026-11-25T10:00:00+08:00',
              },
            ], unread: unread ? 1 : 0),
          );
        }
        return jsonReply(page([]));
      });
      await tester.pumpWidget(StudentDocumentsApp(client: api));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Notifications · 0 unread'));
      await tester.pumpAndSettle();
      expect(find.text('0 unread'), findsOneWidget);
      unread = true;
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
      await tester.pumpAndSettle();
      expect(find.text('1 unread'), findsOneWidget);
      await tester.tap(find.byTooltip('Mark as read'));
      await tester.pumpAndSettle();
      expect(find.text('0 unread'), findsOneWidget);
    },
  );

  testWidgets(
    'sign-in validates input, shows server failure, then opens student home',
    (tester) async {
      final store = MemoryStore();
      var attempts = 0;
      final api = fakeClient(store, (options) {
        if (options.path == 'auth/login/') {
          return ++attempts == 1
              ? failure('Invalid school credentials.', 401)
              : jsonReply(studentSession.toJson());
        }
        expect(options.headers['Authorization'], 'Bearer access-a');
        return jsonReply(
          options.path == 'notifications/'
              ? page([], unread: 2)
              : page([request]),
        );
      });
      await tester.pumpWidget(StudentDocumentsApp(client: api));
      await tester.pumpAndSettle();
      await tester.tap(find.widgetWithText(FilledButton, 'Sign in'));
      await tester.pumpAndSettle();
      expect(find.text('This field is required.'), findsNWidgets(2));
      expect(attempts, 0);
      await signIn(tester);
      expect(find.text('Invalid school credentials.'), findsOneWidget);
      expect(store.value, isNull);
      await signIn(tester);
      expect(find.text('Your document requests'), findsOneWidget);
      expect(find.text('Notifications · 2 unread'), findsOneWidget);
      expect(store.value, contains('refresh-a'));
    },
  );

  for (final size in [const Size(360, 640), const Size(412, 915)]) {
    testWidgets(
      'new request validates copies, purpose, and required upload at $size',
      (tester) async {
        await tester.binding.setSurfaceSize(size);
        addTearDown(() => tester.binding.setSurfaceSize(null));
        final api = fakeClient(
          MemoryStore(),
          (_) => fail('Invalid draft must not make an API call'),
        );
        await tester.pumpWidget(
          MaterialApp(
            home: NewRequest(api: api, document: document),
          ),
        );
        await tester.enterText(find.byType(TextFormField).at(0), '6');
        await tester.enterText(find.byType(TextFormField).at(1), 'x');
        final submit = find.widgetWithText(FilledButton, 'Submit request');
        await tester.ensureVisible(submit);
        await tester.tap(submit);
        await tester.pumpAndSettle();
        expect(find.text('Enter a whole number from 1 to 5.'), findsOneWidget);
        expect(find.text('Enter at least 3 characters.'), findsOneWidget);
        expect(
          find.text('Upload required for: Fake school ID.'),
          findsOneWidget,
        );
        expect(tester.takeException(), isNull);
      },
    );
  }

  testWidgets('submission shows server field errors beside the purpose field', (
    tester,
  ) async {
    final store = MemoryStore()..value = jsonEncode(studentSession.toJson());
    final api = fakeClient(store, (options) {
      expect(options.path, 'requests/');
      final data = options.data as FormData;
      expect(data.fields.map((entry) => entry.key), [
        'document_type',
        'copies',
        'purpose',
      ]);
      return failure(
        'The request could not be processed.',
        400,
        fields: {
          'purpose': ['Use a more specific purpose.'],
        },
      );
    });
    await api.restore();
    await tester.pumpWidget(
      MaterialApp(
        home: NewRequest(api: api, document: {...document, 'requirements': []}),
      ),
    );
    await tester.enterText(find.byType(TextFormField).at(1), 'Fake school use');
    final submit = find.widgetWithText(FilledButton, 'Submit request');
    await tester.ensureVisible(submit);
    await tester.tap(submit);
    await tester.pumpAndSettle();
    expect(find.text('Use a more specific purpose.'), findsOneWidget);
  });

  testWidgets(
    'resource state shows loading, offline, server error, then empty after retry',
    (tester) async {
      final first = Completer<Json>();
      var run = 0;
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: AsyncPane<Json>(
              load: () async => switch (++run) {
                1 => first.future,
                2 => throw const ApiFailure('Service is busy.', status: 503),
                _ => page([]),
              },
              builder: (context, result, _) => Text(
                records(result['results']).isEmpty
                    ? 'No requests'
                    : 'Found requests',
              ),
            ),
          ),
        ),
      );
      expect(find.byType(CircularProgressIndicator), findsOneWidget);
      first.completeError(
        const ApiFailure('Check your connection.', offline: true),
      );
      await tester.pumpAndSettle();
      expect(find.text('Connection unavailable'), findsOneWidget);
      await tester.tap(find.text('Retry'));
      await tester.pumpAndSettle();
      expect(find.text('Service is busy.'), findsOneWidget);
      await tester.tap(find.text('Retry'));
      await tester.pumpAndSettle();
      expect(find.text('No requests'), findsOneWidget);
    },
  );

  testWidgets(
    'Records sees only its assigned queue and can run required actions',
    (tester) async {
      final store = MemoryStore()..value = jsonEncode(staffSession.toJson());
      var started = false;
      final api = fakeClient(store, (options) {
        switch (options.path) {
          case 'staff/requests/':
            expect(options.queryParameters['assigned'], 'me');
            return jsonReply(
              page([
                {
                  ...request,
                  'assigned_to': {'id': 8, 'username': 'fake-records'},
                  'student': {'student_number': '2026-0001'},
                },
              ]),
            );
          case 'staff/requests/12/start-verification/':
            expect(options.method, 'POST');
            expect(options.data, {'note': ''});
            started = true;
            return jsonReply({});
          case 'staff/requests/12/':
            return jsonReply({
              ...request,
              'status': started ? 'UNDER_VERIFICATION' : 'SUBMITTED',
              'purpose': 'Fake private purpose',
              'assigned_to': {'id': 8, 'username': 'fake-records'},
            });
          default:
            fail('Unexpected request: ${options.path}');
        }
      });
      await tester.pumpWidget(StudentDocumentsApp(client: api));
      await tester.pumpAndSettle();
      expect(find.text('Unassigned'), findsNothing);
      expect(find.text('Notifications'), findsNothing);
      await tester.tap(find.text('DR-2026-001234'));
      await tester.pumpAndSettle();
      expect(find.textContaining('Fake private purpose'), findsOneWidget);
      await tester.tap(
        find.widgetWithText(OutlinedButton, 'Start verification'),
      );
      await tester.pumpAndSettle();
      await tester.tap(find.widgetWithText(FilledButton, 'Start verification'));
      await tester.pumpAndSettle();
      expect(find.text('Confirm completeness'), findsOneWidget);
      expect(find.text('Reject request'), findsOneWidget);
      expect(find.text('Record release'), findsNothing);
    },
  );

  testWidgets('release action sends only recipient and delivery method', (
    tester,
  ) async {
    final store = MemoryStore()..value = jsonEncode(staffSession.toJson());
    final api = fakeClient(store, (options) {
      expect(options.path, 'staff/requests/12/release/');
      expect(options.data, {
        'delivery_method': 'In person',
        'recipient_name': 'Fake Student',
      });
      return jsonReply({});
    });
    await api.restore();
    await tester.pumpWidget(
      MaterialApp(
        home: StaffAction(
          api: api,
          request: {...request, 'status': 'READY_FOR_RELEASE'},
          action: 'release',
        ),
      ),
    );
    await tester.enterText(find.byType(TextFormField).at(0), 'In person');
    await tester.enterText(find.byType(TextFormField).at(1), 'Fake Student');
    await tester.tap(find.widgetWithText(FilledButton, 'Record release'));
    await tester.pumpAndSettle();
    expect(find.text('Recipient type'), findsNothing);
    expect(find.textContaining('Tracking number'), findsNothing);
  });

  testWidgets('reject action has no rejection-reason field', (tester) async {
    final store = MemoryStore()..value = jsonEncode(staffSession.toJson());
    final api = fakeClient(store, (options) {
      expect(options.path, 'staff/requests/12/reject/');
      expect(options.data, isEmpty);
      return jsonReply({});
    });
    await api.restore();
    await tester.pumpWidget(
      MaterialApp(
        home: StaffAction(
          api: api,
          request: {...request, 'status': 'UNDER_VERIFICATION'},
          action: 'reject',
        ),
      ),
    );
    expect(find.byType(TextFormField), findsNothing);
    await tester.tap(find.widgetWithText(FilledButton, 'Reject request'));
    await tester.pumpAndSettle();
  });
}
