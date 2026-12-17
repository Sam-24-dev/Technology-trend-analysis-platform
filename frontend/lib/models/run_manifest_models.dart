const String kAnalysisPeriodFallbackLabel =
    'Per\u00EDodo de an\u00E1lisis: \u00FAltimos 12 meses';

String buildAnalysisPeriodLabel(RunManifestPublic? manifest) {
  if (manifest?.isRecovery == true) {
    return 'Período de análisis no acreditado';
  }
  if (manifest == null) {
    return kAnalysisPeriodFallbackLabel;
  }
  final DateTime? start = DateTime.tryParse(manifest.sourceWindowStartUtc);
  final DateTime? end = DateTime.tryParse(manifest.sourceWindowEndUtc);
  if (start == null || end == null) {
    return kAnalysisPeriodFallbackLabel;
  }
  return 'Per\u00EDodo de an\u00E1lisis: ${start.year}-${end.year}';
}

const List<String> kFreshnessSources = <String>[
  'github',
  'stackoverflow',
  'reddit',
];

const Map<String, String> _sourceLabels = <String, String>{
  'github': 'GitHub',
  'stackoverflow': 'Stack Overflow',
  'reddit': 'Reddit',
};

const Map<String, String> _sourceDatasetPrefixes = <String, String>{
  'github': 'github_',
  'stackoverflow': 'so_',
  'reddit': 'reddit_',
};

String buildSourceFreshnessLabel(RunManifestPublic? manifest, String source) {
  final String label = _sourceLabels[source] ?? source;
  final DateTime? updatedAt = _resolveSourceFreshness(manifest, source);
  if (updatedAt == null) {
    return '$label: no disponible';
  }
  final DateTime utc = updatedAt.toUtc();
  final String day = utc.day.toString().padLeft(2, '0');
  final String month = utc.month.toString().padLeft(2, '0');
  final historical =
      source == 'reddit' && manifest?.communityStatus == 'historical';
  return '$label${historical ? " (histórico)" : ""}: $day/$month/${utc.year} UTC';
}

List<String> buildSourceFreshnessLabels(RunManifestPublic? manifest) {
  return kFreshnessSources
      .map((String source) => buildSourceFreshnessLabel(manifest, source))
      .toList(growable: false);
}

DateTime? _resolveSourceFreshness(RunManifestPublic? manifest, String source) {
  final String? prefix = _sourceDatasetPrefixes[source];
  if (manifest == null || prefix == null) {
    return null;
  }

  DateTime? latestUpdate;
  final summaries =
      source == 'reddit' && manifest.communityStatus == 'historical'
      ? manifest.historicalDatasets
      : manifest.datasetSummaries;
  for (final RunManifestDatasetSummary dataset in summaries) {
    if (!dataset.dataset.startsWith(prefix)) {
      continue;
    }
    final DateTime? parsed = _parseUtcTimestamp(dataset.updatedAtUtc);
    if (parsed != null &&
        (latestUpdate == null || parsed.isAfter(latestUpdate))) {
      latestUpdate = parsed;
    }
  }
  return latestUpdate;
}

DateTime? _parseUtcTimestamp(String value) {
  if (!value.endsWith('Z')) {
    return null;
  }
  return DateTime.tryParse(value)?.toUtc();
}

class RunManifestDatasetSummary {
  final String dataset;
  final int rowCount;
  final String qualityStatus;
  final String updatedAtUtc;

  const RunManifestDatasetSummary({
    required this.dataset,
    required this.rowCount,
    required this.qualityStatus,
    required this.updatedAtUtc,
  });

  factory RunManifestDatasetSummary.fromMap(Map<String, dynamic> map) {
    return RunManifestDatasetSummary(
      dataset: map['dataset']?.toString() ?? '',
      rowCount: int.tryParse(map['row_count']?.toString() ?? '0') ?? 0,
      qualityStatus: map['quality_status']?.toString() ?? 'warning',
      updatedAtUtc: map['updated_at_utc']?.toString() ?? '',
    );
  }
}

class RunManifestPublic {
  final String manifestVersion;
  final String generatedAtUtc;
  final String sourceWindowStartUtc;
  final String sourceWindowEndUtc;
  final String qualityGateStatus;
  final bool degradedMode;
  final List<String> availableSources;
  final List<RunManifestDatasetSummary> datasetSummaries;
  final int totalReposExtraidos;
  final int totalReposClasificables;
  final int soLanguagesCount;
  final String? notes;
  final String? communityStatus;
  final List<RunManifestDatasetSummary> historicalDatasets;
  final String? trendScoreStatus;

  bool get isRecovery => manifestVersion == '1.1.0';

  const RunManifestPublic({
    required this.manifestVersion,
    required this.generatedAtUtc,
    required this.sourceWindowStartUtc,
    required this.sourceWindowEndUtc,
    required this.qualityGateStatus,
    required this.degradedMode,
    required this.availableSources,
    required this.datasetSummaries,
    required this.totalReposExtraidos,
    required this.totalReposClasificables,
    required this.soLanguagesCount,
    required this.notes,
    this.communityStatus,
    this.historicalDatasets = const [],
    this.trendScoreStatus,
  });

  factory RunManifestPublic.fromMap(Map<String, dynamic> map) {
    final recoveryFields = [
      'community_status',
      'historical_datasets',
      'trend_score_status',
    ];
    if (map['manifest_version'] == '1.1.0' ||
        recoveryFields.any(map.containsKey)) {
      _validateRecoveryMap(map);
    }
    final rawSources = (map['available_sources'] as List?) ?? const [];
    final rawDatasets = (map['dataset_summaries'] as List?) ?? const [];

    return RunManifestPublic(
      manifestVersion: map['manifest_version']?.toString() ?? '',
      generatedAtUtc: map['generated_at_utc']?.toString() ?? '',
      sourceWindowStartUtc: map['source_window_start_utc']?.toString() ?? '',
      sourceWindowEndUtc: map['source_window_end_utc']?.toString() ?? '',
      qualityGateStatus: map['quality_gate_status']?.toString() ?? 'unknown',
      degradedMode: map['degraded_mode'] == true,
      availableSources: rawSources.map((item) => item.toString()).toList(),
      datasetSummaries: rawDatasets
          .whereType<Map>()
          .map(
            (item) =>
                RunManifestDatasetSummary.fromMap(item.cast<String, dynamic>()),
          )
          .toList(),
      totalReposExtraidos:
          int.tryParse(map['total_repos_extraidos']?.toString() ?? '0') ?? 0,
      totalReposClasificables:
          int.tryParse(map['total_repos_clasificables']?.toString() ?? '0') ??
          0,
      soLanguagesCount:
          int.tryParse(map['so_languages_count']?.toString() ?? '0') ?? 0,
      notes: map['notes']?.toString(),
      communityStatus: map['community_status'] as String?,
      historicalDatasets: ((map['historical_datasets'] as List?) ?? const [])
          .map(
            (item) => RunManifestDatasetSummary.fromMap(
              (item as Map).cast<String, dynamic>(),
            ),
          )
          .toList(),
      trendScoreStatus: map['trend_score_status'] as String?,
    );
  }
}

const kRecoveryCoreDatasets = <String>{
  'github_ai_repos_insights',
  'github_commits_frameworks',
  'github_commits_frameworks_monthly',
  'github_correlacion',
  'github_lenguajes',
  'github_repos_2025',
  'so_volumen_preguntas',
  'so_tasa_aceptacion',
  'so_tendencias_mensuales',
};
const kCommunityDatasets = <String>{
  'reddit_sentimiento_frameworks',
  'reddit_temas_emergentes',
  'interseccion_github_reddit',
};

DateTime parseCanonicalManifestUtc(Object? raw) {
  if (raw is! String ||
      !RegExp(
        r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z$',
      ).hasMatch(raw)) {
    throw const FormatException('Invalid manifest UTC timestamp');
  }
  final value = DateTime.tryParse(raw);
  // Dart normalizes impossible dates; the contract does not.
  if (value == null ||
      !value.isUtc ||
      value.toIso8601String().substring(0, 19) != raw.substring(0, 19)) {
    throw const FormatException('Invalid manifest UTC timestamp');
  }
  return value;
}

void _validateRecoveryMap(Map<String, dynamic> map) {
  Never invalid() => throw const FormatException('Invalid recovery manifest');
  const allowed = {
    'manifest_version',
    'generated_at_utc',
    'source_window_start_utc',
    'source_window_end_utc',
    'quality_gate_status',
    'degraded_mode',
    'available_sources',
    'dataset_summaries',
    'total_repos_extraidos',
    'total_repos_clasificables',
    'so_languages_count',
    'notes',
    'community_status',
    'historical_datasets',
    'trend_score_status',
  };
  if (map.keys.any((k) => !allowed.contains(k)) ||
      (map['notes'] != null && map['notes'] is! String)) {
    invalid();
  }
  if (map['manifest_version'] != '1.1.0' ||
      ![
        'current',
        'historical',
        'unavailable',
      ].contains(map['community_status']) ||
      map['quality_gate_status'] != 'pass_with_warnings' ||
      map['degraded_mode'] != true ||
      map['trend_score_status'] != 'blocked_recovery') {
    invalid();
  }
  final state = map['community_status'];
  final sources = map['available_sources'];
  final expectedSources = [
    'github',
    'stackoverflow',
    if (state == 'current') 'reddit',
  ];
  if (sources is! List ||
      sources.length != expectedSources.length ||
      sources.asMap().entries.any((e) => e.value != expectedSources[e.key])) {
    invalid();
  }
  final reference = parseCanonicalManifestUtc(map['generated_at_utc']);
  final start = parseCanonicalManifestUtc(map['source_window_start_utc']);
  final end = parseCanonicalManifestUtc(map['source_window_end_utc']);
  if (end != reference) {
    invalid();
  }
  Map<String, Map> summaries(
    Object? raw,
    Set<String> expected,
    bool historical,
  ) {
    if (raw is! List) {
      invalid();
    }
    final indexed = <String, Map>{};
    for (final item in raw) {
      if (item is! Map ||
          item.length != 4 ||
          item['dataset'] is! String ||
          !expected.contains(item['dataset']) ||
          indexed.containsKey(item['dataset'])) {
        invalid();
      }
      if (item['row_count'] is! int ||
          item['row_count'] < (historical ? 0 : 1) ||
          item['quality_status'] != 'pass') {
        invalid();
      }
      final at = parseCanonicalManifestUtc(item['updated_at_utc']);
      if (at.isAfter(reference) ||
          (!historical &&
              reference.difference(at) > const Duration(hours: 192))) {
        invalid();
      }
      indexed[item['dataset'] as String] = item;
    }
    if (indexed.length != expected.length) {
      invalid();
    }
    return indexed;
  }

  final current = summaries(map['dataset_summaries'], {
    ...kRecoveryCoreDatasets,
    if (state == 'current') ...kCommunityDatasets,
  }, false);
  summaries(
    map['historical_datasets'],
    state == 'historical' ? kCommunityDatasets : {},
    true,
  );
  final oldest = current.values
      .map((e) => parseCanonicalManifestUtc(e['updated_at_utc']))
      .reduce((a, b) => a.isBefore(b) ? a : b);
  if (start != oldest) {
    invalid();
  }
  for (final field in [
    'total_repos_extraidos',
    'total_repos_clasificables',
    'so_languages_count',
  ]) {
    if (map[field] is! int || map[field] < 0) {
      invalid();
    }
  }
  if (map['total_repos_extraidos'] !=
          current['github_repos_2025']!['row_count'] ||
      map['total_repos_clasificables'] > map['total_repos_extraidos'] ||
      map['so_languages_count'] !=
          current['so_volumen_preguntas']!['row_count']) {
    invalid();
  }
}
