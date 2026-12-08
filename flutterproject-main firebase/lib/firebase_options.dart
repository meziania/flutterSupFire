import 'package:firebase_core/firebase_core.dart' show FirebaseOptions;
import 'package:flutter/foundation.dart'
    show defaultTargetPlatform, kIsWeb, TargetPlatform;

class DefaultFirebaseOptions {
  static bool get isWebConfigured =>
      web.appId.contains(':web:') && !web.appId.contains('REMPLACE');

  static FirebaseOptions get currentPlatform {
    if (kIsWeb) {
      return web;
    }
    switch (defaultTargetPlatform) {
      case TargetPlatform.android:
        return android;
      case TargetPlatform.iOS:
        return ios;
      default:
        throw UnsupportedError(
          'Cette plateforme n’a pas encore de configuration Firebase.',
        );
    }
  }

  static const FirebaseOptions web = FirebaseOptions(
    apiKey: 'AIzaSyD6A6-qgogZbZDPtWe8DFiW6grNb_1Ffm4',
    appId: '1:172907853249:web:dda92c8c33b528b1d0ab40',
    messagingSenderId: '172907853249',
    projectId: 'flutter-project-51ed8',
    authDomain: 'flutter-project-51ed8.firebaseapp.com',
    storageBucket: 'flutter-project-51ed8.firebasestorage.app',
    measurementId: 'G-YLSX8MDZRF',
  );

  static const FirebaseOptions ios = FirebaseOptions(
    apiKey: 'AIzaSyA47blMET8AaI_QfP1EoEO_PSA4WpEcxmY',
    appId: '1:172907853249:ios:00407fc8a655d569d0ab40',
    messagingSenderId: '172907853249',
    projectId: 'flutter-project-51ed8',
    storageBucket: 'flutter-project-51ed8.firebasestorage.app',
    iosBundleId: 'com.example.flutterproject',
  );

  static const FirebaseOptions android = FirebaseOptions(
    apiKey: 'AIzaSyDRgAekLq1hnyd-IcF9LeQiHmMbsPz9oUk',
    appId: '1:172907853249:android:e19091b998c08ce8d0ab40',
    messagingSenderId: '172907853249',
    projectId: 'flutter-project-51ed8',
    storageBucket: 'flutter-project-51ed8.firebasestorage.app',
  );
}
