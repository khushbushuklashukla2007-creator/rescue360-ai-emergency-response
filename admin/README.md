# RESCUE360 Admin Dashboard (Flutter Web)

Material 3 Flutter Web dashboard styled with **The Beacon** design system, connecting to the FastAPI backend.

## Setup & Run

```bash
cd admin
flutter create --platforms=web .   # Generates platform runner files if not present
flutter pub get
flutter run -d chrome --dart-define=API_BASE_URL=http://127.0.0.1:8000
```
