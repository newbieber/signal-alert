import 'package:flutter/material.dart';
import 'package:signal_app/auth_screen.dart';

void main() {
  runApp(const SignalApp());
}

class SignalApp extends StatelessWidget {
  const SignalApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'signal',
      theme: ThemeData(
        scaffoldBackgroundColor: const Color(0xFFF4F1EA),
        colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF1C1915)),
      ),
      home: const AuthScreen(),
    );
  }
}
