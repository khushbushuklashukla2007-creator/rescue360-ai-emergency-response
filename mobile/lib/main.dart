import 'package:flutter/material.dart';
import 'api.dart';
import 'screens/auth_screen.dart';
import 'screens/emergency_history_screen.dart';
import 'screens/family_contacts_screen.dart';
import 'screens/first_aid_screen.dart';
import 'screens/responder_home.dart';
import 'screens/victim_home.dart';
import 'theme.dart';

void main() => runApp(const Rescue360MobileApp());

class Rescue360MobileApp extends StatefulWidget {
  const Rescue360MobileApp({super.key});

  @override
  State<Rescue360MobileApp> createState() => _Rescue360MobileAppState();
}

class _Rescue360MobileAppState extends State<Rescue360MobileApp> {
  final RescueApi _api = RescueApi();
  int _tabIndex = 0;

  @override
  Widget build(BuildContext context) {
    final user = _api.user;
    final role = user?['role']?.toString() ?? 'victim';

    return MaterialApp(
      title: 'RESCUE360',
      debugShowCheckedModeBanner: false,
      theme: BeaconTheme.darkTheme(),
      home: user == null
          ? AuthScreen(
              api: _api,
              onAuthenticated: () => setState(() => _tabIndex = 0),
            )
          : Scaffold(
              appBar: AppBar(
                title: Text('RESCUE360 · ${role.toUpperCase()}'),
                actions: [
                  IconButton(
                    tooltip: 'Sign Out',
                    onPressed: () {
                      _api.logout();
                      setState(() => _tabIndex = 0);
                    },
                    icon: const Icon(Icons.logout),
                  ),
                ],
              ),
              body: role == 'responder'
                  ? ResponderHomeScreen(api: _api)
                  : IndexedStack(
                      index: _tabIndex,
                      children: [
                        VictimHomeScreen(api: _api),
                        FirstAidScreen(api: _api),
                        FamilyContactsScreen(api: _api),
                        EmergencyHistoryScreen(api: _api),
                      ],
                    ),
              bottomNavigationBar: role == 'responder'
                  ? null
                  : NavigationBar(
                      selectedIndex: _tabIndex,
                      onDestinationSelected: (i) => setState(() => _tabIndex = i),
                      destinations: const [
                        NavigationDestination(icon: Icon(Icons.sos), label: 'SOS'),
                        NavigationDestination(icon: Icon(Icons.medical_services_outlined), label: 'First Aid'),
                        NavigationDestination(icon: Icon(Icons.group_outlined), label: 'Contacts'),
                        NavigationDestination(icon: Icon(Icons.history), label: 'History'),
                      ],
                    ),
            ),
    );
  }
}
