import 'package:firebase_auth/firebase_auth.dart';
import 'package:firebase_core/firebase_core.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';

import 'Screens/home.page.dart';
import 'Screens/login.page.dart';
import 'Screens/register.page.dart';
import 'firebase_options.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  if (kIsWeb && !DefaultFirebaseOptions.isWebConfigured) {
    runApp(const MissingFirebaseWebApp());
    return;
  }
  await Firebase.initializeApp(
    options: DefaultFirebaseOptions.currentPlatform,
  );
  runApp(const MyApp());
}

class MyApp extends StatelessWidget {
  const MyApp({super.key});

  @override
  Widget build(BuildContext context) {
    final isSignedIn = FirebaseAuth.instance.currentUser != null;

    return MaterialApp(
      initialRoute: isSignedIn ? '/home' : '/login',
      routes: {
        '/login': (context) => LoginPage(),
        '/register': (context) => RegisterPage(),
        '/home': (context) => HomePage(),
      },
    );
  }
}

class MissingFirebaseWebApp extends StatelessWidget {
  const MissingFirebaseWebApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      home: Scaffold(
        appBar: AppBar(
          backgroundColor: const Color(0xFF14247F),
          title: const Text(
            'Firebase Web',
            style: TextStyle(color: Colors.white),
          ),
        ),
        body: const Padding(
          padding: EdgeInsets.all(24),
          child: Text(
            'Ajoute une application Web dans la console Firebase, puis remplace appId dans lib/firebase_options.dart.',
            style: TextStyle(fontSize: 18),
          ),
        ),
      ),
    );
  }
}
