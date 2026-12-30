import 'dart:async';
import 'package:flutter/material.dart';
import '../theme.dart';

/// Simulated live tracking map (no Google Maps API key required).
/// Displays a calm Beacon-styled grid with a pulsing Victim pin and moving Responder pin.
class SimulatedMapWidget extends StatefulWidget {
  const SimulatedMapWidget({
    super.key,
    required this.victimLabel,
    this.responderLabel = 'Responder En Route',
    this.active = true,
  });

  final String victimLabel;
  final String responderLabel;
  final bool active;

  @override
  State<SimulatedMapWidget> createState() => _SimulatedMapWidgetState();
}

class _SimulatedMapWidgetState extends State<SimulatedMapWidget> {
  double _progress = 0.08;
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    if (widget.active) {
      _timer = Timer.periodic(const Duration(milliseconds: 600), (_) {
        if (!mounted) return;
        setState(() {
          _progress = _progress >= 0.92 ? 0.08 : _progress + 0.04;
        });
      });
    }
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final distanceKm = (3.2 * (1 - _progress)).clamp(0.1, 3.2).toStringAsFixed(1);
    final etaMin = ((3.2 * (1 - _progress)) * 2.5).ceil().clamp(1, 12);

    return Card(
      clipBehavior: Clip.antiAlias,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Container(
            height: 190,
            color: const Color(0xFF0A1B36),
            child: Stack(
              children: [
                CustomPaint(
                  size: Size.infinite,
                  painter: _MapGridPainter(progress: _progress),
                ),
                Positioned(
                  left: 12,
                  top: 10,
                  child: Container(
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                    decoration: BoxDecoration(
                      color: BeaconTheme.nightNavy.withValues(alpha: 0.85),
                      borderRadius: BorderRadius.circular(20),
                      border: Border.all(color: BeaconTheme.outline),
                    ),
                    child: const Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Icon(Icons.map_outlined, size: 14, color: BeaconTheme.safeTeal),
                        SizedBox(width: 6),
                        Text(
                          'SIMULATED LIVE MAP',
                          style: TextStyle(fontSize: 10, fontWeight: FontWeight.w700, color: BeaconTheme.mist),
                        ),
                      ],
                    ),
                  ),
                ),
                Positioned(
                  right: 12,
                  bottom: 10,
                  child: Container(
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                    decoration: BoxDecoration(
                      color: BeaconTheme.nightNavy.withValues(alpha: 0.88),
                      borderRadius: BorderRadius.circular(10),
                      border: Border.all(color: BeaconTheme.safeTeal.withValues(alpha: 0.5)),
                    ),
                    child: Text(
                      '$distanceKm km · ETA ~$etaMin min',
                      style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700, color: BeaconTheme.safeTeal),
                    ),
                  ),
                ),
              ],
            ),
          ),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
            child: Row(
              children: [
                const Icon(Icons.location_on, size: 16, color: BeaconTheme.rescueRed),
                const SizedBox(width: 6),
                Expanded(
                  child: Text(
                    widget.victimLabel,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(fontSize: 12, color: BeaconTheme.mist),
                  ),
                ),
                const SizedBox(width: 10),
                const Icon(Icons.local_hospital, size: 16, color: BeaconTheme.safeTeal),
                const SizedBox(width: 4),
                Text(
                  widget.responderLabel,
                  style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: BeaconTheme.safeTeal),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _MapGridPainter extends CustomPainter {
  _MapGridPainter({required this.progress});
  final double progress;

  @override
  void paint(Canvas canvas, Size size) {
    final gridPaint = Paint()
      ..color = const Color(0xFF19325A)
      ..strokeWidth = 1;
    final roadPaint = Paint()
      ..color = const Color(0xFF244372)
      ..strokeWidth = 3;

    // Subtle city grid
    for (double x = 0; x < size.width; x += 36) {
      canvas.drawLine(Offset(x, 0), Offset(x, size.height), gridPaint);
    }
    for (double y = 0; y < size.height; y += 32) {
      canvas.drawLine(Offset(0, y), Offset(size.width, y), gridPaint);
    }
    // Main avenues
    canvas.drawLine(Offset(0, size.height * 0.52), Offset(size.width, size.height * 0.52), roadPaint);
    canvas.drawLine(Offset(size.width * 0.34, 0), Offset(size.width * 0.34, size.height), roadPaint);
    canvas.drawLine(Offset(size.width * 0.72, 0), Offset(size.width * 0.72, size.height), roadPaint);

    // Start (responder) & end (victim) points
    final start = Offset(size.width * 0.14, size.height * 0.78);
    final end = Offset(size.width * 0.78, size.height * 0.30);
    final current = Offset.lerp(start, end, progress)!;

    // Route line
    final routePaint = Paint()
      ..color = BeaconTheme.safeTeal.withValues(alpha: 0.7)
      ..strokeWidth = 3
      ..strokeCap = StrokeCap.round;
    canvas.drawLine(start, end, routePaint);

    // Victim pulsing halo + pin
    canvas.drawCircle(
      end,
      20,
      Paint()..color = BeaconTheme.rescueRed.withValues(alpha: 0.22),
    );
    canvas.drawCircle(end, 8, Paint()..color = BeaconTheme.rescueRed);
    canvas.drawCircle(end, 3, Paint()..color = Colors.white);

    // Responder moving pin
    canvas.drawCircle(
      current,
      14,
      Paint()..color = BeaconTheme.safeTeal.withValues(alpha: 0.28),
    );
    canvas.drawCircle(current, 7, Paint()..color = BeaconTheme.safeTeal);
    canvas.drawCircle(current, 2.5, Paint()..color = BeaconTheme.nightNavy);
  }

  @override
  bool shouldRepaint(covariant _MapGridPainter oldDelegate) => oldDelegate.progress != progress;
}
