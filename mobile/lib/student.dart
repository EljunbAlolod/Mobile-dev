import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';

import 'api.dart';
import 'attachments.dart';
import 'ui.dart';

class StudentHome extends StatelessWidget {
  const StudentHome({
    super.key,
    required this.api,
    required this.onCatalog,
    required this.onRequests,
    required this.onInbox,
    required this.unread,
    required this.revision,
  });
  final ApiClient api;
  final VoidCallback onCatalog, onRequests, onInbox;
  final int unread, revision;

  Future<List<Json>> _recentRequests() async =>
      records((await api.get('requests/'))['results']).take(5).toList();

  @override
  Widget build(BuildContext context) => AsyncPane<List<Json>>(
    revision: revision,
    load: _recentRequests,
    builder: (context, pending, reload) {
      return RefreshList(
        reload: reload,
        children: [
          Text(
            'Your document requests',
            style: Theme.of(context).textTheme.headlineSmall,
          ),
          const SizedBox(height: 12),
          FilledButton.icon(
            onPressed: onCatalog,
            icon: const Icon(Icons.add),
            label: const Text('New request'),
          ),
          OutlinedButton.icon(
            onPressed: onInbox,
            icon: const Icon(Icons.notifications_outlined),
            label: Text('Notifications · $unread unread'),
          ),
          const Divider(height: 30),
          Text(
            'Recent requests',
            style: Theme.of(context).textTheme.titleLarge,
          ),
          if (pending.isEmpty)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 16),
              child: Text('No requests yet.'),
            ),
          for (final row in pending)
            RequestTile(
              row: row,
              onTap: () => openPage(
                context,
                RequestDetail(api: api, id: row['id'] as int),
              ),
            ),
          TextButton(
            onPressed: onRequests,
            child: const Text('View all requests'),
          ),
        ],
      );
    },
  );
}

class CatalogScreen extends StatefulWidget {
  const CatalogScreen({super.key, required this.api});
  final ApiClient api;

  @override
  State<CatalogScreen> createState() => _CatalogScreenState();
}

class _CatalogScreenState extends State<CatalogScreen> {
  int _page = 1;

  @override
  Widget build(BuildContext context) => AsyncPane<Json>(
    revision: _page,
    load: () => widget.api.get('document-types/', query: {'page': _page}),
    builder: (context, data, reload) => RefreshList(
      reload: reload,
      children: [
        Text(
          'Choose a document',
          style: Theme.of(context).textTheme.titleLarge,
        ),
        if (records(data['results']).isEmpty)
          const ListTile(title: Text('No document types are available.')),
        for (final row in records(data['results']))
          Card(
            child: ListTile(
              title: Text(text(row, 'name')),
              subtitle: Text(text(row, 'description')),
              trailing: const Icon(Icons.chevron_right),
              onTap: () => openPage(
                context,
                CatalogDetail(api: widget.api, id: row['id'] as int),
              ),
            ),
          ),
        PageButtons(
          data: data,
          page: _page,
          onPage: (page) => setState(() => _page = page),
        ),
      ],
    ),
  );
}

class CatalogDetail extends StatelessWidget {
  const CatalogDetail({super.key, required this.api, required this.id});
  final ApiClient api;
  final int id;

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Document details')),
    body: AsyncPane<Json>(
      load: () => api.get('document-types/$id/'),
      builder: (context, row, reload) => RefreshList(
        reload: reload,
        children: [
          Text(
            text(row, 'name'),
            style: Theme.of(context).textTheme.headlineSmall,
          ),
          Text(text(row, 'description')),
          const SizedBox(height: 12),
          Text(text(row, 'guidelines')),
          const SizedBox(height: 16),
          Text('Requirements', style: Theme.of(context).textTheme.titleLarge),
          if (records(row['requirements']).isEmpty)
            const Text('No additional requirements.'),
          for (final requirement in records(row['requirements']))
            ListTile(
              contentPadding: EdgeInsets.zero,
              title: Text(text(requirement, 'label')),
              subtitle: Text(
                [
                  text(requirement, 'description'),
                  if (requirement['requires_upload'] == true) 'Upload required',
                ].where((line) => line.isNotEmpty).join('\n'),
              ),
            ),
          FilledButton(
            onPressed: () =>
                openPage(context, NewRequest(api: api, document: row)),
            child: const Text('Request this document'),
          ),
        ],
      ),
    ),
  );
}

class DraftAttachment {
  DraftAttachment({
    required this.name,
    required this.bytes,
    required this.mime,
  });
  final String name;
  final Uint8List bytes;
  final String mime;
  int? requirement;
}

const attachmentLimit = 5;
const attachmentSizeLimit = 5 * 1024 * 1024;

Future<DraftAttachment> validateAttachment(PlatformFile file) async {
  return validateAttachmentBytes(file.name, await file.readAsBytes());
}

DraftAttachment validateAttachmentBytes(String name, List<int> data) {
  final dot = name.lastIndexOf('.');
  final ext = dot > 0 ? name.substring(dot + 1).toLowerCase() : '';
  final mime = switch (ext) {
    'pdf' => 'application/pdf',
    'jpg' || 'jpeg' => 'image/jpeg',
    'png' => 'image/png',
    _ => throw const ApiFailure('Choose a PDF, JPG, JPEG, or PNG file.'),
  };
  final bytes = Uint8List.fromList(data);
  final size = bytes.length;
  if (size == 0 || size > attachmentSizeLimit) {
    throw const ApiFailure(
      'Each attachment must be non-empty and no larger than 5 MB.',
    );
  }
  bool starts(List<int> signature) =>
      bytes.length >= signature.length &&
      List.generate(
        signature.length,
        (i) => bytes[i] == signature[i],
      ).every((match) => match);
  final valid = switch (mime) {
    'application/pdf' =>
      starts([37, 80, 68, 70, 45]) &&
          String.fromCharCodes(
            bytes.skip(bytes.length > 1024 ? bytes.length - 1024 : 0),
          ).contains('%%EOF'),
    'image/jpeg' =>
      starts([255, 216, 255]) &&
          bytes[bytes.length - 2] == 255 &&
          bytes.last == 217,
    _ =>
      starts([137, 80, 78, 71, 13, 10, 26, 10]) &&
          bytes.length >= 16 &&
          String.fromCharCodes(bytes.sublist(12, 16)) == 'IHDR' &&
          String.fromCharCodes(bytes.skip(bytes.length - 12)).contains('IEND'),
  };
  if (!valid) {
    throw const ApiFailure('The file contents do not match its extension.');
  }
  return DraftAttachment(name: name, bytes: bytes, mime: mime);
}

Future<FormData> requestFormData(
  int documentType,
  int copies,
  String purpose,
  List<DraftAttachment> files,
) async {
  final data = FormData();
  data.fields.addAll([
    MapEntry('document_type', '$documentType'),
    MapEntry('copies', '$copies'),
    MapEntry('purpose', purpose),
    for (final file in files)
      MapEntry('file_requirements', file.requirement?.toString() ?? ''),
  ]);
  for (final draft in files) {
    data.files.add(
      MapEntry(
        'files',
        MultipartFile.fromBytes(
          draft.bytes,
          filename: draft.name,
          contentType: DioMediaType.parse(draft.mime),
        ),
      ),
    );
  }
  return data;
}

class NewRequest extends StatefulWidget {
  const NewRequest({super.key, required this.api, required this.document});
  final ApiClient api;
  final Json document;

  @override
  State<NewRequest> createState() => _NewRequestState();
}

class _NewRequestState extends State<NewRequest> {
  final _form = GlobalKey<FormState>();
  final _copies = TextEditingController(text: '1');
  final _purpose = TextEditingController();
  final _files = <DraftAttachment>[];
  Map<String, String> _errors = {};
  String? _message;
  bool _busy = false, _picking = false;

  List<Json> get _requirements => records(widget.document['requirements']);

  @override
  void dispose() {
    _copies.dispose();
    _purpose.dispose();
    super.dispose();
  }

  Future<void> _pick() async {
    if (_busy || _picking || _files.length >= attachmentLimit) return;
    setState(() {
      _picking = true;
      _errors = {..._errors}..remove('files');
    });
    try {
      final result = await FilePicker.pickFiles(
        type: FileType.custom,
        allowedExtensions: ['pdf', 'jpg', 'jpeg', 'png'],
      );
      final file = result.singleOrNull;
      if (file == null) return;
      final draft = await validateAttachment(file);
      if (!mounted) return;
      setState(() {
        _files.add(draft);
        _errors = {..._errors}..remove('file_requirements');
      });
    } on Object catch (error) {
      if (mounted) {
        setState(() => _errors = {..._errors, 'files': errorMessage(error)});
      }
    } finally {
      if (mounted) setState(() => _picking = false);
    }
  }

  Future<void> _submit() async {
    final missing = _requirements
        .where(
          (requirement) =>
              requirement['requires_upload'] == true &&
              !_files.any((file) => file.requirement == requirement['id']),
        )
        .map((r) => r['label'])
        .join(', ');
    final valid = _form.currentState!.validate();
    setState(() {
      _message = null;
      _errors = {
        if (missing.isNotEmpty) 'files': 'Upload required for: $missing.',
      };
    });
    if (!valid || missing.isNotEmpty) return;
    setState(() => _busy = true);
    FocusScope.of(context).unfocus();
    try {
      final response = await widget.api.multipart(
        'requests/',
        () => requestFormData(
          widget.document['id'] as int,
          int.parse(_copies.text.trim()),
          _purpose.text.trim(),
          _files,
        ),
      );
      if (!mounted) return;
      Navigator.of(context).pushReplacement(
        MaterialPageRoute<void>(
          builder: (_) => RequestDetail(
            api: widget.api,
            id: response['id'] as int,
            submitted: true,
          ),
        ),
      );
    } on Object catch (error) {
      if (!mounted) return;
      setState(() {
        _errors = error is ApiFailure ? error.fields : {};
        final extras = _errors.entries
            .where(
              (entry) => !{
                'copies',
                'purpose',
                'files',
                'file_requirements',
              }.contains(entry.key),
            )
            .map((entry) => entry.value)
            .join(' ');
        _message = extras.isEmpty
            ? errorMessage(error)
            : '${errorMessage(error)} $extras';
      });
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final max = widget.document['max_copies'] as int;
    final enabled = !_busy && !_picking;
    return Scaffold(
      appBar: AppBar(title: const Text('New request')),
      body: Form(
        key: _form,
        child: FormScroll(
          children: [
            Text(
              text(widget.document, 'name'),
              style: Theme.of(context).textTheme.headlineSmall,
            ),
            const SizedBox(height: 16),
            TextFormField(
              controller: _copies,
              enabled: enabled,
              keyboardType: TextInputType.number,
              decoration: InputDecoration(
                labelText: 'Copies (1–$max)',
                errorText: _errors['copies'],
                border: const OutlineInputBorder(),
              ),
              validator: (value) {
                final raw = value?.trim() ?? '';
                final copies = RegExp(r'^\d+$').hasMatch(raw)
                    ? int.tryParse(raw)
                    : null;
                return copies == null || copies < 1 || copies > max
                    ? 'Enter a whole number from 1 to $max.'
                    : null;
              },
            ),
            const SizedBox(height: 14),
            TextFormField(
              controller: _purpose,
              enabled: enabled,
              maxLines: 3,
              maxLength: 255,
              decoration: InputDecoration(
                labelText: 'Purpose',
                errorText: _errors['purpose'],
                border: const OutlineInputBorder(),
              ),
              validator: (value) {
                final length = value?.trim().runes.length ?? 0;
                if (length < 3) return 'Enter at least 3 characters.';
                if (length > 255) return 'Enter at most 255 characters.';
                return null;
              },
            ),
            const SizedBox(height: 12),
            Text(
              'Attachments (${_files.length}/$attachmentLimit)',
              style: Theme.of(context).textTheme.titleLarge,
            ),
            const Text('PDF, JPG, JPEG, or PNG. Up to 5 MB per file.'),
            for (final req in _requirements.where(
              (row) => row['requires_upload'] == true,
            ))
              Text('Required upload: ${text(req, 'label')}'),
            if (_errors['files'] != null) FormMessage(_errors['files']!),
            if (_errors['file_requirements'] != null)
              FormMessage(_errors['file_requirements']!),
            for (final draft in _files)
              Card(
                key: ObjectKey(draft),
                child: Padding(
                  padding: const EdgeInsets.all(12),
                  child: Column(
                    children: [
                      Row(
                        children: [
                          Expanded(child: Text(draft.name)),
                          IconButton(
                            tooltip: 'Remove attachment',
                            onPressed: enabled
                                ? () => setState(() => _files.remove(draft))
                                : null,
                            icon: const Icon(Icons.close),
                          ),
                        ],
                      ),
                      DropdownButtonFormField<int>(
                        isExpanded: true,
                        decoration: const InputDecoration(
                          labelText: 'Requirement',
                        ),
                        initialValue: draft.requirement ?? 0,
                        items: [
                          const DropdownMenuItem(
                            value: 0,
                            child: Text('No requirement'),
                          ),
                          for (final req in _requirements)
                            DropdownMenuItem(
                              value: req['id'] as int,
                              child: Text(
                                text(req, 'label'),
                                overflow: TextOverflow.ellipsis,
                              ),
                            ),
                        ],
                        onChanged: enabled
                            ? (value) => setState(() {
                                draft.requirement = value == 0 ? null : value;
                                _errors = {..._errors}
                                  ..remove('files')
                                  ..remove('file_requirements');
                              })
                            : null,
                      ),
                    ],
                  ),
                ),
              ),
            Align(
              alignment: Alignment.centerLeft,
              child: OutlinedButton.icon(
                onPressed: enabled && _files.length < attachmentLimit
                    ? _pick
                    : null,
                icon: const Icon(Icons.attach_file),
                label: const Text('Files'),
              ),
            ),
            if (_message != null) FormMessage(_message!),
            if (_busy || _picking) const LinearProgressIndicator(),
            const SizedBox(height: 16),
            FilledButton(
              onPressed: enabled ? _submit : null,
              child: const Text('Submit request'),
            ),
          ],
        ),
      ),
    );
  }
}

class RequestTile extends StatelessWidget {
  const RequestTile({
    super.key,
    required this.row,
    this.onTap,
    this.trailing,
    this.extra,
  });
  final Json row;
  final VoidCallback? onTap;
  final Widget? trailing;
  final String? extra;

  @override
  Widget build(BuildContext context) => Card(
    child: ListTile(
      title: Text(text(row, 'request_number')),
      subtitle: Text(
        [
          text(row['document_type'] as Json, 'name'),
          statusLabel(row['status']),
          manilaTime(row['submitted_at']),
          ?extra,
        ].where((value) => value.isNotEmpty).join('\n'),
      ),
      trailing:
          trailing ?? (onTap == null ? null : const Icon(Icons.chevron_right)),
      onTap: onTap,
    ),
  );
}

class MyRequests extends StatefulWidget {
  const MyRequests({super.key, required this.api});
  final ApiClient api;

  @override
  State<MyRequests> createState() => _MyRequestsState();
}

class _MyRequestsState extends State<MyRequests> {
  int _page = 1;

  @override
  Widget build(BuildContext context) => AsyncPane<Json>(
    revision: _page,
    load: () => widget.api.get('requests/', query: {'page': _page}),
    builder: (context, data, reload) => RefreshList(
      reload: reload,
      children: [
        if (records(data['results']).isEmpty)
          const ListTile(title: Text('No requests yet.')),
        for (final row in records(data['results']))
          RequestTile(
            row: row,
            onTap: () async {
              await openPage(
                context,
                RequestDetail(api: widget.api, id: row['id'] as int),
              );
              await reload();
            },
          ),
        PageButtons(
          data: data,
          page: _page,
          onPage: (page) => setState(() => _page = page),
        ),
      ],
    ),
  );
}

class RequestDetail extends StatelessWidget {
  const RequestDetail({
    super.key,
    required this.api,
    required this.id,
    this.staff = false,
    this.submitted = false,
    this.actions,
  });
  final ApiClient api;
  final int id;
  final bool staff, submitted;
  final Widget Function(BuildContext, Json, Future<void> Function())? actions;

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Request details')),
    body: AsyncPane<Json>(
      load: () => api.get('${staff ? 'staff/' : ''}requests/$id/'),
      builder: (context, row, reload) {
        final release = row['release_record'] as Json?;
        return RefreshList(
          reload: reload,
          children: [
            if (submitted)
              const Card(
                child: ListTile(
                  leading: Icon(Icons.check_circle_outline),
                  title: Text('Request submitted'),
                ),
              ),
            Text(
              text(row, 'request_number'),
              style: Theme.of(context).textTheme.headlineSmall,
            ),
            Text(
              statusLabel(row['status']),
              style: Theme.of(context).textTheme.titleMedium,
            ),
            Text(text(row['document_type'] as Json, 'name')),
            Text('Copies: ${row['copies']}'),
            Text('Submitted: ${manilaTime(row['submitted_at'])}'),
            if (staff) ...[
              Text('Student: ${person(row['student'] as Json?)}'),
              Text('Assigned to: ${person(row['assigned_to'] as Json?)}'),
            ],
            if (text(row, 'purpose').isNotEmpty)
              Text('Purpose: ${row['purpose']}'),
            if (text(row, 'release_instructions').isNotEmpty)
              Card(
                child: ListTile(
                  title: const Text('Release instructions'),
                  subtitle: Text(text(row, 'release_instructions')),
                ),
              ),
            if (actions != null) actions!(context, row, reload),
            if (release != null)
              Card(
                child: ListTile(
                  title: const Text('Release record'),
                  subtitle: Text(
                    [
                      manilaTime(release['released_at']),
                      'Recipient: ${text(release, 'recipient_name')}',
                      'Delivery: ${text(release, 'delivery_method')}',
                    ].join('\n'),
                  ),
                ),
              ),
            const Divider(height: 28),
            Text('Attachments', style: Theme.of(context).textTheme.titleLarge),
            if (records(row['attachments']).isEmpty)
              const Text('No attachments.'),
            for (final attachment in records(row['attachments']))
              ListTile(
                contentPadding: EdgeInsets.zero,
                leading: const Icon(Icons.attach_file),
                title: Text(text(attachment, 'original_name')),
                trailing: const Icon(Icons.open_in_new),
                onTap: () => openPage(
                  context,
                  AttachmentScreen(
                    api: api,
                    requestId: id,
                    attachment: attachment,
                  ),
                ),
              ),
            const Divider(height: 28),
            Text('Timeline', style: Theme.of(context).textTheme.titleLarge),
            if (records(row['timeline']).isEmpty)
              const Text('No timeline entries.'),
            for (final event in records(row['timeline']))
              ListTile(
                contentPadding: EdgeInsets.zero,
                leading: const Icon(Icons.history),
                title: Text(
                  event['event_type'] == 'ASSIGNED'
                      ? 'Assigned'
                      : statusLabel(event['to_status']),
                ),
                subtitle: Text(
                  [
                    manilaTime(event['created_at']),
                    text(event, 'actor'),
                  ].where((value) => value.isNotEmpty).join('\n'),
                ),
              ),
          ],
        );
      },
    ),
  );
}

class ProfileScreen extends StatelessWidget {
  const ProfileScreen({super.key, required this.api, required this.staff});
  final ApiClient api;
  final bool staff;

  @override
  Widget build(BuildContext context) => AsyncPane<Json>(
    load: () => api.get('me/'),
    builder: (context, row, reload) {
      final student = row['student_profile'] as Json?;
      return RefreshList(
        reload: reload,
        children: [
          Text(person(row), style: Theme.of(context).textTheme.headlineSmall),
          Text(staff ? 'Records personnel' : 'Student'),
          Text(text(row, 'username')),
          if (student != null) ...[
            Text(
              '${text(student, 'program')} · Year ${text(student, 'year_level')}',
            ),
          ],
          const SizedBox(height: 12),
          FilledButton(onPressed: api.signOut, child: const Text('Sign out')),
        ],
      );
    },
  );
}
