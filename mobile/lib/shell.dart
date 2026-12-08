import 'package:flutter/material.dart';

import 'api.dart';
import 'staff.dart';
import 'student.dart';
import 'ui.dart';

class MobileShell extends StatefulWidget {
  const MobileShell({super.key, required this.api, required this.staff});
  final ApiClient api;
  final bool staff;

  @override
  State<MobileShell> createState() => _MobileShellState();
}

class _MobileShellState extends State<MobileShell> with WidgetsBindingObserver {
  int _tab = 0, _unread = 0, _revision = 0, _unreadRun = 0;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    if (!widget.staff) _readBadge();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      setState(() => _revision++);
      if (!widget.staff) _readBadge();
    }
  }

  Future<void> _readBadge() async {
    final run = ++_unreadRun;
    try {
      final result = await widget.api.get('notifications/');
      if (mounted && run == _unreadRun) {
        setState(() => _unread = result['unread_count'] as int? ?? 0);
      }
    } on Object {
      /* The inbox displays its own connection and API errors. */
    }
  }

  void _select(int index) {
    setState(() => _tab = index);
    if (!widget.staff) _readBadge();
  }

  @override
  Widget build(BuildContext context) {
    final api = widget.api;
    final staff = widget.staff;
    final titles = staff
        ? ['My queue', 'Profile']
        : ['Home', 'Catalog', 'My requests', 'Notifications', 'Profile'];
    final inbox = NavigationDestination(
      icon: Badge.count(
        count: _unread,
        isLabelVisible: _unread > 0,
        child: const Icon(Icons.notifications_outlined),
      ),
      label: 'Inbox',
    );
    final profile = ProfileScreen(api: api, staff: staff);
    return Scaffold(
      appBar: AppBar(
        title: Text(titles[_tab]),
        actions: [
          IconButton(
            tooltip: 'Sign out',
            icon: const Icon(Icons.logout),
            onPressed: api.signOut,
          ),
        ],
      ),
      body: SafeArea(
        child: staff
            ? switch (_tab) {
                0 => StaffQueue(api: api),
                _ => profile,
              }
            : switch (_tab) {
                0 => StudentHome(
                  api: api,
                  onCatalog: () => _select(1),
                  onRequests: () => _select(2),
                  onInbox: () => _select(3),
                  unread: _unread,
                  revision: _revision,
                ),
                1 => CatalogScreen(api: api),
                2 => MyRequests(api: api),
                3 => NotificationsScreen(
                  api: api,
                  revision: _revision,
                  onChange: _readBadge,
                ),
                _ => profile,
              },
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _tab,
        onDestinationSelected: _select,
        labelBehavior: NavigationDestinationLabelBehavior.onlyShowSelected,
        destinations: [
          if (staff)
            const NavigationDestination(
              icon: Icon(Icons.assignment_outlined),
              label: 'Queue',
            )
          else ...[
            const NavigationDestination(
              icon: Icon(Icons.home_outlined),
              label: 'Home',
            ),
            const NavigationDestination(
              icon: Icon(Icons.menu_book),
              label: 'Catalog',
            ),
            const NavigationDestination(
              icon: Icon(Icons.assignment_outlined),
              label: 'Requests',
            ),
          ],
          if (!staff) inbox,
          const NavigationDestination(
            icon: Icon(Icons.person_outline),
            label: 'Profile',
          ),
        ],
      ),
    );
  }
}

class NotificationsScreen extends StatefulWidget {
  const NotificationsScreen({
    super.key,
    required this.api,
    required this.revision,
    required this.onChange,
  });
  final ApiClient api;
  final int revision;
  final VoidCallback onChange;

  @override
  State<NotificationsScreen> createState() => _NotificationsScreenState();
}

class _NotificationsScreenState extends State<NotificationsScreen> {
  int _page = 1;
  bool _unreadOnly = false, _busy = false;
  String? _error;

  Future<void> _mark(String path, Future<void> Function() reload) async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await widget.api.post(path, {});
      if (!mounted) return;
      widget.onChange();
      if (_page != 1) {
        setState(() => _page = 1);
      } else {
        await reload();
      }
    } on Object catch (error) {
      if (mounted) setState(() => _error = errorMessage(error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => AsyncPane<Json>(
    revision: (widget.revision, _unreadOnly, _page),
    load: () => widget.api.get(
      'notifications/',
      query: {'page': _page, if (_unreadOnly) 'unread': 'true'},
    ),
    builder: (context, data, reload) => RefreshList(
      reload: () async {
        await reload();
        if (mounted) widget.onChange();
      },
      children: [
        Text(
          '${data['unread_count'] ?? 0} unread',
          style: Theme.of(context).textTheme.titleLarge,
        ),
        Wrap(
          spacing: 12,
          runSpacing: 6,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            FilterChip(
              label: const Text('Unread only'),
              selected: _unreadOnly,
              onSelected: _busy
                  ? null
                  : (value) => setState(() {
                      _unreadOnly = value;
                      _page = 1;
                    }),
            ),
            TextButton(
              onPressed: _busy || data['unread_count'] == 0
                  ? null
                  : () => _mark('notifications/read-all/', reload),
              child: const Text('Mark all read'),
            ),
          ],
        ),
        if (_busy) const LinearProgressIndicator(),
        if (_error != null) FormMessage(_error!),
        if (records(data['results']).isEmpty)
          const ListTile(title: Text('No notifications to show.')),
        for (final row in records(data['results']))
          Card(
            child: ListTile(
              leading: Icon(
                row['read_at'] == null
                    ? Icons.mark_email_unread_outlined
                    : Icons.mail_outline,
              ),
              title: Text(text(row, 'title')),
              subtitle: Text(
                '${text(row, 'body')}\n${manilaTime(row['created_at'])}',
              ),
              trailing: row['read_at'] == null
                  ? IconButton(
                      tooltip: 'Mark as read',
                      icon: const Icon(Icons.done),
                      onPressed: _busy
                          ? null
                          : () => _mark(
                              'notifications/${row['id']}/read/',
                              reload,
                            ),
                    )
                  : null,
            ),
          ),
        PageButtons(
          data: data,
          page: _page,
          onPage: (page) {
            if (!_busy) setState(() => _page = page);
          },
        ),
      ],
    ),
  );
}
