import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:student_document_ms/main.dart';

void main() {
  testWidgets('shows the application scaffold and API endpoint', (
    tester,
  ) async {
    await tester.pumpWidget(const ProviderScope(child: StudentDocumentsApp()));

    expect(find.text('Student\nDocuments'), findsOneWidget);
    expect(find.text('Application scaffold ready'), findsOneWidget);
    expect(find.text(apiBaseUrl), findsOneWidget);
  });
}
