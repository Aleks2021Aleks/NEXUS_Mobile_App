// ignore_for_file: deprecated_member_use
import 'package:flutter/material.dart';
import 'package:flutter_appauth/flutter_appauth.dart';

import 'services/nexus_api.dart';

void main() => runApp(const NexusApp());

class NexusApp extends StatelessWidget {
  const NexusApp({super.key});

  @override
  Widget build(BuildContext context) {
    const background = Color(0xFF080B14);
    const panel = Color(0xFF141B2B);
    const accent = Color(0xFFFFC247);
    return MaterialApp(
      debugShowCheckedModeBanner: false,
      title: 'NEXUS',
      theme: ThemeData(
        brightness: Brightness.dark,
        scaffoldBackgroundColor: background,
        colorScheme: const ColorScheme.dark(primary: accent, surface: panel),
        useMaterial3: true,
        fontFamily: 'Roboto',
      ),
      home: const HomeScreen(),
    );
  }
}

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});
  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  int selected = 0;
  static const gold = Color(0xFFFFC247);
  final NexusApi _api = NexusApi();
  final FlutterAppAuth _appAuth = const FlutterAppAuth();
  bool _checking = true;
  bool _signingIn = false;
  bool _serverOnline = false;
  Map<String, dynamic>? _profile;
  String _connectionMessage = 'Перевіряємо сервер NEXUS…';

  @override
  void initState() {
    super.initState();
    _refreshConnection();
  }

  @override
  void dispose() {
    _api.dispose();
    super.dispose();
  }

  Future<void> _refreshConnection() async {
    setState(() {
      _checking = true;
      _connectionMessage = 'Перевіряємо сервер NEXUS…';
    });
    try {
      final online = await _api.health();
      Map<String, dynamic>? profile;
      if (online) {
        profile = await _api.loadProfile();
      }
      if (!mounted) return;
      setState(() {
        _serverOnline = online;
        _profile = profile;
        _checking = false;
        _connectionMessage = !online
            ? 'Сервер поки недоступний'
            : profile == null
                ? 'Сервер онлайн · Telegram-акаунт ще не підключено'
                : 'Сервер онлайн · профіль синхронізовано';
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _serverOnline = false;
        _profile = null;
        _checking = false;
        _connectionMessage = 'Не вдалося перевірити підключення';
      });
    }
  }


  Future<void> _signInWithTelegram() async {
    setState(() => _signingIn = true);
    try {
      final config = await _api.telegramLoginConfig();
      final response = await _appAuth.authorize(
        AuthorizationRequest(
          config['client_id'] as String,
          config['redirect_uri'] as String,
          discoveryUrl: config['discovery_url'] as String,
          scopes: (config['scopes'] as List).cast<String>(),
        ),
      );

      if (response.authorizationCode == null ||
          response.codeVerifier == null ||
          response.nonce == null) {
        throw StateError('Telegram did not complete authorization');
      }

      await _api.exchangeTelegramCode(
        code: response.authorizationCode!,
        codeVerifier: response.codeVerifier!,
        nonce: response.nonce!,
        redirectUri: config['redirect_uri'] as String,
      );
      await _refreshConnection();
    } on FlutterAppAuthUserCancelledException {
      if (mounted) {
        setState(() => _connectionMessage = 'Вхід через Telegram скасовано');
      }
    } catch (_) {
      if (mounted) {
        setState(() => _connectionMessage =
            'Telegram Login ще не налаштований або вхід не завершився');
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Не вдалося увійти через Telegram')),
        );
      }
    } finally {
      if (mounted) setState(() => _signingIn = false);
    }
  }

  String _value(Object? value) {
    if (value == null) return '—';
    if (value is num) return value.toString();
    return value.toString();
  }

  String _levelValue() {
    final level = _profile?['level'];
    if (level is Map) return _value(level['level']);
    return '—';
  }

  @override
  Widget build(BuildContext context) {
    final pages = [
      _overview(),
      const _ComingSoon(title: 'Завдання', subtitle: 'Завдання та нагороди синхронізуються з вашим NEXUS-профілем.'),
      const _ComingSoon(title: 'Реактор', subtitle: 'Gold Reactor буде підключено до чинного ігрового API.'),
      const _ComingSoon(title: 'Профіль', subtitle: 'Безпечний вхід через Telegram та синхронізація акаунта готуються.'),
    ];
    return Scaffold(
      appBar: AppBar(
        backgroundColor: const Color(0xFF080B14),
        title: const Row(children: [Icon(Icons.hexagon, color: gold), SizedBox(width: 10), Text('NEXUS', style: TextStyle(fontWeight: FontWeight.w900, letterSpacing: 2))]),
        actions: [
          IconButton(
            tooltip: 'Оновити підключення',
            onPressed: _checking ? null : _refreshConnection,
            icon: const Icon(Icons.refresh),
          ),
        ],
      ),
      body: SafeArea(child: pages[selected]),
      bottomNavigationBar: NavigationBar(
        backgroundColor: const Color(0xFF111827),
        indicatorColor: gold.withValues(alpha: .18),
        selectedIndex: selected,
        onDestinationSelected: (value) => setState(() => selected = value),
        destinations: const [
          NavigationDestination(icon: Icon(Icons.dashboard_outlined), selectedIcon: Icon(Icons.dashboard), label: 'Головна'),
          NavigationDestination(icon: Icon(Icons.task_alt), label: 'Завдання'),
          NavigationDestination(icon: Icon(Icons.bolt), label: 'Реактор'),
          NavigationDestination(icon: Icon(Icons.person_outline), label: 'Профіль'),
        ],
      ),
    );
  }

  Widget _overview() => ListView(
    padding: const EdgeInsets.all(20),
    children: [
      Container(
        padding: const EdgeInsets.all(22),
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(24),
          gradient: const LinearGradient(colors: [Color(0xFF202D49), Color(0xFF111827)], begin: Alignment.topLeft, end: Alignment.bottomRight),
          border: Border.all(color: gold.withValues(alpha: .35)),
        ),
        child: const Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text('NEXUS ECOSYSTEM', style: TextStyle(color: gold, letterSpacing: 2, fontSize: 11, fontWeight: FontWeight.bold)),
          SizedBox(height: 12), Text('Грай. Виконуй. Перемагай.', style: TextStyle(fontSize: 25, fontWeight: FontWeight.w800)),
          SizedBox(height: 8), Text('Твій ігровий простір NEXUS на iOS та Android.', style: TextStyle(color: Colors.white70)),
        ]),
      ),
      const SizedBox(height: 20),
      const Text('МІЙ ПРОГРЕС', style: TextStyle(color: Colors.white60, fontSize: 12, letterSpacing: 1.5, fontWeight: FontWeight.bold)),
      const SizedBox(height: 12),
      Row(children: [
        Expanded(child: _StatCard(icon: Icons.stars, title: 'Points', value: _value(_profile?['points']))),
        const SizedBox(width: 12),
        Expanded(child: _StatCard(icon: Icons.currency_bitcoin, title: 'NEXUS', value: _value(_profile?['nexus_balance'] ?? _profile?['nxs']))),
      ]),
      const SizedBox(height: 12),
      Row(children: [
        Expanded(child: _StatCard(icon: Icons.military_tech, title: 'Рівень', value: _levelValue())),
        const SizedBox(width: 12),
        Expanded(child: _StatCard(icon: Icons.people_alt_outlined, title: 'Реферали', value: _value(_profile?['referral_count']))),
      ]),
      const SizedBox(height: 18),
      Container(
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(color: const Color(0xFF141B2B), borderRadius: BorderRadius.circular(16)),
        child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Icon(
            _checking ? Icons.sync : _serverOnline ? Icons.cloud_done : Icons.cloud_off,
            color: _serverOnline ? Colors.greenAccent : gold,
          ),
          const SizedBox(width: 12),
          Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            const Text('Підключення NEXUS', style: TextStyle(fontWeight: FontWeight.bold)),
            const SizedBox(height: 5),
            Text(_connectionMessage, style: const TextStyle(color: Colors.white60, height: 1.4)),
            const SizedBox(height: 10),
            if (_serverOnline && _profile == null) ...[
              const SizedBox(height: 8),
              SizedBox(
                width: double.infinity,
                child: FilledButton.icon(
                  onPressed: _signingIn ? null : _signInWithTelegram,
                  icon: _signingIn
                      ? const SizedBox(
                          width: 16,
                          height: 16,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : const Icon(Icons.telegram),
                  label: Text(_signingIn ? 'Підключення…' : 'Увійти через Telegram'),
                ),
              ),
            ],
            Align(
              alignment: Alignment.centerLeft,
              child: TextButton.icon(
                onPressed: _checking ? null : _refreshConnection,
                icon: const Icon(Icons.refresh, size: 16),
                label: const Text('Перевірити знову'),
              ),
            ),
          ])),
        ]),
      ),
      const SizedBox(height: 14),
      const Text(
        'Баланс та прогрес не підміняються тестовими значеннями. Вони з’являться після безпечного входу через Telegram.',
        style: TextStyle(color: Colors.white38, height: 1.4, fontSize: 12),
      ),
    ],
  );
}

class _StatCard extends StatelessWidget {
  const _StatCard({required this.icon, required this.title, required this.value});
  final IconData icon;
  final String title;
  final String value;
  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.all(16),
    decoration: BoxDecoration(color: const Color(0xFF141B2B), borderRadius: BorderRadius.circular(16)),
    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Icon(icon, color: const Color(0xFFFFC247)), const SizedBox(height: 12),
      Text(value, style: const TextStyle(fontSize: 25, fontWeight: FontWeight.w800)),
      Text(title, style: const TextStyle(color: Colors.white60)),
    ]),
  );
}

class _ComingSoon extends StatelessWidget {
  const _ComingSoon({required this.title, required this.subtitle});
  final String title;
  final String subtitle;
  @override
  Widget build(BuildContext context) => Center(child: Padding(
    padding: const EdgeInsets.all(28),
    child: Column(mainAxisSize: MainAxisSize.min, children: [
      const Icon(Icons.construction, size: 48, color: Color(0xFFFFC247)),
      const SizedBox(height: 16), Text(title, style: const TextStyle(fontSize: 24, fontWeight: FontWeight.bold)),
      const SizedBox(height: 8), Text(subtitle, textAlign: TextAlign.center, style: const TextStyle(color: Colors.white60, height: 1.5)),
    ]),
  ));
}
