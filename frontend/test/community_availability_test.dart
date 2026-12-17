import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/models/run_manifest_models.dart';
import 'package:frontend/providers/app_providers.dart';
import 'package:frontend/repositories/reddit_repository.dart';
import 'package:frontend/repositories/run_manifest_repository.dart';
import 'package:frontend/router/app_router.dart';
import 'package:frontend/screens/home_screen.dart';
import 'package:frontend/screens/reddit_dashboard.dart';
import 'package:frontend/screens/github_dashboard.dart';
import 'package:frontend/screens/stackoverflow_dashboard.dart';
import 'package:frontend/screens/trends_tech_screen.dart' as trends;
import 'package:frontend/models/community_availability.dart';
import 'package:frontend/models/data_load_state.dart';
import 'package:frontend/services/data_service.dart';
import 'package:frontend/widgets/community_availability_notice.dart';
import 'support/community_fixture.dart';
import 'support/fake_data_service.dart';

class _WireManifestService extends DataService {
  final Map<String, dynamic> payload;
  const _WireManifestService(this.payload);
  @override
  Future<Map<String, dynamic>> loadJsonMap(String path) async => payload;
}

class _PendingCoreService extends CommunityFixtureService {
  final ready = Completer<void>();
  _PendingCoreService() : super('current');
  @override
  Future<List<Map<String, dynamic>>> loadCsvRows(String path) async {
    await ready.future;
    return super.loadCsvRows(path);
  }
}

class _DelayedSnapshotService extends CommunityFixtureService {
  final firstRead = Completer<void>();
  final release = Completer<void>();
  bool delay = true;
  _DelayedSnapshotService() : super('unavailable');

  @override
  Future<List<Map<String, dynamic>>> loadCsvRows(String path) async {
    final result = await super.loadCsvRows(path);
    if (delay) {
      if (!firstRead.isCompleted) firstRead.complete();
      await release.future;
    }
    return result;
  }
}

void main() {
  test(
    'late old core response cannot replace the newer manifest snapshot',
    () async {
      final service = _DelayedSnapshotService();
      service.repositoryCount = 42;
      service.questionCount = 12;
      service.delay = false;
      final container = ProviderContainer(
        overrides: [dataServiceProvider.overrideWithValue(service)],
      );
      addTearDown(container.dispose);
      await container.read(runManifestProvider.future);
      expect(
        (await container.read(
          githubDashboardProvider.future,
        )).data!.lenguajes.first.reposCount,
        42,
      );
      expect(
        (await container.read(
          stackoverflowDashboardProvider.future,
        )).data!.volumen.first.preguntas,
        12,
      );
      service.delay = true;
      container.invalidate(githubDashboardProvider);
      final oldGithub = container.read(githubDashboardProvider.future);
      await service.firstRead.future.timeout(const Duration(seconds: 5));
      service.delay = false;
      service.repositoryCount = 84;
      service.questionCount = 24;
      service.manifestPayload = recoveryFixture('unavailable');
      service.manifestPayload['generated_at_utc'] = '2026-12-15T10:00:00Z';
      container.invalidate(runManifestProvider);
      await container.read(runManifestProvider.future);
      expect(
        (await container.read(
          githubDashboardProvider.future,
        )).data!.lenguajes.first.reposCount,
        84,
      );
      expect(
        (await container.read(
          stackoverflowDashboardProvider.future,
        )).data!.volumen.first.preguntas,
        24,
      );
      service.release.complete();
      await oldGithub;
      expect(
        (await container.read(
          githubDashboardProvider.future,
        )).data!.lenguajes.first.reposCount,
        84,
      );
      expect(
        service.calls.where((x) => x.contains('reddit') || x.contains('score')),
        isEmpty,
      );
    },
  );
  test(
    'initial metadata completion preserves outstanding core futures',
    () async {
      final service = _PendingCoreService();
      final container = ProviderContainer(
        overrides: [dataServiceProvider.overrideWithValue(service)],
      );
      addTearDown(container.dispose);
      final github = container.read(githubDashboardProvider.future);
      final stack = container.read(stackoverflowDashboardProvider.future);
      await container.read(runManifestProvider.future);
      service.ready.complete();
      expect(
        (await github.timeout(const Duration(seconds: 5))).data,
        isNotNull,
      );
      expect((await stack.timeout(const Duration(seconds: 5))).data, isNotNull);
    },
  );
  for (final state in ['current', 'historical', 'unavailable']) {
    test('parses recovery $state without inventing freshness', () {
      final manifest = RunManifestPublic.fromMap(recoveryFixture(state));
      expect(manifest.communityStatus, state);
      expect(manifest.trendScoreStatus, 'blocked_recovery');
      expect(manifest.availableSources.contains('reddit'), state == 'current');
      expect(manifest.historicalDatasets.isNotEmpty, state == 'historical');
      if (state == 'historical') {
        expect(
          buildSourceFreshnessLabel(manifest, 'reddit'),
          'Reddit (histórico): 26/10/2026 UTC',
        );
      }
    });
    test('gates data and every score fallback for $state', () async {
      final service = CommunityFixtureService(state);
      final container = ProviderContainer(
        overrides: [dataServiceProvider.overrideWithValue(service)],
      );
      addTearDown(container.dispose);
      final reddit = await container.read(redditDashboardProvider.future);
      expect(reddit.data != null, state != 'unavailable');
      expect((await container.read(trendTemporalProvider.future)).data, isNull);
      expect(
        (await container.read(technologyProfilesProvider.future)).data,
        isNull,
      );
      expect(
        (await container.read(homeHighlightsProvider.future)).data,
        isNull,
      );
      expect(service.calls, isNot(contains('score')));
      expect(service.calls, isNot(contains('profiles')));
      expect(service.calls, isNot(contains('highlights')));
      if (state == 'unavailable') expect(service.calls, isEmpty);
    });
  }
  final mutations = <String, void Function(Map<String, dynamic>)>{
    'missing recovery fields': (m) => m.remove('community_status'),
    'wrong version': (m) => m['manifest_version'] = '1.0.0',
    'contradictory sources': (m) =>
        m['available_sources'] = ['github', 'reddit'],
    'missing required source': (m) =>
        (m['dataset_summaries'] as List).removeLast(),
    'duplicate dataset': (m) =>
        (m['dataset_summaries'] as List).add(m['dataset_summaries'][0]),
    'history presented as current': (m) =>
        m['historical_datasets'] = [m['dataset_summaries'][0]],
    'unblocked score': (m) => m['trend_score_status'] = 'current',
    'false quality': (m) => m['quality_gate_status'] = 'pass',
    'not degraded': (m) => m['degraded_mode'] = false,
    'invalid UTC': (m) => m['generated_at_utc'] = '2026-12-15Z',
    'impossible UTC': (m) => m['generated_at_utc'] = '2026-02-31T00:00:00Z',
    'future dataset': (m) =>
        m['dataset_summaries'][0]['updated_at_utc'] = '2026-12-16T00:00:00Z',
    'wrong counts': (m) => m['total_repos_extraidos'] = 22,
    'wrong window': (m) =>
        m['source_window_start_utc'] = '2000-01-01T00:00:00Z',
    'score advertised': (m) =>
        (m['dataset_summaries'] as List).add({'dataset': 'trend_score'}),
  };
  for (final seconds in [192 * 3600, 192 * 3600 + 1]) {
    test('recovery core freshness boundary $seconds seconds', () {
      final payload = recoveryFixture('unavailable');
      final at = DateTime.utc(
        2026,
        12,
        15,
      ).subtract(Duration(seconds: seconds)).toIso8601String();
      payload['source_window_start_utc'] = at;
      for (final item in payload['dataset_summaries'] as List) {
        item['updated_at_utc'] = at;
      }
      if (seconds == 192 * 3600) {
        expect(RunManifestPublic.fromMap(payload).isRecovery, true);
      } else {
        expect(() => RunManifestPublic.fromMap(payload), throwsFormatException);
      }
    });
  }
  for (final entry in mutations.entries) {
    test('rejects ${entry.key} without legacy fallback', () async {
      final service = CommunityFixtureService('unavailable');
      entry.value(service.manifestPayload);
      expect(
        () => RunManifestPublic.fromMap(service.manifestPayload),
        throwsFormatException,
      );
      expect(
        (await RunManifestRepository(service).loadRunManifest()).isError,
        true,
      );
    });
  }
  test('current cache is removed after manifest becomes unavailable', () async {
    final service = CommunityFixtureService('current');
    final container = ProviderContainer(
      overrides: [dataServiceProvider.overrideWithValue(service)],
    );
    addTearDown(container.dispose);
    expect(
      (await container.read(redditDashboardProvider.future)).data,
      isNotNull,
    );
    service.calls.clear();
    service.manifestPayload = recoveryFixture('unavailable');
    container.invalidate(runManifestProvider);
    expect((await container.read(redditDashboardProvider.future)).data, isNull);
    expect(service.calls, isEmpty);
  });
  test(
    'current becomes historical without relabelling its original date',
    () async {
      final service = CommunityFixtureService('current');
      final container = ProviderContainer(
        overrides: [dataServiceProvider.overrideWithValue(service)],
      );
      addTearDown(container.dispose);
      await container.read(redditDashboardProvider.future);
      service.manifestPayload = recoveryFixture('historical');
      container.invalidate(runManifestProvider);
      expect(
        (await container.read(redditDashboardProvider.future)).data,
        isNotNull,
      );
      final policy = container.read(communityAvailabilityProvider);
      expect(policy.allowsCurrentCommunity, false);
      expect(policy.originalDateLabel, contains('26/10/2026 UTC'));
      expect(service.calls.where((c) => c.endsWith('.csv')), isEmpty);
    },
  );
  test(
    'cached legacy score and profiles cannot authorize recovery fallbacks',
    () async {
      final service = CommunityFixtureService('current');
      service.manifestPayload = {
        'manifest_version': '1.0.0',
        'available_sources': ['github', 'stackoverflow', 'reddit'],
      };
      final container = ProviderContainer(
        overrides: [dataServiceProvider.overrideWithValue(service)],
      );
      addTearDown(container.dispose);
      expect(
        (await container.read(trendTemporalProvider.future)).data,
        isNotNull,
      );
      await container.read(technologyProfilesProvider.future);
      await container.read(homeHighlightsProvider.future);
      expect(service.calls, containsAll(['score', 'profiles', 'highlights']));
      service.calls.clear();
      service.manifestPayload = recoveryFixture('unavailable');
      container.invalidate(runManifestProvider);
      expect((await container.read(trendTemporalProvider.future)).data, isNull);
      expect(
        (await container.read(technologyProfilesProvider.future)).data,
        isNull,
      );
      expect(
        (await container.read(homeHighlightsProvider.future)).data,
        isNull,
      );
      expect(service.calls, isEmpty);
    },
  );
  test('missing manifest does not authorize a legacy cache', () {
    final policy = CommunityAvailability.fromState(
      DataLoadState<RunManifestPublic>.degraded(null),
    );
    expect(policy.invalid, true);
    expect(policy.allowsCommunity, false);
    expect(policy.allowsScore, false);
  });
  test(
    'unrelated legacy versions retain the approved wire contract semantics',
    () async {
      final payload = recoveryFixture('current');
      payload.remove('community_status');
      payload.remove('historical_datasets');
      payload.remove('trend_score_status');
      payload['manifest_version'] = '2.0.0';
      expect(
        (await _WireManifestService(
          payload,
        ).loadPublicRunManifest()).isRecovery,
        false,
      );
    },
  );
  test(
    'core caches expire with manifest changes and remain usable on metadata errors',
    () async {
      final service = CommunityFixtureService('current');
      service.manifestPayload.remove('community_status');
      service.manifestPayload.remove('historical_datasets');
      service.manifestPayload.remove('trend_score_status');
      service.manifestPayload['manifest_version'] = '1.0.0';
      final container = ProviderContainer(
        overrides: [dataServiceProvider.overrideWithValue(service)],
      );
      addTearDown(container.dispose);
      await container.read(runManifestProvider.future);
      expect(
        (await container.read(
          githubDashboardProvider.future,
        )).data!.lenguajes.first.reposCount,
        12,
      );
      expect(
        (await container.read(
          stackoverflowDashboardProvider.future,
        )).data!.volumen.first.preguntas,
        24,
      );
      service.repositoryCount = 999;
      service.questionCount = 777;
      service.manifestPayload = recoveryFixture('unavailable');
      container.invalidate(runManifestProvider);
      await container.read(runManifestProvider.future);
      expect(
        (await container.read(
          githubDashboardProvider.future,
        )).data!.lenguajes.first.reposCount,
        999,
      );
      expect(
        (await container.read(
          stackoverflowDashboardProvider.future,
        )).data!.volumen.first.preguntas,
        777,
      );
      service.manifestPayload = {'manifest_version': '1.1.0'};
      container.invalidate(runManifestProvider);
      expect((await container.read(runManifestProvider.future)).isError, true);
      expect(
        (await container.read(githubDashboardProvider.future)).data,
        isNotNull,
      );
      expect(
        (await container.read(stackoverflowDashboardProvider.future)).data,
        isNotNull,
      );
    },
  );
  for (final source in ['github', 'stackoverflow']) {
    testWidgets(
      '$source dashboard refreshes its local state after manifest replacement',
      (tester) async {
        final service = CommunityFixtureService('current');
        final container = ProviderContainer(
          overrides: [dataServiceProvider.overrideWithValue(service)],
        );
        addTearDown(container.dispose);
        await tester.pumpWidget(
          UncontrolledProviderScope(
            container: container,
            child: MaterialApp(
              home: source == 'github'
                  ? const GithubDashboard()
                  : const StackOverflowDashboard(),
            ),
          ),
        );
        await tester.pumpAndSettle();
        service.repositoryCount = 999;
        service.questionCount = 777;
        service.manifestPayload = recoveryFixture('unavailable');
        container.invalidate(runManifestProvider);
        await tester.pumpAndSettle();
        if (source == 'github') {
          expect(find.byTooltip('Python: 999 repos'), findsOneWidget);
        } else {
          final chart = tester.widget<BarChart>(find.byType(BarChart).first);
          expect(chart.data.barGroups.first.barRods.first.toY, 777);
        }
        expect(tester.takeException(), isNull);
        await tester.pumpWidget(const SizedBox.shrink());
      },
    );
  }
  for (final body in ['{invalid', '[]', '{}']) {
    test('wire manifest rejects incomplete or corrupt JSON $body', () async {
      rootBundle.evict('assets/data/run_manifest.json');
      final messenger =
          TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
      messenger.setMockMessageHandler('flutter/assets', (message) async {
        final path = utf8.decode(
          message!.buffer.asUint8List(
            message.offsetInBytes,
            message.lengthInBytes,
          ),
        );
        if (path.endsWith('run_manifest.json')) {
          return ByteData.sublistView(Uint8List.fromList(utf8.encode(body)));
        }
        return null;
      });
      addTearDown(() {
        messenger.setMockMessageHandler('flutter/assets', null);
        rootBundle.evict('assets/data/run_manifest.json');
      });
      expect(
        (await RunManifestRepository(
          const DataService(),
        ).loadRunManifest()).isError,
        true,
      );
    });
  }
  test('mismatched archive cannot fall back to CSV', () async {
    final service = CommunityFixtureService('historical')..corruptBridge = true;
    final manifest = RunManifestPublic.fromMap(service.manifestPayload);
    expect(
      (await RedditRepository(
        service,
      ).loadDashboardData(manifest: manifest)).isError,
      true,
    );
    expect(service.calls.where((c) => c.endsWith('.csv')), isEmpty);
  });
  test('legacy three-source model and loaders remain supported', () async {
    const service = FakeDataService();
    final container = ProviderContainer(
      overrides: [dataServiceProvider.overrideWithValue(service)],
    );
    addTearDown(container.dispose);
    expect(
      (await container.read(runManifestProvider.future)).data!.isRecovery,
      false,
    );
    expect(
      (await container.read(trendTemporalProvider.future)).data,
      isNotNull,
    );
  });
  testWidgets('direct mobile routes block stale score assets', (tester) async {
    // Deferred loads must share this test's clock, not a disposed test zone.
    for (final route in ['/reddit', '/trends/python']) {
      final service = CommunityFixtureService('unavailable');
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pump();
      tester.view.physicalSize = const Size(390, 844);
      tester.view.devicePixelRatio = 1;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });
      final router = createAppRouter(initialLocation: route);
      await tester.pumpWidget(
        ProviderScope(
          overrides: [dataServiceProvider.overrideWithValue(service)],
          child: MaterialApp.router(routerConfig: router),
        ),
      );
      for (var frame = 0; frame < 30; frame++) {
        await tester.pump(const Duration(milliseconds: 100));
      }
      if (route.contains('trends')) {
        expect(
          find.byType(trends.TrendsTechScreen),
          findsOneWidget,
          reason:
              'route=${router.routeInformationProvider.value.uri}; progress=${find.byType(CircularProgressIndicator).evaluate().length}; reddit=${find.byType(RedditDashboard).evaluate().length}',
        );
      }
      expect(
        find.text('Reddit no está disponible temporalmente'),
        findsOneWidget,
      );
      if (route.contains('trends')) {
        expect(find.byType(trends.TrendsTechScreen), findsOneWidget);
        expect(
          find.text('Trend Score temporalmente no disponible'),
          findsOneWidget,
        );
      }
      expect(
        service.calls.where(
          (c) => c.startsWith('reddit_') || c.startsWith('interseccion_'),
        ),
        isEmpty,
      );
      expect(service.calls, isNot(contains('profiles')));
      expect(tester.takeException(), isNull);
      await tester.pumpWidget(const SizedBox.shrink());
      router.dispose();
      await tester.pump();
    }
  });
  testWidgets('historical notice exposes original UTC date and semantics', (
    tester,
  ) async {
    final semantics = tester.ensureSemantics();
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          dataServiceProvider.overrideWithValue(
            CommunityFixtureService('historical'),
          ),
        ],
        child: const MaterialApp(
          home: Scaffold(body: CommunityAvailabilityNotice()),
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Datos históricos de Reddit'), findsOneWidget);
    expect(find.textContaining('26/10/2026 UTC'), findsOneWidget);
    expect(
      find.bySemanticsLabel(
        RegExp('Datos históricos de Reddit.*26/10/2026 UTC'),
      ),
      findsOneWidget,
    );
    semantics.dispose();
  });
  testWidgets(
    'historical dashboard labels intersection and retains keyboard navigation',
    (tester) async {
      final service = CommunityFixtureService('historical');
      tester.view.physicalSize = const Size(390, 844);
      tester.view.devicePixelRatio = 1;
      addTearDown(() {
        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      });
      await tester.pumpWidget(
        ProviderScope(
          overrides: [dataServiceProvider.overrideWithValue(service)],
          child: MaterialApp(home: RedditDashboard()),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Datos históricos de Reddit'), findsOneWidget);
      expect(find.textContaining('26/10/2026 UTC'), findsWidgets);
      expect(find.text('histórico'), findsNWidgets(3));
      expect(find.textContaining('GitHub'), findsWidgets);
      await tester.sendKeyEvent(LogicalKeyboardKey.tab);
      await tester.pump();
      expect(FocusManager.instance.primaryFocus, isNotNull);
      expect(tester.takeException(), isNull);
      await tester.pumpWidget(const SizedBox.shrink());
    },
  );
  testWidgets('Home suppresses community highlights and blocked score', (
    tester,
  ) async {
    final semantics = tester.ensureSemantics();
    final service = CommunityFixtureService('historical');
    await tester.pumpWidget(
      ProviderScope(
        overrides: [dataServiceProvider.overrideWithValue(service)],
        child: const MaterialApp(
          home: Scaffold(body: SingleChildScrollView(child: HomeScreen())),
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(
      find.text('Trend Score temporalmente no disponible'),
      findsOneWidget,
    );
    expect(find.text('Datos históricos de Reddit'), findsOneWidget);
    expect(
      find.textContaining('es el tema más activo en Reddit'),
      findsNothing,
    );
    expect(service.calls, isNot(contains('highlights')));
    expect(service.calls, isNot(contains('score')));
    expect(find.text('24'), findsOneWidget);
    expect(
      find.bySemanticsLabel(
        RegExp(
          'Trend Score temporalmente no disponible.*GitHub y Stack Overflow',
        ),
      ),
      findsOneWidget,
    );
    expect(tester.takeException(), isNull);
    semantics.dispose();
  });
}
