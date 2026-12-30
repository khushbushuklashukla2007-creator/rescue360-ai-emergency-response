# RESCUE360 Mobile App (Flutter Android)

Victim & Responder mobile application styled with **The Beacon** Material 3 design system.

## Setup & Run on Android

```bash
cd mobile
flutter create --platforms=android .   # Generates Android Gradle wrapper
flutter pub get
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
```

> **Safety Note:** The **CALL 112** button uses `url_launcher` (`tel:112`) to open the Android dialer only — it never claims a call connected. Always test with a dummy number, never place real emergency calls.
