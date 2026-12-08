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
    apiKey: 'REMPLACE_PAR_CLE_WEB',
    appId: 'REMPLACE_PAR_APP_ID_WEB',
    messagingSenderId: 'REMPLACE',
    projectId: 'REMPLACE',
    authDomain: 'REMPLACE.firebaseapp.com',
    storageBucket: 'REMPLACE.firebasestorage.app',
    measurementId: 'REMPLACE',
  );

  static const FirebaseOptions ios = FirebaseOptions(
    apiKey: 'REMPLACE_PAR_CLE_IOS',
    appId: 'REMPLACE_PAR_APP_ID_IOS',
    messagingSenderId: 'REMPLACE',
    projectId: 'REMPLACE',
    storageBucket: 'REMPLACE.firebasestorage.app',
    iosBundleId: 'com.example.flutterproject',
  );

  static const FirebaseOptions android = FirebaseOptions(
    apiKey: 'REMPLACE_PAR_CLE_ANDROID',
    appId: 'REMPLACE_PAR_APP_ID_ANDROID',
    messagingSenderId: 'REMPLACE',
    projectId: 'REMPLACE',
    storageBucket: 'REMPLACE.firebasestorage.app',
  );
}
