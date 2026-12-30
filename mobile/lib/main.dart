import 'dart:async';
import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import 'package:url_launcher/url_launcher.dart';

const apiBaseUrl = String.fromEnvironment(
  'API_BASE_URL',
  defaultValue: 'http://10.0.2.2:8000', // Android emulator loopback to host FastAPI
);

/// The Beacon Design System tokens
class BeaconTheme {
  static const nightNavy = Color(0xFF07142B);
  static const raisedSurface = Color(0xFF10233F);
  static const elevatedSheet = Color(0xFF19325A);
  static const beaconWhite = Color(0xFFF7F9FC);
  static const mist = Color(0xFFAFC0D9);
  static const rescueRed = Color(0xFFFF3B47);
  static const safeTeal = Color(0xFF27D3B5);
  static const warningAmber = Color(0xFFFFB547);
}

void main() => runApp(const Rescue360MobileApp());

class Rescue360MobileApp extends StatelessWidget {
  const Rescue360MobileApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'RESCUE360',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        brightness: Brightness.dark,
        useMaterial3: true,
        scaffoldBackgroundColor: BeaconTheme.nightNavy,
        colorScheme: const ColorScheme.dark(
          surface: BeaconTheme.raisedSurface,
          primary: BeaconTheme.safeTeal,
          error: BeaconTheme.rescueRed,
          onPrimary: BeaconTheme.nightNavy,
          onSurface: BeaconTheme.beaconWhite,
        ),
      ),
      home: const MobileHomePage(),
    );
  }
}

class MobileHomePage extends StatefulWidget {
  const MobileHomePage({super.key});

  @override
  State<MobileHomePage> createState() => _MobileHomePageState();
}

class _MobileHomePageState extends State<MobileHomePage> {
  String _selectedCategory = 'Cardiac';
  String _statusText = 'HOLD 1.8s';
  double _holdProgress = 0;
  Timer? _holdTimer;
  String? _token;
  String? _lastReference;

  final _categories = const [
    'Cardiac',
    'Road Accident',
    'Fire',
    'Medical',
    'Personal Safety',
    'Natural Disaster',
    'Other',
  ];

  Future<void> _open112Dialer() async {
    final uri = Uri(scheme: 'tel', path: '112');
    // Only opens the Android phone dialer — never claims call connected
    await launchUrl(uri);
  }

  void _startHold() {
    _holdTimer?.cancel();
    const tick = Duration(milliseconds: 50);
    const totalMs = 1800;
    int elapsed = 0;
    _holdTimer = Timer.periodic(tick, (timer) {
      elapsed += 50;
      setState(() {
        _holdProgress = (elapsed / totalMs).clamp(0.0, 1.0);
        _statusText = '${((totalMs - elapsed) / 1000).clamp(0.0, 1.8).toStringAsFixed(1)}s';
      });
      if (elapsed >= totalMs) {
        timer.cancel();
        _triggerSOS();
      }
    });
  }

  void _cancelHold() {
    _holdTimer?.cancel();
    if (_holdProgress < 1.0) {
      setState(() {
        _holdProgress = 0;
        _statusText = 'HOLD 1.8s';
      });
    }
  }

  Future<void> _triggerSOS() async {
    setState(() => _statusText = 'SENDING...');
    try {
      if (_token == null) {
        setState(() {
          _holdProgress = 0;
          _statusText = 'SIGN IN FIRST';
        });
        return;
      }
      final res = await http.post(
        Uri.parse('$apiBaseUrl/emergencies/sos'),
        headers: {
          'Content-Type': 'application/json',
          'Authorization': 'Bearer $_token',
        },
        body: jsonEncode({
          'idempotency_key': 'mobile-${DateTime.now().millisecondsSinceEpoch}',
          'category': _selectedCategory,
          'priority': _selectedCategory == 'Cardiac' ? 'Critical' : null,
          'description': '$_selectedCategory SOS from Flutter Android app',
          'location_source': 'none',
          'manual_address': 'Device GPS permission required on real phone',
        }),
      );
      if (res.statusCode == 201) {
        final body = jsonDecode(res.body) as Map<String, dynamic>;
        setState(() {
          _lastReference = body['reference_code'] as String?;
          _statusText = 'SENT';
          _holdProgress = 0;
        });
      } else {
        setState(() {
          _statusText = 'RETRY';
          _holdProgress = 0;
        });
      }
    } catch (_) {
      setState(() {
        _statusText = 'OFFLINE — 112';
        _holdProgress = 0;
      });
    }
  }

  @override
  void dispose() {
    _holdTimer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        backgroundColor: BeaconTheme.nightNavy,
        title: const Text('RESCUE360'),
      ),
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            children: [
              const Text(
                'Press & Hold for SOS',
                style: TextStyle(fontSize: 28, fontWeight: FontWeight.w700),
              ),
              const SizedBox(height: 6),
              Text(
                _lastReference != null
                    ? 'Active Alert: $_lastReference'
                    : 'Hold 1.8s to avoid accidental alerts',
                style: const TextStyle(color: BeaconTheme.mist),
              ),
              const Spacer(),
              // Signature Three-Ring SOS Beacon
              GestureDetector(
                onTapDown: (_) => _startHold(),
                onTapUp: (_) => _cancelHold(),
                onTapCancel: _cancelHold,
                child: SizedBox(
                  width: 240,
                  height: 240,
                  child: Stack(
                    alignment: Alignment.center,
                    children: [
                      _ring(240, BeaconTheme.rescueRed.withValues(alpha: 0.16)),
                      _ring(200, BeaconTheme.rescueRed.withValues(alpha: 0.28)),
                      _ring(168, BeaconTheme.rescueRed.withValues(alpha: 0.42)),
                      SizedBox(
                        width: 222,
                        height: 222,
                        child: CircularProgressIndicator(
                          value: _holdProgress,
                          strokeWidth: 6,
                          color: BeaconTheme.rescueRed,
                          backgroundColor: Colors.transparent,
                        ),
                      ),
                      Container(
                        width: 148,
                        height: 148,
                        decoration: const BoxDecoration(
                          shape: BoxShape.circle,
                          color: BeaconTheme.rescueRed,
                        ),
                        child: Column(
                          mainAxisAlignment: MainAxisAlignment.center,
                          children: [
                            const Text(
                              'SOS',
                              style: TextStyle(fontSize: 42, fontWeight: FontWeight.w700),
                            ),
                            Text(
                              _statusText,
                              style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
              ),
              const Spacer(),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                alignment: WrapAlignment.center,
                children: _categories
                    .map(
                      (c) => ChoiceChip(
                        label: Text(c),
                        selected: _selectedCategory == c,
                        onSelected: (_) => setState(() => _selectedCategory = c),
                      ),
                    )
                    .toList(),
              ),
              const SizedBox(height: 20),
              // Always-accessible 112 dialer (works even when backend/AI is offline)
              SizedBox(
                width: double.infinity,
                height: 52,
                child: FilledButton.icon(
                  onPressed: _open112Dialer,
                  style: FilledButton.styleFrom(backgroundColor: BeaconTheme.rescueRed),
                  icon: const Icon(Icons.call),
                  label: const Text('CALL 112 (Opens Dialer)', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700)),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _ring(double size, Color borderColor) {
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        shape: BoxShape.circle,
        border: Border.all(color: borderColor, width: 1.5),
      ),
    );
  }
}
