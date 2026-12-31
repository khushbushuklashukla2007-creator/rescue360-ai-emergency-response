import 'dart:convert';
import 'package:http/http.dart' as http;

const apiBaseUrl = String.fromEnvironment(
  'API_BASE_URL',
  defaultValue: 'http://10.0.2.2:8000', // Android emulator loopback to host FastAPI
);

class RescueApi {
  String? token;
  Map<String, dynamic>? user;

  Map<String, String> get _headers => {
        'Content-Type': 'application/json',
        if (token != null) 'Authorization': 'Bearer $token',
      };

  Future<Map<String, dynamic>> login(String email, String password) async {
    final res = await http.post(
      Uri.parse('$apiBaseUrl/auth/login'),
      headers: _headers,
      body: jsonEncode({'email': email, 'password': password}),
    );
    if (res.statusCode != 200) {
      throw Exception(_extractError(res));
    }
    final data = jsonDecode(res.body) as Map<String, dynamic>;
    token = data['access_token'] as String;
    user = data['user'] as Map<String, dynamic>;
    return data;
  }

  Future<Map<String, dynamic>> register({
    required String fullName,
    required String email,
    required String phone,
    required String password,
    required String role,
  }) async {
    final res = await http.post(
      Uri.parse('$apiBaseUrl/auth/register'),
      headers: _headers,
      body: jsonEncode({
        'full_name': fullName,
        'email': email,
        if (phone.trim().isNotEmpty) 'phone': phone.trim(),
        'password': password,
        'role': role,
      }),
    );
    if (res.statusCode != 201 && res.statusCode != 200) {
      throw Exception(_extractError(res));
    }
    final data = jsonDecode(res.body) as Map<String, dynamic>;
    token = data['access_token'] as String;
    user = data['user'] as Map<String, dynamic>;
    return data;
  }

  void logout() {
    token = null;
    user = null;
  }

  Future<Map<String, dynamic>> triggerSos({
    required String idempotencyKey,
    required String category,
    String? priority,
    String? description,
    String? manualAddress,
    double? latitude,
    double? longitude,
  }) async {
    final res = await http.post(
      Uri.parse('$apiBaseUrl/emergencies/sos'),
      headers: _headers,
      body: jsonEncode({
        'idempotency_key': idempotencyKey,
        'category': category,
        'priority': priority,
        'description': description ?? '$category emergency SOS',
        'location_source': (latitude != null && longitude != null) ? 'gps' : 'manual',
        'latitude': latitude,
        'longitude': longitude,
        'manual_address': manualAddress,
      }),
    );
    if (res.statusCode != 201 && res.statusCode != 200) {
      throw Exception(_extractError(res));
    }
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  Future<List<dynamic>> getActiveEmergencies() async {
    final res = await http.get(
      Uri.parse('$apiBaseUrl/emergencies/active'),
      headers: _headers,
    );
    if (res.statusCode != 200) throw Exception(_extractError(res));
    return jsonDecode(res.body) as List<dynamic>;
  }

  Future<List<dynamic>> getEmergencyHistory() async {
    final res = await http.get(
      Uri.parse('$apiBaseUrl/emergencies/history'),
      headers: _headers,
    );
    if (res.statusCode != 200) throw Exception(_extractError(res));
    return jsonDecode(res.body) as List<dynamic>;
  }

  Future<Map<String, dynamic>> cancelEmergency(String id, String reason) async {
    final res = await http.post(
      Uri.parse('$apiBaseUrl/emergencies/$id/cancel'),
      headers: _headers,
      body: jsonEncode({'reason': reason}),
    );
    if (res.statusCode != 200) throw Exception(_extractError(res));
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> updateEmergencyStatus(String id, String status, {String? note}) async {
    final res = await http.patch(
      Uri.parse('$apiBaseUrl/emergencies/$id/status'),
      headers: _headers,
      body: jsonEncode({'status': status, 'note': note ?? ''}),
    );
    if (res.statusCode != 200) throw Exception(_extractError(res));
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> askFirstAid(String query, {String? category}) async {
    final res = await http.post(
      Uri.parse('$apiBaseUrl/ai/first-aid'),
      headers: _headers,
      body: jsonEncode({'query': query, if (category != null) 'category': category}),
    );
    if (res.statusCode != 200) throw Exception(_extractError(res));
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  Future<List<dynamic>> getFamilyContacts() async {
    final res = await http.get(Uri.parse('$apiBaseUrl/family/contacts'), headers: _headers);
    if (res.statusCode != 200) throw Exception(_extractError(res));
    return jsonDecode(res.body) as List<dynamic>;
  }

  Future<Map<String, dynamic>> addFamilyContact({
    required String name,
    required String relationship,
    required String phone,
  }) async {
    final res = await http.post(
      Uri.parse('$apiBaseUrl/family/contacts'),
      headers: _headers,
      body: jsonEncode({
        'name': name,
        'relationship': relationship,
        'phone': phone,
        'notify_on_sos': true,
      }),
    );
    if (res.statusCode != 201 && res.statusCode != 200) {
      throw Exception(_extractError(res));
    }
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  Future<void> deleteFamilyContact(String id) async {
    final res = await http.delete(Uri.parse('$apiBaseUrl/family/contacts/$id'), headers: _headers);
    if (res.statusCode != 200 && res.statusCode != 204) {
      throw Exception(_extractError(res));
    }
  }

  Future<void> setAvailability(bool isAvailable) async {
    final res = await http.post(
      Uri.parse('$apiBaseUrl/responders/availability'),
      headers: _headers,
      body: jsonEncode({'is_available': isAvailable}),
    );
    if (res.statusCode != 200) throw Exception(_extractError(res));
  }

  Future<List<dynamic>> getNearbyEmergencies() async {
    final res = await http.get(Uri.parse('$apiBaseUrl/responders/requests'), headers: _headers);
    if (res.statusCode != 200) throw Exception(_extractError(res));
    return jsonDecode(res.body) as List<dynamic>;
  }

  Future<Map<String, dynamic>> acceptEmergency(String emergencyId) async {
    final res = await http.post(
      Uri.parse('$apiBaseUrl/responders/accept/$emergencyId'),
      headers: _headers,
    );
    if (res.statusCode != 200 && res.statusCode != 201) {
      throw Exception(_extractError(res));
    }
    return jsonDecode(res.body) as Map<String, dynamic>;
  }

  Future<void> sendResponderLocation({
    required String emergencyId,
    required double latitude,
    required double longitude,
  }) async {
    final res = await http.post(
      Uri.parse('$apiBaseUrl/responders/location'),
      headers: _headers,
      body: jsonEncode({
        'emergency_id': emergencyId,
        'latitude': latitude,
        'longitude': longitude,
      }),
    );
    if (res.statusCode != 200 && res.statusCode != 201) {
      throw Exception(_extractError(res));
    }
  }

  String _extractError(http.Response res) {
    try {
      final decoded = jsonDecode(res.body);
      if (decoded is Map && decoded['detail'] != null) {
        return decoded['detail'].toString();
      }
    } catch (_) {}
    return 'Request failed (${res.statusCode})';
  }
}
