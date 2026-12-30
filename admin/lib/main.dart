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
      setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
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
  Map<String, dynamic>? _analytics;
  List<dynamic> _emergencies = [];
  bool _loading = true;

  Map<String, String> get _headers => {'Authorization': 'Bearer ${widget.token}'};

  @override
  void initState() {
    super.initState();
    _loadData();
  }

  Future<void> _loadData() async {
    setState(() => _loading = true);
    final aRes = await http.get(Uri.parse('$apiBaseUrl/admin/analytics'), headers: _headers);
    final eRes = await http.get(Uri.parse('$apiBaseUrl/emergencies/active'), headers: _headers);
    if (!mounted) return;
    setState(() {
      if (aRes.statusCode == 200) _analytics = jsonDecode(aRes.body) as Map<String, dynamic>;
      if (eRes.statusCode == 200) _emergencies = jsonDecode(eRes.body) as List<dynamic>;
      _loading = false;
    });
  }

  @override
  Widget build(BuildContext context) {
    final a = _analytics ?? {};
    return Scaffold(
      appBar: AppBar(
        backgroundColor: BeaconColors.nightNavy,
        title: Text('RESCUE360 · ${widget.adminName}'),
        actions: [
          IconButton(onPressed: _loadData, icon: const Icon(Icons.refresh)),
        ],
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : ListView(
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
                ..._emergencies.map((raw) {
                  final e = raw as Map<String, dynamic>;
                  return Card(
                    margin: const EdgeInsets.only(bottom: 12),
                    child: ListTile(
                      leading: Icon(
                        Icons.warning_rounded,
                        color: e['priority'] == 'Critical'
                            ? BeaconColors.rescueRed
                            : BeaconColors.warningAmber,
                      ),
                      title: Text('${e['reference_code']} · ${e['category']} (${e['priority']})'),
                      subtitle: Text('${e['status']} — ${e['description'] ?? ''}'),
                    ),
                  );
                }),
              ],
            ),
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
