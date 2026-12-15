import 'package:frontend/models/dashboard_domain_models.dart';
import 'package:frontend/models/run_manifest_models.dart';
import 'fake_data_service.dart';

Map<String, dynamic> recoveryFixture(String state) {
  const current = '2026-12-15T00:00:00Z';
  final communityDate = state == 'historical'
      ? '2026-10-26T03:00:00Z'
      : current;
  Map<String, dynamic> summary(String name, String at) => {
    'dataset': name,
    'row_count': 1,
    'quality_status': 'pass',
    'updated_at_utc': at,
  };
  return {
    'manifest_version': '1.1.0',
    'generated_at_utc': current,
    'source_window_start_utc': current,
    'source_window_end_utc': current,
    'quality_gate_status': 'pass_with_warnings',
    'degraded_mode': true,
    'available_sources': [
      'github',
      'stackoverflow',
      if (state == 'current') 'reddit',
    ],
    'dataset_summaries': [
      for (final d in kRecoveryCoreDatasets) summary(d, current),
      if (state == 'current')
        for (final d in kCommunityDatasets) summary(d, communityDate),
    ],
    'historical_datasets': [
      if (state == 'historical')
        for (final d in kCommunityDatasets) summary(d, communityDate),
    ],
    'community_status': state,
    'trend_score_status': 'blocked_recovery',
    'total_repos_extraidos': 1,
    'total_repos_clasificables': 1,
    'so_languages_count': 1,
  };
}

class CommunityFixtureService extends FakeDataService {
  Map<String, dynamic> manifestPayload;
  final calls = <String>[];
  bool corruptBridge = false;
  int repositoryCount = 12;
  int questionCount = 24;
  CommunityFixtureService(String state)
    : manifestPayload = recoveryFixture(state);

  @override
  Future<RunManifestPublic> loadPublicRunManifest() async =>
      RunManifestPublic.fromMap(manifestPayload);

  Map<String, dynamic> bridge(
    String name,
    String items,
    String count,
    List<Map<String, dynamic>> rows,
  ) {
    final at = manifestPayload['community_status'] == 'historical'
        ? '2026-10-26T03:00:00Z'
        : '2026-12-15T00:00:00Z';
    calls.add(name);
    return {
      'dataset': name,
      count: 1,
      items: rows,
      'latest_snapshot_date': at.substring(0, 10),
      'source_updated_at_utc': corruptBridge ? '2026-01-01T00:00:00Z' : at,
      'source_provenance': {
        'source': 'reddit',
        'mode': 'source_package',
        'source_date_utc': at.substring(0, 10),
      },
    };
  }

  @override
  Future<Map<String, dynamic>> loadRedditSentimentPublic() async =>
      bridge('reddit_sentimiento_frameworks', 'frameworks', 'framework_count', [
        {
          'framework': 'Python',
          'total_menciones': 3,
          '% positivo': 100,
          '% neutro': 0,
          '% negativo': 0,
        },
      ]);
  @override
  Future<Map<String, dynamic>> loadRedditTopicsHistoryPublic() async =>
      bridge('reddit_temas_emergentes', 'latest_topics', 'topic_count', [
        {'tema': 'Python', 'menciones': 3},
      ]);
  @override
  Future<Map<String, dynamic>> loadRedditIntersectionHistoryPublic() async =>
      bridge('interseccion_github_reddit', 'latest_items', 'item_count', [
        {'tecnologia': 'Python', 'ranking_github': 1, 'ranking_reddit': 2},
      ]);
  @override
  Future<List<Map<String, dynamic>>> loadCsvRows(String path) async {
    calls.add(path);
    if (path.endsWith('github_lenguajes.csv')) {
      return [
        {'lenguaje': 'Python', 'repos_count': repositoryCount},
      ];
    }
    if (path.endsWith('so_volumen_preguntas.csv')) {
      return [
        {'lenguaje': 'Python', 'preguntas_nuevas_2025': questionCount},
      ];
    }
    return super.loadCsvRows(path);
  }

  @override
  Future<TrendTemporalViewData> loadTrendTemporalView({int topN = 5}) {
    calls.add('score');
    return super.loadTrendTemporalView(topN: topN);
  }

  @override
  Future<Map<String, dynamic>> loadTechnologyProfiles() {
    calls.add('profiles');
    return super.loadTechnologyProfiles();
  }

  @override
  Future<Map<String, dynamic>> loadHomeHighlights() {
    calls.add('highlights');
    return super.loadHomeHighlights();
  }
}
