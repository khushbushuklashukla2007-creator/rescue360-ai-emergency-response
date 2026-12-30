import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';
import '../api.dart';
import '../theme.dart';

class FirstAidScreen extends StatefulWidget {
  const FirstAidScreen({super.key, required this.api});
  final RescueApi api;

  @override
  State<FirstAidScreen> createState() => _FirstAidScreenState();
}

class _FirstAidScreenState extends State<FirstAidScreen> {
  final _queryCtrl = TextEditingController();
  bool _loading = false;
  Map<String, dynamic>? _result;
  String? _error;

  final _quickTopics = const [
    'CPR cardiac arrest',
    'Severe bleeding',
    'Burn scald',
    'Choking',
    'Road accident',
    'Fire evacuation',
  ];

  Future<void> _ask([String? preset]) async {
    final q = (preset ?? _queryCtrl.text).trim();
    if (q.isEmpty) return;
    if (preset != null) _queryCtrl.text = preset;
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final res = await widget.api.askFirstAid(q);
      if (!mounted) return;
      setState(() => _result = res);
    } catch (e) {
      if (!mounted) return;
      setState(() => _error = 'Guidance unavailable. Call 112 immediately.');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  void dispose() {
    _queryCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final sources = (_result?['sources'] as List?) ?? const [];
    final steps = (_result?['steps'] as List?) ?? const [];
    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        const Text('AI First-Aid Assistant', style: TextStyle(fontSize: 22, fontWeight: FontWeight.w700)),
        const SizedBox(height: 4),
        const Text(
          'Grounded in approved RESCUE360 first-aid docs. Never diagnoses.',
          style: TextStyle(color: BeaconTheme.mist, fontSize: 13),
        ),
        const SizedBox(height: 14),
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: _quickTopics
              .map((t) => ActionChip(label: Text(t), onPressed: () => _ask(t)))
              .toList(),
        ),
        const SizedBox(height: 14),
        Row(
          children: [
            Expanded(
              child: TextField(
                controller: _queryCtrl,
                decoration: const InputDecoration(hintText: 'Ask: e.g. heavy bleeding, choking...'),
                onSubmitted: (_) => _ask(),
              ),
            ),
            const SizedBox(width: 8),
            IconButton.filled(
              onPressed: _loading ? null : () => _ask(),
              icon: const Icon(Icons.send),
            ),
          ],
        ),
        const SizedBox(height: 16),
        if (_loading) const Center(child: CircularProgressIndicator()),
        if (_error != null)
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Text(_error!, style: const TextStyle(color: BeaconTheme.warningAmber)),
            ),
          ),
        if (_result != null && !_loading)
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    (_result?['summary'] ?? _result?['guidance'] ?? 'Follow emergency steps below.').toString(),
                    style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w600),
                  ),
                  if (steps.isNotEmpty) ...[
                    const SizedBox(height: 12),
                    ...steps.asMap().entries.map(
                          (e) => Padding(
                            padding: const EdgeInsets.only(bottom: 6),
                            child: Text('${e.key + 1}. ${e.value}'),
                          ),
                        ),
                  ],
                  if (sources.isNotEmpty) ...[
                    const Divider(height: 24),
                    const Text('Sources:', style: TextStyle(fontSize: 12, color: BeaconTheme.safeTeal, fontWeight: FontWeight.w700)),
                    ...sources.map((s) => Text('• $s', style: const TextStyle(fontSize: 12, color: BeaconTheme.mist))),
                  ],
                ],
              ),
            ),
          ),
        const SizedBox(height: 16),
        OutlinedButton.icon(
          onPressed: () => launchUrl(Uri(scheme: 'tel', path: '112')),
          icon: const Icon(Icons.call, color: BeaconTheme.rescueRed),
          label: const Text('CALL 112 (Opens Dialer)'),
        ),
      ],
    );
  }
}
