import 'package:flutter/material.dart';
import '../api.dart';
import '../theme.dart';

class FamilyContactsScreen extends StatefulWidget {
  const FamilyContactsScreen({super.key, required this.api});
  final RescueApi api;

  @override
  State<FamilyContactsScreen> createState() => _FamilyContactsScreenState();
}

class _FamilyContactsScreenState extends State<FamilyContactsScreen> {
  List<dynamic> _contacts = [];
  bool _loading = true;
  final _nameCtrl = TextEditingController();
  final _relCtrl = TextEditingController();
  final _phoneCtrl = TextEditingController();

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() => _loading = true);
    try {
      final list = await widget.api.getFamilyContacts();
      if (!mounted) return;
      setState(() => _contacts = list);
    } catch (_) {}
    if (mounted) setState(() => _loading = false);
  }

  Future<void> _add() async {
    if (_nameCtrl.text.trim().isEmpty || _phoneCtrl.text.trim().isEmpty) return;
    try {
      await widget.api.addFamilyContact(
        name: _nameCtrl.text.trim(),
        relationship: _relCtrl.text.trim().isEmpty ? 'Family' : _relCtrl.text.trim(),
        phone: _phoneCtrl.text.trim(),
      );
      _nameCtrl.clear();
      _relCtrl.clear();
      _phoneCtrl.clear();
      await _load();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Error: $e')));
    }
  }

  Future<void> _delete(String id) async {
    try {
      await widget.api.deleteFamilyContact(id);
      await _load();
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Delete failed: $e')));
    }
  }

  @override
  void dispose() {
    _nameCtrl.dispose();
    _relCtrl.dispose();
    _phoneCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        const Text('Trusted Family Contacts', style: TextStyle(fontSize: 22, fontWeight: FontWeight.w700)),
        const SizedBox(height: 12),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              children: [
                TextField(controller: _nameCtrl, decoration: const InputDecoration(labelText: 'Name')),
                const SizedBox(height: 10),
                TextField(controller: _relCtrl, decoration: const InputDecoration(labelText: 'Relationship')),
                const SizedBox(height: 10),
                TextField(
                  controller: _phoneCtrl,
                  keyboardType: TextInputType.phone,
                  decoration: const InputDecoration(labelText: 'Phone'),
                ),
                const SizedBox(height: 12),
                SizedBox(
                  width: double.infinity,
                  child: FilledButton.icon(
                    onPressed: _add,
                    icon: const Icon(Icons.person_add),
                    label: const Text('Add Contact'),
                  ),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 16),
        if (_loading)
          const Center(child: CircularProgressIndicator())
        else if (_contacts.isEmpty)
          const Text('No trusted contacts yet.', style: TextStyle(color: BeaconTheme.mist))
        else
          ..._contacts.map((raw) {
            final c = raw as Map<String, dynamic>;
            return Card(
              margin: const EdgeInsets.only(bottom: 10),
              child: ListTile(
                leading: const Icon(Icons.shield_outlined, color: BeaconTheme.safeTeal),
                title: Text('${c['name']} (${c['relationship'] ?? 'Family'})'),
                subtitle: Text(c['phone']?.toString() ?? ''),
                trailing: IconButton(
                  icon: const Icon(Icons.delete_outline, color: BeaconTheme.rescueRed),
                  onPressed: () => _delete(c['id'].toString()),
                ),
              ),
            );
          }),
      ],
    );
  }
}
