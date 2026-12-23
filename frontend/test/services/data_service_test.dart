import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:frontend/models/run_manifest_models.dart';
import 'package:frontend/models/trend_history_models.dart';
import 'package:frontend/services/csv_service.dart';
import 'package:frontend/services/data_service.dart';

import '../support/community_fixture.dart';

// Synthetic assets only: published data changes weekly and recovery removes
// the Trend Score files, so these tests must not read the real bundle.
Map<String, String> _syntheticAssets() {
  Map<String, dynamic> entry(int rank) => {
    'ranking': rank,
    'tecnologia': 'Synthetic $rank',
    'trend_score': 90 - rank,
    'fuentes': 2,
  };
  Map<String, dynamic> snapshot(String date) => {
    'date': date,
    'top_10': [for (var rank = 1; rank <= 6; rank++) entry(rank)],
  };
  return {
    'assets/data/trend_score.csv':
        'ranking,tecnologia,trend_score,fuentes\n'
        '1,Synthetic CSV,42.5,2\n',
    'assets/data/trend_score_history.json': jsonEncode({
      'generated_at_utc': '2026-01-12T00:00:00Z',
      'snapshot_count': 2,
      'snapshots': [snapshot('2026-01-05'), snapshot('2026-01-12')],
    }),
    'assets/data/run_manifest.json': jsonEncode({
      'manifest_version': '1.0.0',
      'generated_at_utc': '2026-01-12T00:00:00Z',
      'dataset_summaries': [
        {'dataset': 'trend_score', 'row_count': 6},
      ],
    }),
    'assets/data/history_index.json': jsonEncode({
      'dataset_count': 1,
      'datasets': [
        {'dataset': 'trend_score'},
      ],
    }),
    'assets/data/reddit_sentimiento_public.json': jsonEncode({
      'dataset': 'reddit_sentimiento_frameworks',
      'frameworks': <Object>[],
    }),
    'assets/data/reddit_temas_history.json': jsonEncode({
      'dataset': 'reddit_temas_emergentes',
      'latest_topics': <Object>[],
    }),
    'assets/data/github_correlacion_history.json': jsonEncode({
      'dataset': 'github_correlacion',
      'latest_items': <Object>[],
      'summary': <String, Object>{},
    }),
  };
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  const service = DataService();
  late Map<String, String> assets;

  setUp(() {
    assets = _syntheticAssets();
    final messenger =
        TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
    messenger.setMockMessageHandler('flutter/assets', (message) async {
      final path = utf8.decode(
        message!.buffer.asUint8List(
          message.offsetInBytes,
          message.lengthInBytes,
        ),
      );
      final body = assets[path];
      return body == null
          ? null
          : ByteData.sublistView(Uint8List.fromList(utf8.encode(body)));
    });
    addTearDown(() => messenger.setMockMessageHandler('flutter/assets', null));
  });

  test('DataService.loadCsvRows loads trend_score csv', () async {
    final rows = await service.loadCsvRows('assets/data/trend_score.csv');
    expect(rows, isNotEmpty);
    expect(rows.first.containsKey('tecnologia'), true);
    expect(rows.single['tecnologia'], 'Synthetic CSV');
  });

  test('DataService.loadPublicRunManifest loads public manifest', () async {
    final manifest = await service.loadPublicRunManifest();
    expect(manifest.manifestVersion, isNotEmpty);
    expect(manifest.datasetSummaries, isNotEmpty);
  });

  test(
    'DataService.loadRedditSentimentPublic loads public reddit sentiment bridge',
    () async {
      final payload = await service.loadRedditSentimentPublic();
      expect(payload['dataset'], 'reddit_sentimiento_frameworks');
      expect(payload['frameworks'], isA<List<dynamic>>());
    },
  );

  test(
    'DataService.loadRedditTopicsHistoryPublic loads reddit topics history bridge',
    () async {
      final payload = await service.loadRedditTopicsHistoryPublic();
      expect(payload['dataset'], 'reddit_temas_emergentes');
      expect(payload['latest_topics'], isA<List<dynamic>>());
    },
  );

  test('DataService.loadHistoryIndex loads bridge history index', () async {
    final history = await service.loadHistoryIndex();
    expect(history.datasetCount, greaterThanOrEqualTo(0));
  });

  test(
    'DataService.loadTrendScoreHistory loads bridge trend history',
    () async {
      final trend = await service.loadTrendScoreHistory();
      expect(trend, isA<TrendScoreHistoryModel>());
      expect(trend.snapshotCount, 2);
      expect(trend.snapshots.last.date, '2026-01-12');
    },
  );

  test(
    'DataService.loadGithubCorrelationHistoryPublic loads correlation bridge',
    () async {
      final payload = await service.loadGithubCorrelationHistoryPublic();
      expect(payload['dataset'], 'github_correlacion');
      expect(payload['latest_items'], isA<List<dynamic>>());
      expect(payload['summary'], isA<Map<dynamic, dynamic>>());
    },
  );

  test('DataService.loadTrendTemporalView resolves view payload', () async {
    final view = await service.loadTrendTemporalView(topN: 5);
    expect(view.source, isNotEmpty);
    expect(view.snapshotCount, greaterThanOrEqualTo(0));
    expect(view.items.length, lessThanOrEqualTo(5));
    expect(view.source, 'bridge_json');
    expect(view.items.map((item) => item.tecnologia).first, 'Synthetic 1');
    expect(view.items, hasLength(5));
  });

  test('DataService falls back to the legacy CSV without the bridge', () async {
    assets.remove('assets/data/trend_score_history.json');

    final view = await service.loadTrendTemporalView(topN: 5);

    expect(view.source, 'csv_fallback');
    expect(view.items.single.tecnologia, 'Synthetic CSV');
  });

  test('DataService reports removed Trend Score assets as failures', () async {
    assets.remove('assets/data/trend_score.csv');
    assets.remove('assets/data/trend_score_history.json');

    await expectLater(
      service.loadCsvRows('assets/data/trend_score.csv'),
      throwsException,
    );
    await expectLater(service.loadTrendScoreHistory(), throwsException);
    await expectLater(service.loadTrendTemporalView(), throwsException);
  });

  for (final state in ['historical', 'unavailable']) {
    test('DataService loads a recovery manifest with $state Reddit', () async {
      assets['assets/data/run_manifest.json'] = jsonEncode(
        recoveryFixture(state),
      );

      final manifest = await service.loadPublicRunManifest();

      expect(manifest.isRecovery, true);
      expect(manifest.communityStatus, state);
      expect(manifest.trendScoreStatus, 'blocked_recovery');
      expect(manifest.availableSources, ['github', 'stackoverflow']);
      expect(
        buildSourceFreshnessLabel(manifest, 'reddit'),
        state == 'historical'
            ? 'Reddit (histórico): 26/10/2026 UTC'
            : 'Reddit: no disponible',
      );
    });
  }

  test('DataService rejects insecure remote JSON URLs', () async {
    await expectLater(
      service.loadJsonFromUrl('http://example.test/data.json'),
      throwsA(
        isA<Exception>().having(
          (error) => error.toString(),
          'message',
          contains('HTTPS'),
        ),
      ),
    );
  });

  test('CsvService rejects oversized remote JSON responses', () async {
    final client = MockClient(
      (_) async => http.Response.bytes(
        List<int>.filled(2 * 1024 * 1024 + 1, 0),
        200,
        headers: const {'content-type': 'application/json'},
      ),
    );

    await expectLater(
      CsvService.loadJsonFromUrl('https://example.test/data.json', client: client),
      throwsA(isA<Exception>().having((error) => error.toString(), 'message', contains('too large'))),
    );
  });
}
