import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'api.dart';
import 'ui.dart';

class AttachmentScreen extends StatelessWidget {
  const AttachmentScreen({
    super.key,
    required this.api,
    required this.requestId,
    required this.attachment,
  });
  final ApiClient api;
  final int requestId;
  final Json attachment;

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: Text(text(attachment, 'original_name'))),
    body: SafeArea(
      child: AsyncPane<Uint8List>(
        load: () => api.attachment(requestId, attachment['id'] as int),
        builder: (context, bytes, reload) =>
            attachment['content_type'] == 'application/pdf'
            ? _PdfPreview(bytes: bytes)
            : Center(
                child: InteractiveViewer(
                  child: Image.memory(
                    bytes,
                    fit: BoxFit.contain,
                    errorBuilder: (context, _, _) => StatusPane(
                      title: 'Could not display the attachment',
                      icon: Icons.broken_image_outlined,
                      onRetry: reload,
                    ),
                  ),
                ),
              ),
      ),
    ),
  );
}

class _PdfPreview extends StatefulWidget {
  const _PdfPreview({required this.bytes});
  final Uint8List bytes;

  @override
  State<_PdfPreview> createState() => _PdfPreviewState();
}

class _PdfPreviewState extends State<_PdfPreview> {
  static const _channel = MethodChannel('student_documents/pdf');
  int _page = 0;

  Future<Map<Object?, Object?>> _load() async {
    try {
      final page = await _channel.invokeMapMethod<Object?, Object?>('render', {
        'pdf': widget.bytes,
        'page': _page,
      });
      if (page == null) throw const ApiFailure('No preview is available.');
      return page;
    } on PlatformException {
      throw const ApiFailure(
        'This PDF could not be read. It may be damaged or password-protected.',
      );
    }
  }

  @override
  Widget build(BuildContext context) => AsyncPane<Map<Object?, Object?>>(
    key: ValueKey(_page),
    load: _load,
    builder: (context, data, _) {
      final count = data['count'] as int;
      return Column(
        children: [
          Expanded(
            child: Center(
              child: InteractiveViewer(
                child: Image.memory(
                  data['image'] as Uint8List,
                  fit: BoxFit.contain,
                ),
              ),
            ),
          ),
          Wrap(
            alignment: WrapAlignment.center,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              IconButton(
                tooltip: 'Previous page',
                onPressed: _page == 0 ? null : () => setState(() => _page--),
                icon: const Icon(Icons.chevron_left),
              ),
              Text('Page ${_page + 1} of $count'),
              IconButton(
                tooltip: 'Next page',
                onPressed: _page + 1 >= count
                    ? null
                    : () => setState(() => _page++),
                icon: const Icon(Icons.chevron_right),
              ),
            ],
          ),
        ],
      );
    },
  );
}
