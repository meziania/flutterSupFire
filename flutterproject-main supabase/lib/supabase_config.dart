class SupabaseConfig {
  static const String url = 'https://grwwidixczcifedcqmvi.supabase.co';
  static const String publishableKey =
      'sb_publishable_qeyfYtfFF1LXhG9sV7fJdA_nq36LONw';

  static bool get isConfigured =>
      url.startsWith('https://') &&
      url.contains('.supabase.co') &&
      !url.contains('YOUR_PROJECT') &&
      publishableKey.isNotEmpty &&
      !publishableKey.startsWith('YOUR_');
}
