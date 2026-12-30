import 'package:flutter/material.dart';

/// The Beacon Design System tokens (high-contrast calm emergency UI).
class BeaconTheme {
  static const nightNavy = Color(0xFF07142B);
  static const raisedSurface = Color(0xFF10233F);
  static const elevatedSheet = Color(0xFF19325A);
  static const beaconWhite = Color(0xFFF7F9FC);
  static const mist = Color(0xFFAFC0D9);
  static const rescueRed = Color(0xFFFF3B47);
  static const safeTeal = Color(0xFF27D3B5);
  static const warningAmber = Color(0xFFFFB547);
  static const outline = Color(0xFF2B4670);

  static ThemeData darkTheme() {
    return ThemeData(
      brightness: Brightness.dark,
      useMaterial3: true,
      scaffoldBackgroundColor: nightNavy,
      colorScheme: const ColorScheme.dark(
        surface: raisedSurface,
        primary: safeTeal,
        secondary: elevatedSheet,
        error: rescueRed,
        onPrimary: nightNavy,
        onSurface: beaconWhite,
      ),
      cardTheme: CardThemeData(
        color: raisedSurface,
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(18),
          side: const BorderSide(color: outline, width: 1),
        ),
      ),
      appBarTheme: const AppBarTheme(
        backgroundColor: nightNavy,
        foregroundColor: beaconWhite,
        elevation: 0,
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: elevatedSheet,
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: const BorderSide(color: outline),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: const BorderSide(color: outline),
        ),
      ),
    );
  }
}
