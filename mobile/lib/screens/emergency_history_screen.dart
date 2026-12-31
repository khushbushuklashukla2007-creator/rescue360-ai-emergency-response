import 'package:flutter/material.dart';
import '../api.dart';
import '../theme.dart';

class EmergencyHistoryScreen extends StatefulWidget {
  const EmergencyHistoryScreen({super.key, required this.api});
  final RescueApi api;

  @override
  State<EmergencyHistoryScreen> createState() => _EmergencyHistoryScreenState();
}

class _EmergencyHistoryScreenState extends State<EmergencyHistoryScreen> {
  List<dynamic> _history = [];
  bool _loading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final list = await widget.api.getEmergencyHistory();
      if (!mounted) return;
      setState(() => _history = list);
    } catch (e) {
      if (!mounted) return;
      setState(() => _error = 'Failed to load history: $e');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            const Text('Emergency History', style: TextStyle(fontSize: 22, fontWeight: FontWeight.w700)),
            IconButton(onPressed: _load, icon: const Icon(Icons.refresh)),
          ],
        ),
        const SizedBox(height: 12),
        if (_loading)
          const Center(child: CircularProgressIndicator())
        else if (_error != null)
          Text(_error!, style: const TextStyle(color: BeaconTheme.rescueRed))
        else if (_history.isEmpty)
          const Text('No past emergencies recorded.', style: TextStyle(color: BeaconTheme.mist))
        else
          ..._history.map((raw) {
            final e = raw as Map<String, dynamic>;
            final resolved = e['status'] == 'Resolved';
            return Card(
              margin: const EdgeInsets.only(bottom: 10),
              child: ListTile(
                leading: Icon(
                  resolved ? Icons.check_circle_outline : Icons.history,
                  color: resolved ? BeaconTheme.safeTeal : BeaconTheme.warningAmber,
                ),
                title: Text('${e['reference_code']} · ${e['category']} (${e['priority']})'),
                subtitle: Text('${e['status']} — ${e['description'] ?? ''}'),
              ),
            );
          }),
      ],
    );
  }
}
