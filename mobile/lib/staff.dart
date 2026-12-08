import 'package:flutter/material.dart';

import 'api.dart';
import 'student.dart';
import 'ui.dart';

class StaffQueue extends StatefulWidget {
  const StaffQueue({super.key, required this.api});
  final ApiClient api;

  @override
  State<StaffQueue> createState() => _StaffQueueState();
}

class _StaffQueueState extends State<StaffQueue> {
  int _page = 1;

  @override
  Widget build(BuildContext context) => AsyncPane<Json>(
    revision: _page,
    load: () => widget.api.get(
      'staff/requests/',
      query: {'assigned': 'me', 'page': _page},
    ),
    builder: (context, data, reload) => RefreshList(
      reload: reload,
      children: [
        if (records(data['results']).isEmpty)
          const ListTile(title: Text('No requests in this queue.')),
        for (final row in records(data['results']))
          RequestTile(
            row: row,
            extra: person(row['student'] as Json?),
            onTap: () async {
              await openPage(
                context,
                staffDetail(widget.api, row['id'] as int),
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

const _actionLabels = {
  'start-verification': 'Start verification',
  'confirm-complete': 'Confirm completeness',
  'reject': 'Reject request',
  'mark-ready': 'Mark ready for release',
  'release': 'Record release',
};

const _statusActions = {
  'SUBMITTED': ['start-verification'],
  'UNDER_VERIFICATION': ['confirm-complete', 'reject'],
  'FOR_PROCESSING': ['mark-ready'],
  'READY_FOR_RELEASE': ['release'],
};

Widget staffDetail(ApiClient api, int id) => RequestDetail(
  api: api,
  id: id,
  staff: true,
  actions: (context, row, reload) {
    final actions = _statusActions[row['status']] ?? const [];
    return Wrap(
      spacing: 8,
      runSpacing: 4,
      children: [
        for (final action in actions)
          OutlinedButton(
            onPressed: () async {
              final result = await openPage<bool>(
                context,
                StaffAction(api: api, request: row, action: action),
              );
              if (result == true) await reload();
            },
            child: Text(_actionLabels[action]!),
          ),
      ],
    );
  },
);

class StaffAction extends StatelessWidget {
  const StaffAction({
    super.key,
    required this.api,
    required this.request,
    required this.action,
  });
  final ApiClient api;
  final Json request;
  final String action;

  List<FieldSpec> _fields({String instructions = ''}) => switch (action) {
    'start-verification' => const [
      FieldSpec('note', 'Verification note (optional)', lines: 3),
    ],
    'confirm-complete' => const [
      FieldSpec(
        'completeness_confirmed',
        'I confirm the requirements are complete',
        checkbox: true,
        required: true,
      ),
      FieldSpec('note', 'Note (optional)', lines: 3),
    ],
    'reject' => const [],
    'mark-ready' => [
      FieldSpec(
        'release_instructions',
        'Release instructions',
        required: true,
        lines: 4,
        initial: instructions,
      ),
    ],
    'release' => const [
      FieldSpec('delivery_method', 'Delivery method', required: true, max: 150),
      FieldSpec('recipient_name', 'Recipient name', required: true, max: 150),
    ],
    _ => const [],
  };

  Widget _form(BuildContext context, {String instructions = ''}) => DataForm(
    heading: text(request, 'request_number'),
    label: _actionLabels[action]!,
    fields: _fields(instructions: instructions),
    submit: (data) async {
      await api.post('staff/requests/${request['id']}/$action/', data);
    },
    saved: () => Navigator.pop(context, true),
  );

  Future<String> _defaultInstructions() async {
    final document = request['document_type'] as Json;
    try {
      return text(
        await api.get('document-types/${document['id']}/'),
        'default_release_instructions',
      );
    } on ApiFailure catch (error) {
      if (error.status == 404) return ''; // A historical request can reference a retired catalog entry.
      rethrow;
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: Text(_actionLabels[action]!)),
    body: SafeArea(
      child: action == 'mark-ready'
          ? AsyncPane<String>(
              load: _defaultInstructions,
              builder: (context, instructions, _) =>
                  _form(context, instructions: instructions),
            )
          : _form(context),
    ),
  );
}
