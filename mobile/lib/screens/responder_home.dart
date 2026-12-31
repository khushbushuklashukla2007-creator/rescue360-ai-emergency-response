import 'package:flutter/material.dart';
import '../api.dart';
import '../theme.dart';

class ResponderHomeScreen extends StatefulWidget {
  const ResponderHomeScreen({super.key, required this.api});
  final RescueApi api;

  @override
  State<ResponderHomeScreen> createState() => _ResponderHomeScreenState();
}

class _ResponderHomeScreenState extends State<ResponderHomeScreen> {
  bool _available = false;
  bool _loading = true;
  List<dynamic> _nearby = [];
  Map<String, dynamic>? _activeRescue;

  final _statuses = const ['Accepted', 'En Route', 'Arrived', 'Assistance Started', 'Resolved'];

  @override
  void initState() {
    super.initState();
    _loadNearby();
  }

  Future<void> _loadNearby() async {
    setState(() => _loading = true);
    try {
      final list = await widget.api.getNearbyEmergencies();
      if (!mounted) return;
      setState(() => _nearby = list);
    } catch (_) {}
    if (mounted) setState(() => _loading = false);
  }

  Future<void> _toggleAvailability(bool val) async {
    try {
      await widget.api.setAvailability(val);
      if (!mounted) return;
      setState(() => _available = val);
      await _loadNearby();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Error: $e')));
    }
  }

  Future<void> _accept(Map<String, dynamic> e) async {
    try {
      final res = await widget.api.acceptEmergency(e['id'].toString());
      if (!mounted) return;
      setState(() => _activeRescue = {...e, ...res});
      await _loadNearby();
    } catch (err) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Accept failed: $err')));
    }
  }

  Future<void> _updateStatus(String status) async {
    final id = _activeRescue?['id']?.toString() ?? _activeRescue?['emergency_id']?.toString();
    if (id == null) return;
    try {
      await widget.api.updateEmergencyStatus(id, status);
      if (!mounted) return;
      setState(() {
        if (status == 'Resolved') {
          _activeRescue = null;
        } else {
          _activeRescue = {...?_activeRescue, 'status': status};
        }
      });
      await _loadNearby();
    } catch (err) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Status update failed: $err')));
    }
  }

  @override
  Widget build(BuildContext context) {
    final rescue = _activeRescue;
    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        Card(
          child: SwitchListTile(
            title: Text(
              _available ? 'Online — Ready for Dispatch' : 'Offline',
              style: const TextStyle(fontWeight: FontWeight.w700),
            ),
            subtitle: const Text('Verified responders receive nearby SOS alerts'),
            value: _available,
            activeThumbColor: BeaconTheme.safeTeal,
            onChanged: _toggleAvailability,
          ),
        ),
        const SizedBox(height: 16),
        if (rescue != null) ...[
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Active Rescue: ${rescue['reference_code'] ?? rescue['emergency_id']}',
                    style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700, color: BeaconTheme.safeTeal),
                  ),
                  const SizedBox(height: 6),
                  Text('Current Status: ${rescue['status'] ?? 'Accepted'}'),
                  const SizedBox(height: 12),
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: _statuses
                        .map(
                          (s) => FilledButton.tonal(
                            onPressed: () => _updateStatus(s),
                            child: Text(s),
                          ),
                        )
                        .toList(),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 16),
        ],
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            const Text('Nearby Emergencies', style: TextStyle(fontSize: 20, fontWeight: FontWeight.w700)),
            IconButton(onPressed: _loadNearby, icon: const Icon(Icons.refresh)),
          ],
        ),
        const SizedBox(height: 8),
        if (_loading)
          const Center(child: CircularProgressIndicator())
        else if (_nearby.isEmpty)
          const Text('No nearby active requests.', style: TextStyle(color: BeaconTheme.mist))
        else
          ..._nearby.map((raw) {
            final e = raw as Map<String, dynamic>;
            return Card(
              margin: const EdgeInsets.only(bottom: 10),
              child: ListTile(
                leading: Icon(
                  Icons.warning_rounded,
                  color: e['priority'] == 'Critical' ? BeaconTheme.rescueRed : BeaconTheme.warningAmber,
                ),
                title: Text('${e['reference_code']} · ${e['category']} (${e['priority']})'),
                subtitle: Text('${e['status']} — ${e['description'] ?? ''}'),
                trailing: FilledButton(
                  onPressed: () => _accept(e),
                  child: const Text('Accept'),
                ),
              ),
            );
          }),
      ],
    );
  }
}
