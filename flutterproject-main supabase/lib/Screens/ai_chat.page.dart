import 'dart:convert';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;

class AIChatPage extends StatefulWidget {
  const AIChatPage({super.key});

  @override
  State<AIChatPage> createState() => _AIChatPageState();
}

class _AIChatPageState extends State<AIChatPage> {
  static String get serverUrl {
    if (kIsWeb || defaultTargetPlatform != TargetPlatform.android) {
      return 'http://127.0.0.1:8000';
    }
    return 'http://192.168.21.3:8000';
  }

  static const String _freeModeLabel =
      'Mode libre : réponses générales, sans document';

  final TextEditingController _questionController = TextEditingController();
  String _answer = '';
  String _brochureLabel = _freeModeLabel;
  List _sources = [];
  bool _hasDocument = false;
  bool _isLoading = false;
  bool _isUploading = false;

  @override
  void initState() {
    super.initState();
    _refreshBrochure();
  }

  void _applyBrochureStatus(Map<String, dynamic> data) {
    _hasDocument = data['ready'] == true;
    if (!_hasDocument) {
      _brochureLabel = _freeModeLabel;
      return;
    }
    final pending = data['images_pending'] ?? 0;
    _brochureLabel = pending == 0
        ? 'Mode document : ${data['name']} — ${data['passages']} extraits'
        : 'Mode document : ${data['name']} — ${data['passages']} extraits, '
              '$pending images en cours d\'analyse';
  }

  Future<void> _refreshBrochure() async {
    try {
      final response = await http.get(Uri.parse('$serverUrl/brochure'));
      final data = jsonDecode(response.body) as Map<String, dynamic>;
      if (!mounted) {
        return;
      }
      setState(() {
        _applyBrochureStatus(data);
      });
    } catch (_) {}
  }

  Future<void> removeBrochure() async {
    try {
      final response = await http.delete(Uri.parse('$serverUrl/brochure'));
      final data = jsonDecode(response.body) as Map<String, dynamic>;
      setState(() {
        _applyBrochureStatus(data);
        _answer = 'Document retiré. Le chatbot répond à toutes les questions.';
        _sources = [];
      });
    } catch (error) {
      setState(() {
        _answer = 'Impossible de retirer le document. $error';
      });
    }
  }

  Future<void> uploadBrochure() async {
    final picked = await FilePicker.platform.pickFiles(
      type: FileType.custom,
      allowedExtensions: const ['pdf'],
      withData: true,
    );
    final file = picked?.files.single;
    final bytes = file?.bytes;
    if (file == null || bytes == null) {
      return;
    }

    setState(() {
      _isUploading = true;
      _answer = '';
      _sources = [];
    });

    try {
      final request = http.MultipartRequest(
        'POST',
        Uri.parse('$serverUrl/brochure'),
      );
      request.files.add(
        http.MultipartFile.fromBytes('file', bytes, filename: file.name),
      );
      final streamed = await request.send();
      final body = await streamed.stream.bytesToString();
      final data = jsonDecode(body) as Map<String, dynamic>;
      if (streamed.statusCode != 200) {
        setState(() {
          _answer = (data['detail'] ?? 'Envoi impossible').toString();
        });
        return;
      }
      setState(() {
        _applyBrochureStatus(data);
        _answer = 'Document chargé. Les réponses viendront de ce PDF.';
      });
    } catch (error) {
      setState(() {
        _answer = 'Impossible d\'envoyer la brochure. $error';
      });
    } finally {
      if (mounted) {
        setState(() {
          _isUploading = false;
        });
      }
    }
  }

  Future<void> askQuestion() async {
    final question = _questionController.text.trim();
    if (question.isEmpty) {
      return;
    }

    setState(() {
      _isLoading = true;
    });

    try {
      final response = await http.post(
        Uri.parse('$serverUrl/chat'),
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode({'question': question}),
      );
      final data = jsonDecode(response.body) as Map<String, dynamic>;
      if (response.statusCode != 200) {
        setState(() {
          _answer = (data['detail'] ?? 'Erreur du serveur').toString();
          _sources = [];
        });
        return;
      }
      setState(() {
        _answer = (data['answer'] ?? '').toString();
        _sources = data['sources'] is List ? data['sources'] as List : [];
      });
      if (_hasDocument) {
        _refreshBrochure();
      }
    } catch (error) {
      setState(() {
        _answer = 'Impossible de joindre FastAPI. $error';
        _sources = [];
      });
    } finally {
      if (mounted) {
        setState(() {
          _isLoading = false;
        });
      }
    }
  }

  @override
  void dispose() {
    _questionController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        backgroundColor: const Color(0xFF14247F),
        centerTitle: true,
        title: const Text(
          'AI Chat',
          style: TextStyle(
            color: Colors.white,
            fontWeight: FontWeight.bold,
            fontSize: 30,
          ),
        ),
      ),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          children: [
            Align(
              alignment: Alignment.centerLeft,
              child: Text(
                _brochureLabel,
                style: const TextStyle(fontSize: 15),
              ),
            ),
            const SizedBox(height: 8),
            Row(
              children: [
                Expanded(
                  child: OutlinedButton(
                    onPressed: _isUploading ? null : uploadBrochure,
                    child: _isUploading
                        ? const SizedBox(
                            height: 22,
                            width: 22,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          )
                        : const Text('Charger la brochure EMSI'),
                  ),
                ),
                if (_hasDocument) ...[
                  const SizedBox(width: 8),
                  OutlinedButton(
                    onPressed: _isUploading ? null : removeBrochure,
                    child: const Text('Retirer le PDF'),
                  ),
                ],
              ],
            ),
            const SizedBox(height: 16),
            TextField(
              controller: _questionController,
              decoration: const InputDecoration(
                labelText: 'Question',
                border: OutlineInputBorder(),
              ),
            ),
            const SizedBox(height: 12),
            SizedBox(
              width: double.infinity,
              child: ElevatedButton(
                onPressed: _isLoading ? null : askQuestion,
                style: ElevatedButton.styleFrom(
                  backgroundColor: const Color(0xFF14247F),
                  padding: const EdgeInsets.symmetric(vertical: 16),
                ),
                child: _isLoading
                    ? const SizedBox(
                        height: 22,
                        width: 22,
                        child: CircularProgressIndicator(
                          strokeWidth: 2,
                          color: Colors.white,
                        ),
                      )
                    : const Text(
                        'Ask',
                        style: TextStyle(color: Colors.white, fontSize: 18),
                      ),
              ),
            ),
            const SizedBox(height: 12),
            Expanded(
              child: SingleChildScrollView(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      _answer,
                      style: const TextStyle(fontSize: 17),
                    ),
                    const SizedBox(height: 20),
                    if (_sources.isNotEmpty) ...[
                      const Divider(),
                      const Text(
                        'Sources consultées :',
                        style: TextStyle(
                          fontSize: 18,
                          fontWeight: FontWeight.bold,
                          color: Colors.indigo,
                        ),
                      ),
                      const SizedBox(height: 10),
                      for (final source in _sources)
                        Padding(
                          padding: const EdgeInsets.only(bottom: 8),
                          child: Row(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              const Icon(
                                Icons.description,
                                size: 20,
                                color: Colors.indigo,
                              ),
                              const SizedBox(width: 8),
                              Expanded(
                                child: Text(
                                  source.toString(),
                                  style: const TextStyle(fontSize: 15),
                                ),
                              ),
                            ],
                          ),
                        ),
                    ],
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
