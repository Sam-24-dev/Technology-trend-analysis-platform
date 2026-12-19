import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/models/stackoverflow_models.dart';

void main() {
  test('comparison requires distinct periods and a positive relative base', () {
    final cases = <(List<int>, bool, bool)>[
      ([], false, false),
      ([12], false, false),
      ([0], false, false),
      ([0, 12], true, false),
      ([12, 0], true, true),
      ([12, 12], true, true),
      ([12, 24], true, true),
      ([24, 12], true, true),
    ];
    for (final (points, absolute, relative) in cases) {
      final months = List.generate(points.length, (i) => '2026-${i + 1}');
      final model = StackOverflowTrendSeriesModel.fromMap({
        'points': points,
        'has_comparison': true,
        'has_relative_comparison': true,
      }, months: months);
      expect(model.hasComparison, absolute, reason: '$points');
      expect(model.hasRelativeComparison, relative, reason: '$points');
    }
  });

  test('legacy infers availability and flags cannot override evidence', () {
    final data = {
      'points': [12, 0],
    };
    expect(
      StackOverflowTrendSeriesModel.fromMap(
        data,
        months: ['a', 'b'],
      ).hasRelativeComparison,
      true,
    );
    expect(
      StackOverflowTrendSeriesModel.fromMap(
        data,
        months: ['a', 'a'],
      ).hasComparison,
      false,
    );
    expect(
      StackOverflowTrendSeriesModel.fromMap(
        {...data, 'has_comparison': false},
        months: ['a', 'b'],
      ).hasComparison,
      false,
    );
    expect(
      StackOverflowTrendSeriesModel.fromMap(
        {...data, 'has_relative_comparison': 'yes'},
        months: ['a', 'b'],
      ).hasRelativeComparison,
      false,
    );
  });

  test('metrics and summary come from points, not contradictory fields', () {
    final history = StackOverflowTrendsHistoryModel.fromMap({
      'months': ['2026-01', '2026-02'],
      'series': [
        {
          'tecnologia': 'valid',
          'points': [12, 24],
          'retention_pct': 0,
        },
        {
          'tecnologia': 'unknown',
          'points': [0, 999],
          'retention_pct': 999,
        },
      ],
      'summary': {
        'best_retention': {'tecnologia': 'unknown', 'retention_pct': 999},
      },
    });
    expect(history.series.first.retentionPct, 200);
    expect(history.summary.bestRetention!.tecnologia, 'valid');
    expect(history.summary.largestRelativeDrop, isNull);
    final short = StackOverflowTrendsHistoryModel.fromMap({
      'months': ['2026-01'],
      'series': [
        {
          'tecnologia': 'single',
          'points': [12],
        },
      ],
      'summary': {
        'best_retention': {'tecnologia': 'single', 'retention_pct': 100},
      },
    });
    expect(short.summary.bestRetention, isNull);
  });

  test('an invalid point is not replaced with a fabricated zero', () {
    final item = StackOverflowTrendSeriesModel.fromMap(
      {
        'points': [12, null],
        'has_comparison': true,
        'has_relative_comparison': true,
      },
      months: ['2026-01', '2026-02'],
    );
    expect(item.points, isEmpty);
    expect(item.hasComparison, false);
    expect(item.hasRelativeComparison, false);
    final history = StackOverflowTrendsHistoryModel.fromMap({
      'months': ['2026-01', '2026-02'],
      'series': [
        {
          'tecnologia': 'invalid',
          'points': [12, null],
        },
      ],
    });
    expect(history.summary.currentLeader, isNull);
  });
}
