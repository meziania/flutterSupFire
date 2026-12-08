import 'package:supabase_flutter/supabase_flutter.dart';

String supabaseAuthMessage(AuthException error) {
  final message = error.message.toLowerCase();
  if (message.contains('invalid login credentials')) {
    return 'Email or password is incorrect.';
  }
  if (message.contains('already registered')) {
    return 'This email is already registered.';
  }
  if (message.contains('email not confirmed')) {
    return 'Confirm your email before logging in.';
  }
  return error.message;
}
