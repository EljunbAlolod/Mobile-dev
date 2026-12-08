import 'package:flutter/material.dart';

import 'api.dart';

const statuses = {
  'SUBMITTED': 'Submitted',
  'UNDER_VERIFICATION': 'Under Verification',
  'FOR_PROCESSING': 'For Processing',
  'READY_FOR_RELEASE': 'Ready for Release',
  'RELEASED': 'Released',
  'REJECTED': 'Rejected',
};

List<Json> records(Object? value) => (value as List? ?? []).cast<Json>();
String text(Json row, String key) => row[key]?.toString() ?? '';
String statusLabel(Object? value) => statuses[value] ?? value?.toString() ?? '';
String person(Json? row) {
  if (row == null) return 'Unassigned';
  final name = '${text(row, 'first_name')} ${text(row, 'last_name')}'.trim();
  return name.isEmpty
      ? text(
          row,
          row.containsKey('student_number') ? 'student_number' : 'username',
        )
      : name;
}

String manilaTime(Object? value) {
  final dateTime = DateTime.tryParse(value?.toString() ?? '');
  if (dateTime == null) return '';
  final date = dateTime.toUtc().add(const Duration(hours: 8));
  String two(int number) => number.toString().padLeft(2, '0');
  return '${date.year}-${two(date.month)}-${two(date.day)} ${two(date.hour)}:${two(date.minute)} (Manila)';
}

String errorMessage(Object error) => error is ApiFailure
    ? error.message
    : 'Something went wrong. Please try again.';

Future<T?> openPage<T>(BuildContext context, Widget page) =>
    Navigator.of(context).push<T>(MaterialPageRoute(builder: (_) => page));

class StatusPane extends StatelessWidget {
  const StatusPane({
    super.key,
    required this.title,
    required this.icon,
    this.message,
    this.onRetry,
  });

  final String title;
  final IconData icon;
  final String? message;
  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) => Center(
    child: SingleChildScrollView(
      padding: const EdgeInsets.all(24),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 38),
          const SizedBox(height: 12),
          Text(
            title,
            style: Theme.of(context).textTheme.titleLarge,
            textAlign: TextAlign.center,
          ),
          if (message != null) ...[
            const SizedBox(height: 8),
            Text(message!, textAlign: TextAlign.center),
          ],
          if (onRetry != null) ...[
            const SizedBox(height: 12),
            OutlinedButton(onPressed: onRetry, child: const Text('Retry')),
          ],
        ],
      ),
    ),
  );
}

class AsyncPane<T> extends StatefulWidget {
  const AsyncPane({
    super.key,
    required this.load,
    required this.builder,
    this.revision,
  });

  final Future<T> Function() load;
  final Widget Function(
    BuildContext context,
    T value,
    Future<void> Function() reload,
  )
  builder;
  final Object? revision;

  @override
  State<AsyncPane<T>> createState() => _AsyncPaneState<T>();
}

class _AsyncPaneState<T> extends State<AsyncPane<T>> {
  late Future<T> _future;

  @override
  void initState() {
    super.initState();
    _future = Future<T>.sync(widget.load);
  }

  @override
  void didUpdateWidget(covariant AsyncPane<T> oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.revision != widget.revision) {
      _future = Future<T>.sync(widget.load);
    }
  }

  Future<void> _reload() async {
    if (!mounted) return;
    final pending = Future<T>.sync(widget.load);
    setState(() {
      _future = pending;
    });
    try {
      await pending;
    } on Object {
      /* The pane displays the error. */
    }
  }

  @override
  Widget build(BuildContext context) => FutureBuilder<T>(
    key: ValueKey(widget.revision),
    future: _future,
    builder: (context, snapshot) {
      if (snapshot.connectionState != ConnectionState.done) {
        if (snapshot.hasData) {
          return Stack(
            children: [
              widget.builder(context, snapshot.data as T, _reload),
              const LinearProgressIndicator(),
            ],
          );
        }
        return const Center(
          child: CircularProgressIndicator(semanticsLabel: 'Loading'),
        );
      }
      if (snapshot.hasError) {
        final error = snapshot.error!;
        final offline = error is ApiFailure && error.offline;
        return StatusPane(
          title: offline ? 'Connection unavailable' : 'Could not load',
          icon: offline ? Icons.wifi_off : Icons.error_outline,
          message: errorMessage(error),
          onRetry: _reload,
        );
      }
      return widget.builder(context, snapshot.data as T, _reload);
    },
  );
}

class RefreshList extends StatelessWidget {
  const RefreshList({super.key, required this.reload, required this.children});

  final Future<void> Function() reload;
  final List<Widget> children;

  @override
  Widget build(BuildContext context) => RefreshIndicator(
    onRefresh: reload,
    child: ListView(
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
      physics: const AlwaysScrollableScrollPhysics(),
      children: children,
    ),
  );
}

class PageButtons extends StatelessWidget {
  const PageButtons({
    super.key,
    required this.data,
    required this.page,
    required this.onPage,
  });

  final Json data;
  final int page;
  final ValueChanged<int> onPage;

  @override
  Widget build(BuildContext context) {
    if (data['next'] == null && page == 1) return const SizedBox.shrink();
    return Wrap(
      alignment: WrapAlignment.center,
      spacing: 10,
      crossAxisAlignment: WrapCrossAlignment.center,
      children: [
        OutlinedButton(
          onPressed: page > 1 ? () => onPage(page - 1) : null,
          child: const Text('Previous'),
        ),
        Text('Page $page'),
        OutlinedButton(
          onPressed: data['next'] != null ? () => onPage(page + 1) : null,
          child: const Text('Next'),
        ),
      ],
    );
  }
}

class FormMessage extends StatelessWidget {
  const FormMessage(this.message, {super.key});
  final String message;

  @override
  Widget build(BuildContext context) => Semantics(
    liveRegion: true,
    child: Padding(
      padding: const EdgeInsets.symmetric(vertical: 12),
      child: Text(
        message,
        style: TextStyle(color: Theme.of(context).colorScheme.error),
      ),
    ),
  );
}

class FormScroll extends StatelessWidget {
  const FormScroll({super.key, required this.children});
  final List<Widget> children;

  @override
  Widget build(BuildContext context) => SingleChildScrollView(
    padding: const EdgeInsets.all(20),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: children,
    ),
  );
}

class FieldSpec {
  const FieldSpec(
    this.key,
    this.label, {
    this.initial,
    this.required = false,
    this.checkbox = false,
    this.password = false,
    this.lines = 1,
    this.max,
    this.min,
    this.choices,
    this.keyboard,
  });

  final String key;
  final String label;
  final Object? initial;
  final bool required;
  final bool checkbox;
  final bool password;
  final int lines;
  final int? max;
  final int? min;
  final Map<String, String>? choices;
  final TextInputType? keyboard;
}

class DataForm extends StatefulWidget {
  const DataForm({
    super.key,
    required this.label,
    required this.fields,
    required this.submit,
    this.heading,
    this.saved,
  });
  final String label;
  final String? heading;
  final List<FieldSpec> fields;
  final Future<void> Function(Json) submit;
  final VoidCallback? saved;

  @override
  State<DataForm> createState() => _DataFormState();
}

class _DataFormState extends State<DataForm> {
  final _key = GlobalKey<FormState>();
  late final Json _values = {
    for (final field in widget.fields)
      field.key: field.initial ?? (field.checkbox ? false : ''),
  };
  Map<String, String> _errors = {};
  String? _message;
  bool _busy = false;

  Future<void> _submit() async {
    if (!_key.currentState!.validate()) return;
    setState(() {
      _errors = {};
      _message = null;
      _busy = true;
    });
    FocusScope.of(context).unfocus();
    try {
      await widget.submit(Map.of(_values));
      if (mounted) widget.saved?.call();
    } on Object catch (error) {
      if (!mounted) return;
      setState(() {
        _errors = error is ApiFailure ? error.fields : {};
        final known = widget.fields.map((field) => field.key).toSet();
        final other = _errors.entries
            .where((entry) => !known.contains(entry.key))
            .map((entry) => entry.value)
            .join(' ');
        _message = other.isEmpty
            ? errorMessage(error)
            : '${errorMessage(error)} $other';
      });
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  InputDecoration _decoration(FieldSpec field) => InputDecoration(
    labelText: field.label,
    errorText: _errors[field.key],
    border: const OutlineInputBorder(),
  );

  Widget _field(FieldSpec field) {
    final choices = field.choices;
    if (field.checkbox) {
      return FormField<bool>(
        initialValue: _values[field.key] as bool,
        validator: (value) => field.required && value != true
            ? 'Confirm this before continuing.'
            : null,
        builder: (state) => CheckboxListTile(
          contentPadding: EdgeInsets.zero,
          title: Text(field.label),
          subtitle: state.errorText != null || _errors[field.key] != null
              ? FormMessage(state.errorText ?? _errors[field.key]!)
              : null,
          value: state.value,
          onChanged: _busy
              ? null
              : (value) {
                  state.didChange(value);
                  _values[field.key] = value ?? false;
                },
        ),
      );
    }
    if (choices != null) {
      return DropdownButtonFormField<String>(
        isExpanded: true,
        decoration: _decoration(field),
        initialValue: choices.containsKey(_values[field.key])
            ? _values[field.key] as String
            : null,
        items: [
          for (final entry in choices.entries)
            DropdownMenuItem(
              value: entry.key,
              child: Text(entry.value, overflow: TextOverflow.ellipsis),
            ),
        ],
        onChanged: _busy
            ? null
            : (value) {
                _values[field.key] = value ?? '';
              },
        validator: (value) =>
            field.required && value == null ? 'Choose an option.' : null,
      );
    }
    return TextFormField(
      initialValue: _values[field.key] as String,
      enabled: !_busy,
      keyboardType: field.keyboard,
      obscureText: field.password,
      maxLines: field.lines,
      maxLength: field.max,
      autocorrect: !field.password,
      enableSuggestions: !field.password,
      decoration: _decoration(field),
      onChanged: (value) {
        _values[field.key] = field.password ? value : value.trim();
      },
      validator: (value) {
        final length =
            (field.password ? value ?? '' : value?.trim() ?? '').runes.length;
        if (field.required && length == 0) return 'This field is required.';
        if (field.min != null && length < field.min!) {
          return 'Enter at least ${field.min} characters.';
        }
        if (field.max != null && length > field.max!) {
          return 'Enter at most ${field.max} characters.';
        }
        return null;
      },
    );
  }

  @override
  Widget build(BuildContext context) => Form(
    key: _key,
    child: FormScroll(
      children: [
        if (widget.heading != null) ...[
          Text(widget.heading!, style: Theme.of(context).textTheme.titleLarge),
          const SizedBox(height: 18),
        ],
        for (final field in widget.fields)
          Padding(
            padding: const EdgeInsets.only(bottom: 14),
            child: _field(field),
          ),
        if (_message != null) FormMessage(_message!),
        if (_busy) const LinearProgressIndicator(),
        FilledButton(
          onPressed: _busy ? null : _submit,
          child: Text(widget.label),
        ),
      ],
    ),
  );
}
