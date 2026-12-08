import 'package:flutter/material.dart';

import 'api.dart';
import 'shell.dart';
import 'ui.dart';

void main() => runApp(const StudentDocumentsApp());

class StudentDocumentsApp extends StatefulWidget {
  const StudentDocumentsApp({super.key, this.client});

  final ApiClient? client;

  @override
  State<StudentDocumentsApp> createState() => _StudentDocumentsAppState();
}

class _StudentDocumentsAppState extends State<StudentDocumentsApp> {
  late final ApiClient api = widget.client ?? ApiClient();

  @override
  void initState() {
    super.initState();
    api.restore();
  }

  @override
  void dispose() {
    if (widget.client == null) api.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: api,
    builder: (context, _) {
      final session = api.session;
      return MaterialApp(
        key: ValueKey((api.generation, api.restoring)),
        title: 'Student Documents',
        debugShowCheckedModeBanner: false,
        theme: ThemeData(
          colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF16324F)),
          useMaterial3: true,
        ),
        home: api.restoring
            ? const Scaffold(
                body: Center(
                  child: CircularProgressIndicator(
                    semanticsLabel: 'Restoring session',
                  ),
                ),
              )
            : session == null
            ? LoginScreen(api: api)
            : MobileShell(api: api, staff: session.role == 'RECORDS'),
      );
    },
  );
}

class LoginScreen extends StatelessWidget {
  const LoginScreen({super.key, required this.api});
  final ApiClient api;

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Student Documents')),
    body: SafeArea(
      child: Column(
        children: [
          if (api.loginNotice != null)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 20),
              child: FormMessage(api.loginNotice!),
            ),
          Expanded(
            child: DataForm(
              heading: 'Sign in with your school account',
              label: 'Sign in',
              fields: const [
                FieldSpec(
                  'username',
                  'Username or student number',
                  required: true,
                ),
                FieldSpec(
                  'password',
                  'Password',
                  required: true,
                  password: true,
                ),
              ],
              submit: (data) => api.signIn(
                data['username'] as String,
                data['password'] as String,
              ),
            ),
          ),
        ],
      ),
    ),
  );
}
