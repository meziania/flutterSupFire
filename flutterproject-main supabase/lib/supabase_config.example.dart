class SupabaseConfig {
  static const String url = 'https://YOUR_PROJECT.supabase.co';
  static const String publishableKey = 'YOUR_PUBLISHABLE_KEY';

  static bool get isConfigured =>
      url.startsWith('https://') &&
      url.contains('.supabase.co') &&
      !url.contains('YOUR_PROJECT') &&
      publishableKey.isNotEmpty &&
      !publishableKey.startsWith('YOUR_');
}
