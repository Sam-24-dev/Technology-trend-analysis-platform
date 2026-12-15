import '../models/dashboard_domain_models.dart';
import '../models/data_load_state.dart';
import '../models/reddit_models.dart';
import '../models/run_manifest_models.dart';
import '../services/data_service.dart';

class RedditRepository {
  final DataService dataService;

  const RedditRepository(this.dataService);

  Future<DataLoadState<RedditDashboardData>> loadDashboardData({
    RunManifestPublic? manifest,
  }) async {
    if (manifest?.isRecovery == true) return _loadRecoveryData(manifest!);
    final errors = <String>[];
    List<SentimientoModel> sentimiento = [];
    List<TemasEmergentesModel> temas = [];
    List<InterseccionModel> interseccion = [];
    RedditSentimentSummaryModel? sentimientoSummary;
    RedditTemasHistoryModel? temasHistory;
    RedditInterseccionHistoryModel? interseccionHistory;

    bool loadedSentimentFromPublicBridge = false;
    try {
      final Map<String, dynamic> payload = await dataService
          .loadRedditSentimentPublic();
      final List<dynamic> rawFrameworks =
          (payload['frameworks'] as List?) ?? const <dynamic>[];
      sentimiento = rawFrameworks
          .whereType<Map>()
          .map((item) => SentimientoModel.fromMap(item.cast<String, dynamic>()))
          .toList();
      final Map<String, dynamic> rawSummary =
          (payload['summary'] as Map?)?.cast<String, dynamic>() ??
          const <String, dynamic>{};
      if (rawSummary.isNotEmpty) {
        sentimientoSummary = RedditSentimentSummaryModel.fromMap(rawSummary);
      }
      if (sentimiento.isNotEmpty) {
        loadedSentimentFromPublicBridge = true;
      }
    } catch (_) {
      loadedSentimentFromPublicBridge = false;
    }

    if (!loadedSentimentFromPublicBridge) {
      try {
        final rows = await dataService.loadCsvRows(
          'assets/data/reddit_sentimiento_frameworks.csv',
        );
        sentimiento = rows
            .map((item) => SentimientoModel.fromMap(item))
            .toList();
      } catch (error) {
        errors.add('reddit_sentimiento_frameworks.csv: $error');
      }
    }

    bool loadedTopicsFromPublicBridge = false;
    try {
      final Map<String, dynamic> payload = await dataService
          .loadRedditTopicsHistoryPublic();
      temasHistory = RedditTemasHistoryModel.fromMap(payload);
      final List<dynamic> rawTopics =
          (payload['latest_topics'] as List?) ?? const <dynamic>[];
      temas = rawTopics
          .whereType<Map>()
          .map(
            (item) =>
                TemasEmergentesModel.fromMap(item.cast<String, dynamic>()),
          )
          .toList();
      if (temas.isNotEmpty) {
        loadedTopicsFromPublicBridge = true;
      }
    } catch (_) {
      loadedTopicsFromPublicBridge = false;
    }

    if (!loadedTopicsFromPublicBridge) {
      try {
        final rows = await dataService.loadCsvRows(
          'assets/data/reddit_temas_emergentes.csv',
        );
        temas = rows.map((item) => TemasEmergentesModel.fromMap(item)).toList();
      } catch (error) {
        errors.add('reddit_temas_emergentes.csv: $error');
      }
    }

    try {
      final Map<String, dynamic> payload = await dataService
          .loadRedditIntersectionHistoryPublic();
      interseccionHistory = RedditInterseccionHistoryModel.fromMap(payload);
    } catch (_) {}

    try {
      final rows = await dataService.loadCsvRows(
        'assets/data/interseccion_github_reddit.csv',
      );
      interseccion = rows
          .map((item) => InterseccionModel.fromMap(item))
          .toList();
    } catch (error) {
      errors.add('interseccion_github_reddit.csv: $error');
    }

    if (sentimiento.isEmpty && temas.isEmpty && interseccion.isEmpty) {
      return DataLoadState.error(
        'reddit domain has no available datasets. ${errors.join(" | ")}',
      );
    }

    final payload = RedditDashboardData(
      sentimiento: sentimiento,
      temas: temas,
      interseccion: interseccion,
      sentimientoSummary: sentimientoSummary,
      temasHistory: temasHistory,
      interseccionHistory: interseccionHistory,
    );
    if (errors.isNotEmpty) {
      return DataLoadState.degraded(payload, message: errors.join(' | '));
    }
    return DataLoadState.data(payload);
  }

  Future<DataLoadState<RedditDashboardData>> _loadRecoveryData(
    RunManifestPublic manifest,
  ) async {
    if (manifest.communityStatus == 'unavailable') {
      return DataLoadState.degraded(
        null,
        message: 'Reddit no está disponible temporalmente',
      );
    }
    try {
      final expected = {
        for (final s
            in manifest.communityStatus == 'historical'
                ? manifest.historicalDatasets
                : manifest.datasetSummaries)
          s.dataset: s,
      };
      final sentiment = await dataService.loadRedditSentimentPublic();
      final topics = await dataService.loadRedditTopicsHistoryPublic();
      final intersection = await dataService
          .loadRedditIntersectionHistoryPublic();
      void check(
        Map<String, dynamic> bridge,
        String name,
        String items,
        String count,
      ) {
        final summary = expected[name];
        final rows = bridge[items];
        final provenance = bridge['source_provenance'];
        if (summary == null ||
            rows is! List ||
            rows.any((r) => r is! Map) ||
            rows.length != summary.rowCount ||
            bridge[count] != summary.rowCount ||
            bridge['dataset'] != name ||
            bridge['source_updated_at_utc'] != summary.updatedAtUtc ||
            provenance is! Map ||
            provenance.length != 3 ||
            provenance['source'] != 'reddit' ||
            provenance['mode'] != 'source_package' ||
            provenance['source_date_utc'] !=
                summary.updatedAtUtc.substring(0, 10)) {
          throw const FormatException(
            'Community assets do not match the manifest',
          );
        }
        if (name != 'reddit_sentimiento_frameworks' &&
            bridge['latest_snapshot_date'] != provenance['source_date_utc']) {
          throw const FormatException('Community snapshot date mismatch');
        }
      }

      check(
        sentiment,
        'reddit_sentimiento_frameworks',
        'frameworks',
        'framework_count',
      );
      check(topics, 'reddit_temas_emergentes', 'latest_topics', 'topic_count');
      check(
        intersection,
        'interseccion_github_reddit',
        'latest_items',
        'item_count',
      );
      return DataLoadState.data(
        RedditDashboardData(
          sentimiento: (sentiment['frameworks'] as List)
              .map(
                (r) => SentimientoModel.fromMap(Map<String, dynamic>.from(r)),
              )
              .toList(),
          temas: (topics['latest_topics'] as List)
              .map(
                (r) =>
                    TemasEmergentesModel.fromMap(Map<String, dynamic>.from(r)),
              )
              .toList(),
          interseccion: (intersection['latest_items'] as List)
              .map(
                (r) => InterseccionModel.fromMap(Map<String, dynamic>.from(r)),
              )
              .toList(),
          sentimientoSummary: sentiment['summary'] is Map
              ? RedditSentimentSummaryModel.fromMap(
                  Map<String, dynamic>.from(sentiment['summary']),
                )
              : null,
          temasHistory: RedditTemasHistoryModel.fromMap(topics),
          interseccionHistory: RedditInterseccionHistoryModel.fromMap(
            intersection,
          ),
        ),
      );
    } catch (_) {
      // No CSV or cached fallback may replace explicitly identified recovery assets.
      return DataLoadState.error(
        'No se pudieron verificar los datos de Reddit para este período.',
      );
    }
  }
}
