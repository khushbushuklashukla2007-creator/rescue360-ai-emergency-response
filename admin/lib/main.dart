import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;

const apiBaseUrl = String.fromEnvironment(
  'API_BASE_URL',
  defaultValue: 'http://127.0.0.1:8000',
);

/// The Beacon Design System Palette
class BeaconColors {
  static const nightNavy = Color(0xFF07142B);
  static const raisedSurface = Color(0xFF10233F);
  static const elevatedSheet = Color(0xFF19325A);
  static const beaconWhite = Color(0xFFF7F9FC);
  static const mist = Color(0xFFAFC0D9);
  static const rescueRed = Color(0xFFFF3B47);
  static const safeTeal = Color(0xFF27D3B5);
  static const warningAmber = Color(0xFFFFB547);
  static const outline = Color(0xFF2B4670);
}

void main() => runApp(const Rescue360AdminApp());

class Rescue360AdminApp extends StatelessWidget {
  const Rescue360AdminApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'RESCUE360 Admin Command',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        brightness: Brightness.dark,
        useMaterial3: true,
        scaffoldBackgroundColor: BeaconColors.nightNavy,
        colorScheme: const ColorScheme.dark(
          surface: BeaconColors.raisedSurface,
          primary: BeaconColors.safeTeal,
          secondary: BeaconColors.elevatedSheet,
          error: BeaconColors.rescueRed,
          onPrimary: BeaconColors.nightNavy,
          onSurface: BeaconColors.beaconWhite,
        ),
        cardTheme: CardThemeData(
          color: BeaconColors.raisedSurface,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(20),
            side: const BorderSide(color: BeaconColors.outline, width: 1),
          ),
        ),
      ),
      home: const AdminLoginPage(),
    );
  }
}

class AdminLoginPage extends StatefulWidget {
  const AdminLoginPage({super.key});

  @override
  State<AdminLoginPage> createState() => _AdminLoginPageState();
}

class _AdminLoginPageState extends State<AdminLoginPage> {
  final _emailCtrl = TextEditingController(text: 'admin@rescue360.demo');
  final _passCtrl = TextEditingController();
  bool _loading = false;
  String? _error;

  Future<void> _signIn() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final res = await http.post(
        Uri.parse('$apiBaseUrl/auth/login'),
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode({
          'email': _emailCtrl.text.trim(),
          'password': _passCtrl.text,
        }),
      );
      if (res.statusCode != 200) {
        throw Exception('Invalid credentials (${res.statusCode})');
      }
      final data = jsonDecode(res.body) as Map<String, dynamic>;
      final role = data['user']['role'] as String;
      if (role != 'admin') {
        throw Exception('Admin role required for command dashboard.');
      }
      if (!mounted) return;
      Navigator.of(context).pushReplacement(
        MaterialPageRoute(
          builder: (_) => CommandDashboardPage(
            token: data['access_token'] as String,
            adminName: data['user']['full_name'] as String,
          ),
        ),
      );
    } catch (e) {
      setState(() => _error = e.toString().replaceFirst('Exception: ', ''));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  void dispose() {
    _emailCtrl.dispose();
    _passCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 440),
          child: Card(
            child: Padding(
              padding: const EdgeInsets.all(28),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const Text(
                    'RESCUE360 COMMAND',
                    style: TextStyle(fontSize: 26, fontWeight: FontWeight.w700),
                  ),
                  const SizedBox(height: 6),
                  const Text(
                    'Administrator Console — The Beacon',
                    style: TextStyle(color: BeaconColors.mist),
                  ),
                  const SizedBox(height: 22),
                  TextField(
                    controller: _emailCtrl,
                    decoration: const InputDecoration(
                      labelText: 'Admin Email',
                      border: OutlineInputBorder(),
                    ),
                  ),
                  const SizedBox(height: 14),
                  TextField(
                    controller: _passCtrl,
                    obscureText: true,
                    decoration: const InputDecoration(
                      labelText: 'Password',
                      border: OutlineInputBorder(),
                    ),
                  ),
                  if (_error != null) ...[
                    const SizedBox(height: 12),
                    Text(_error!, style: const TextStyle(color: BeaconColors.rescueRed)),
                  ],
                  const SizedBox(height: 20),
                  FilledButton(
                    onPressed: _loading ? null : _signIn,
                    style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(48)),
                    child: Text(_loading ? 'Signing in...' : 'Open Command Center'),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class CommandDashboardPage extends StatefulWidget {
  const CommandDashboardPage({
    super.key,
    required this.token,
    required this.adminName,
  });

  final String token;
  final String adminName;

  @override
  State<CommandDashboardPage> createState() => _CommandDashboardPageState();
}

class _CommandDashboardPageState extends State<CommandDashboardPage> {
  int _navIndex = 0;
  Map<String, dynamic>? _analytics;
  List<dynamic> _emergencies = [];
  List<dynamic> _responders = [];
  List<dynamic> _users = [];
  List<dynamic> _auditLogs = [];
  bool _loading = true;
  String? _error;

  Map<String, String> get _headers => {
        'Authorization': 'Bearer ${widget.token}',
        'Content-Type': 'application/json',
      };

  @override
  void initState() {
    super.initState();
    _loadData();
  }

  Future<void> _loadData() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final responses = await Future.wait([
        http.get(Uri.parse('$apiBaseUrl/admin/analytics'), headers: _headers),
        http.get(Uri.parse('$apiBaseUrl/emergencies/active'), headers: _headers),
        http.get(Uri.parse('$apiBaseUrl/admin/responders'), headers: _headers),
        http.get(Uri.parse('$apiBaseUrl/admin/users'), headers: _headers),
        http.get(Uri.parse('$apiBaseUrl/admin/audit-logs'), headers: _headers),
      ]);
      if (!mounted) return;
      setState(() {
        if (responses[0].statusCode == 200) _analytics = jsonDecode(responses[0].body) as Map<String, dynamic>;
        if (responses[1].statusCode == 200) _emergencies = jsonDecode(responses[1].body) as List<dynamic>;
        if (responses[2].statusCode == 200) _responders = jsonDecode(responses[2].body) as List<dynamic>;
        if (responses[3].statusCode == 200) _users = jsonDecode(responses[3].body) as List<dynamic>;
        if (responses[4].statusCode == 200) _auditLogs = jsonDecode(responses[4].body) as List<dynamic>;
        _loading = false;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _error = 'Failed to load data: $e';
        _loading = false;
      });
    }
  }

  Future<void> _setResponderStatus(String responderId, String status) async {
    try {
      final res = await http.patch(
        Uri.parse('$apiBaseUrl/admin/responders/$responderId/verify'),
        headers: _headers,
        body: jsonEncode({'verification_status': status}),
      );
      if (res.statusCode == 200) {
        await _loadData();
      } else {
        if (!mounted) return;
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Update failed (${res.statusCode})')),
        );
      }
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Error: $e')));
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        backgroundColor: BeaconColors.nightNavy,
        title: Text('RESCUE360 · ${widget.adminName}'),
        actions: [
          IconButton(tooltip: 'Refresh', onPressed: _loadData, icon: const Icon(Icons.refresh)),
          IconButton(
            tooltip: 'Sign Out',
            onPressed: () => Navigator.of(context).pushReplacement(
              MaterialPageRoute(builder: (_) => const AdminLoginPage()),
            ),
            icon: const Icon(Icons.logout),
          ),
        ],
      ),
      body: Row(
        children: [
          NavigationRail(
            backgroundColor: BeaconColors.raisedSurface,
            selectedIndex: _navIndex,
            onDestinationSelected: (i) => setState(() => _navIndex = i),
            labelType: NavigationRailLabelType.all,
            destinations: const [
              NavigationRailDestination(icon: Icon(Icons.dashboard_outlined), label: Text('Command')),
              NavigationRailDestination(icon: Icon(Icons.local_hospital_outlined), label: Text('Responders')),
              NavigationRailDestination(icon: Icon(Icons.people_outline), label: Text('Users')),
              NavigationRailDestination(icon: Icon(Icons.history), label: Text('Audit Logs')),
            ],
          ),
          const VerticalDivider(width: 1, color: BeaconColors.outline),
          Expanded(
            child: _loading
                ? const Center(child: CircularProgressIndicator())
                : _error != null
                    ? Center(child: Text(_error!, style: const TextStyle(color: BeaconColors.rescueRed)))
                    : IndexedStack(
                        index: _navIndex,
                        children: [
                          _buildOverview(),
                          _buildResponders(),
                          _buildUsers(),
                          _buildAuditLogs(),
                        ],
                      ),
          ),
        ],
      ),
    );
  }

  Widget _buildOverview() {
    final a = _analytics ?? {};
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        Wrap(
          spacing: 16,
          runSpacing: 16,
          children: [
            _kpi('Active SOS', '${a['active_emergencies'] ?? 0}', BeaconColors.rescueRed),
            _kpi('Online Verified', '${a['online_responders'] ?? 0}', BeaconColors.safeTeal),
            _kpi('Resolved', '${a['resolved_emergencies'] ?? 0}', BeaconColors.beaconWhite),
            _kpi('Pending Verify', '${a['pending_responders'] ?? 0}', BeaconColors.warningAmber),
          ],
        ),
        const SizedBox(height: 24),
        const Text('Active Emergencies', style: TextStyle(fontSize: 20, fontWeight: FontWeight.w700)),
        const SizedBox(height: 12),
        if (_emergencies.isEmpty)
          const Text('No active emergencies right now.', style: TextStyle(color: BeaconColors.mist))
        else
          ..._emergencies.map((raw) {
            final e = raw as Map<String, dynamic>;
            return Card(
              margin: const EdgeInsets.only(bottom: 12),
              child: ListTile(
                leading: Icon(
                  Icons.warning_rounded,
                  color: e['priority'] == 'Critical' ? BeaconColors.rescueRed : BeaconColors.warningAmber,
                ),
                title: Text('${e['reference_code']} · ${e['category']} (${e['priority']})'),
                subtitle: Text('${e['status']} — ${e['description'] ?? ''}'),
              ),
            );
          }),
      ],
    );
  }

  Widget _buildResponders() {
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        const Text('Responder Verification', style: TextStyle(fontSize: 20, fontWeight: FontWeight.w700)),
        const SizedBox(height: 12),
        if (_responders.isEmpty)
          const Text('No responders found.', style: TextStyle(color: BeaconColors.mist))
        else
          ..._responders.map((raw) {
            final r = raw as Map<String, dynamic>;
            final status = r['verification_status']?.toString() ?? 'pending';
            final id = r['id']?.toString() ?? '';
            return Card(
              margin: const EdgeInsets.only(bottom: 12),
              child: ListTile(
                leading: Icon(
                  status == 'verified' ? Icons.verified_user : Icons.pending_actions,
                  color: status == 'verified' ? BeaconColors.safeTeal : BeaconColors.warningAmber,
                ),
                title: Text('${r['full_name'] ?? r['email'] ?? id}'),
                subtitle: Text('Status: $status · Online: ${r['is_available'] ?? false}'),
                trailing: Wrap(
                  spacing: 8,
                  children: [
                    if (status != 'verified')
                      FilledButton(
                        onPressed: () => _setResponderStatus(id, 'verified'),
                        child: const Text('Approve'),
                      ),
                    if (status != 'suspended')
                      OutlinedButton(
                        onPressed: () => _setResponderStatus(id, 'suspended'),
                        child: const Text('Suspend'),
                      ),
                  ],
                ),
              ),
            );
          }),
      ],
    );
  }

  Widget _buildUsers() {
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        const Text('All Users', style: TextStyle(fontSize: 20, fontWeight: FontWeight.w700)),
        const SizedBox(height: 12),
        if (_users.isEmpty)
          const Text('No users found.', style: TextStyle(color: BeaconColors.mist))
        else
          ..._users.map((raw) {
            final u = raw as Map<String, dynamic>;
            return Card(
              margin: const EdgeInsets.only(bottom: 10),
              child: ListTile(
                leading: const Icon(Icons.person_outline, color: BeaconColors.safeTeal),
                title: Text('${u['full_name'] ?? u['email']} (${u['role']})'),
                subtitle: Text('${u['email']} · ${u['phone'] ?? ''}'),
              ),
            );
          }),
      ],
    );
  }

  Widget _buildAuditLogs() {
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        const Text('System Audit Logs', style: TextStyle(fontSize: 20, fontWeight: FontWeight.w700)),
        const SizedBox(height: 12),
        if (_auditLogs.isEmpty)
          const Text('No audit log entries yet.', style: TextStyle(color: BeaconColors.mist))
        else
          ..._auditLogs.map((raw) {
            final log = raw as Map<String, dynamic>;
            return Card(
              margin: const EdgeInsets.only(bottom: 10),
              child: ListTile(
                leading: const Icon(Icons.receipt_long_outlined, color: BeaconColors.mist),
                title: Text('${log['action'] ?? 'event'} · ${log['entity_type'] ?? ''}'),
                subtitle: Text('${log['details'] ?? ''} · ${log['created_at'] ?? ''}'),
              ),
            );
          }),
      ],
    );
  }

  Widget _kpi(String label, String value, Color accent) {
    return SizedBox(
      width: 220,
      child: Card(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(label, style: const TextStyle(color: BeaconColors.mist, fontSize: 13)),
              const SizedBox(height: 8),
              Text(value, style: TextStyle(fontSize: 34, fontWeight: FontWeight.w700, color: accent)),
            ],
          ),
        ),
      ),
    );
  }
}
