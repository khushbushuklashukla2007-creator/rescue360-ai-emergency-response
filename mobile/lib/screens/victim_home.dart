import 'dart:async';
import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';
import '../api.dart';
import '../theme.dart';
import '../widgets/simulated_map.dart';

class VictimHomeScreen extends StatefulWidget {
  const VictimHomeScreen({super.key, required this.api});
  final RescueApi api;

  @override
  State<VictimHomeScreen> createState() => _VictimHomeScreenState();
}

class _VictimHomeScreenState extends State<VictimHomeScreen> {
  String _selectedCategory = 'Cardiac';
  String _statusText = 'HOLD 1.8s';
  double _holdProgress = 0;
  Timer? _holdTimer;
  Map<String, dynamic>? _activeEmergency;
  bool _sending = false;
  final _addressCtrl = TextEditingController();

  final _categories = const [
    'Cardiac',
    'Road Accident',
    'Fire',
    'Medical',
    'Personal Safety',
    'Natural Disaster',
    'Other',
  ];

  @override
  void initState() {
    super.initState();
    _refreshActive();
  }

  Future<void> _refreshActive() async {
    try {
      final list = await widget.api.getActiveEmergencies();
      if (!mounted) return;
      setState(() {
        _activeEmergency = list.isNotEmpty ? list.first as Map<String, dynamic> : null;
      });
    } catch (_) {}
  }

  Future<void> _open112Dialer() async {
    // Only opens the Android phone dialer — never claims call connected
    await launchUrl(Uri(scheme: 'tel', path: '112'));
  }

  void _startHold() {
    if (_sending) return;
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
    if (_holdProgress < 1.0 && !_sending) {
      setState(() {
        _holdProgress = 0;
        _statusText = 'HOLD 1.8s';
      });
    }
  }

  Future<void> _triggerSOS() async {
    setState(() {
      _sending = true;
      _statusText = 'SENDING...';
    });
    try {
      final res = await widget.api.triggerSos(
        idempotencyKey: 'mobile-${DateTime.now().millisecondsSinceEpoch}',
        category: _selectedCategory,
        priority: _selectedCategory == 'Cardiac' ? 'Critical' : null,
        description: '$_selectedCategory SOS from Flutter Android app',
        manualAddress: _addressCtrl.text.trim().isEmpty
            ? 'Manual/no-GPS fallback'
            : _addressCtrl.text.trim(),
      );
      if (!mounted) return;
      setState(() {
        _activeEmergency = res;
        _statusText = 'SENT';
        _holdProgress = 0;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _statusText = 'RETRY — 112';
        _holdProgress = 0;
      });
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  Future<void> _confirmCancel() async {
    final id = _activeEmergency?['id']?.toString();
    if (id == null) return;
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Cancel False Alarm?'),
        content: const Text('Only cancel if you are safe and do not need help.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Keep Active')),
          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Yes, Cancel')),
        ],
      ),
    );
    if (ok == true) {
      try {
        await widget.api.cancelEmergency(id, 'False alarm cancelled by victim');
        if (!mounted) return;
        setState(() {
          _activeEmergency = null;
          _statusText = 'HOLD 1.8s';
        });
      } catch (e) {
        if (!mounted) return;
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Cancel failed: $e')));
      }
    }
  }

  @override
  void dispose() {
    _holdTimer?.cancel();
    _addressCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final active = _activeEmergency;
    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        const Text(
          'Press & Hold for SOS',
          textAlign: TextAlign.center,
          style: TextStyle(fontSize: 26, fontWeight: FontWeight.w700),
        ),
        const SizedBox(height: 6),
        Text(
          active != null
              ? 'Active: ${active['reference_code']} · ${active['status']}'
              : 'Hold 1.8s to avoid accidental alerts',
          textAlign: TextAlign.center,
          style: TextStyle(color: active != null ? BeaconTheme.safeTeal : BeaconTheme.mist),
        ),
        const SizedBox(height: 24),
        // Signature Three-Ring SOS Beacon
        Center(
          child: GestureDetector(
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
                        const Text('SOS', style: TextStyle(fontSize: 42, fontWeight: FontWeight.w700)),
                        Text(_statusText, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700)),
                      ],
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
        const SizedBox(height: 20),
        if (active != null) ...[
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      const Icon(Icons.radar, color: BeaconTheme.safeTeal),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          '${active['reference_code']} · ${active['category']} (${active['priority']})',
                          style: const TextStyle(fontWeight: FontWeight.w700),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  Text('Status: ${active['status']}', style: const TextStyle(color: BeaconTheme.mist)),
                  const SizedBox(height: 12),
                  Row(
                    children: [
                      OutlinedButton.icon(
                        onPressed: _refreshActive,
                        icon: const Icon(Icons.refresh),
                        label: const Text('Refresh'),
                      ),
                      const SizedBox(width: 12),
                      TextButton(
                        onPressed: _confirmCancel,
                        child: const Text('Cancel Alarm', style: TextStyle(color: BeaconTheme.warningAmber)),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 12),
          SimulatedMapWidget(
            victimLabel: active['manual_address']?.toString() ?? 'Active SOS Location',
          ),
          const SizedBox(height: 16),
        ],
        const Text('Category', style: TextStyle(fontWeight: FontWeight.w600, color: BeaconTheme.mist)),
        const SizedBox(height: 8),
        Wrap(
          spacing: 8,
          runSpacing: 8,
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
        const SizedBox(height: 14),
        TextField(
          controller: _addressCtrl,
          decoration: const InputDecoration(
            labelText: 'Landmark / Address (fallback if no GPS)',
            prefixIcon: Icon(Icons.location_on_outlined),
          ),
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
