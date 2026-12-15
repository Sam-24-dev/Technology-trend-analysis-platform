import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/dashboard_domain_models.dart';
import '../models/data_load_state.dart';
import '../models/home_highlights_models.dart';
import '../models/history_index_models.dart';
import '../models/run_manifest_models.dart';
import '../models/community_availability.dart';
import '../models/technology_profile_models.dart';
import '../repositories/home_repository.dart';
import '../repositories/github_repository.dart';
import '../repositories/reddit_repository.dart';
import '../repositories/run_manifest_repository.dart';
import '../repositories/stackoverflow_repository.dart';
import '../repositories/technology_profiles_repository.dart';
import '../repositories/trend_repository.dart';
import '../services/data_service.dart';

final homeReturnScrollOffsetProvider = StateProvider<double?>((ref) => null);
final homeReturnViewIndexProvider = StateProvider<int?>((ref) => null);

final dataServiceProvider = Provider<DataService>((ref) {
  return const DataService();
});

final runManifestRepositoryProvider = Provider<RunManifestRepository>((ref) {
  return RunManifestRepository(ref.watch(dataServiceProvider));
});

final trendRepositoryProvider = Provider<TrendRepository>((ref) {
  return TrendRepository(ref.watch(dataServiceProvider));
});

final technologyProfilesRepositoryProvider =
    Provider<TechnologyProfilesRepository>((ref) {
      return TechnologyProfilesRepository(ref.watch(dataServiceProvider));
    });

final githubRepositoryProvider = Provider<GithubRepository>((ref) {
  return GithubRepository(ref.watch(dataServiceProvider));
});

final stackoverflowRepositoryProvider = Provider<StackOverflowRepository>((
  ref,
) {
  return StackOverflowRepository(ref.watch(dataServiceProvider));
});

final homeRepositoryProvider = Provider<HomeRepository>((ref) {
  return HomeRepository(ref.watch(dataServiceProvider));
});

final redditRepositoryProvider = Provider<RedditRepository>((ref) {
  return RedditRepository(ref.watch(dataServiceProvider));
});

final runManifestProvider = FutureProvider<DataLoadState<RunManifestPublic>>((
  ref,
) async {
  return ref.watch(runManifestRepositoryProvider).loadRunManifest();
});

final communityAvailabilityProvider = Provider<CommunityAvailability>((ref) {
  final state = ref.watch(runManifestProvider);
  if (state.isLoading) return const CommunityAvailability(pending: true);
  if (state.hasError) return const CommunityAvailability(invalid: true);
  return CommunityAvailability.fromState(state.requireValue);
});

final historyIndexProvider = FutureProvider<DataLoadState<HistoryIndexModel>>((
  ref,
) async {
  return ref.watch(runManifestRepositoryProvider).loadHistoryIndex();
});

final trendTemporalProvider =
    FutureProvider<DataLoadState<TrendTemporalViewData>>((ref) async {
      final availability = CommunityAvailability.fromState(
        await ref.watch(runManifestProvider.future),
      );
      if (!availability.allowsScore) {
        return DataLoadState.degraded(
          null,
          message: CommunityAvailability.scoreMessage,
        );
      }
      return ref.watch(trendRepositoryProvider).loadTrendTemporalView();
    });

final technologyProfilesProvider =
    FutureProvider<DataLoadState<TechnologyProfilesPayload>>((ref) async {
      final availability = CommunityAvailability.fromState(
        await ref.watch(runManifestProvider.future),
      );
      if (!availability.allowsScore) {
        return DataLoadState.degraded(
          null,
          message: CommunityAvailability.scoreMessage,
        );
      }
      return ref
          .watch(technologyProfilesRepositoryProvider)
          .loadTechnologyProfiles();
    });

final githubDashboardProvider = FutureProvider<DataLoadState<GithubDashboardData>>((
  ref,
) async {
  // Metadata changes expire data caches, but metadata errors do not gate core sources.
  ref.watch(runManifestProvider.future);
  return ref.watch(githubRepositoryProvider).loadDashboardData();
});

final stackoverflowDashboardProvider =
    FutureProvider<DataLoadState<StackOverflowDashboardData>>((ref) async {
      ref.watch(runManifestProvider.future);
      return ref.watch(stackoverflowRepositoryProvider).loadDashboardData();
    });

final redditDashboardProvider =
    FutureProvider<DataLoadState<RedditDashboardData>>((ref) async {
      final availability = CommunityAvailability.fromState(
        await ref.watch(runManifestProvider.future),
      );
      if (!availability.allowsCommunity) {
        return DataLoadState.degraded(
          null,
          message: availability.communityMessage,
        );
      }
      return ref
          .watch(redditRepositoryProvider)
          .loadDashboardData(manifest: availability.manifest);
    });

final homeHighlightsProvider =
    FutureProvider<DataLoadState<HomeHighlightsPayloadModel>>((ref) async {
      final availability = CommunityAvailability.fromState(
        await ref.watch(runManifestProvider.future),
      );
      // Legacy highlights cannot certify the current recovery snapshot.
      if (availability.isRecovery || availability.invalid) {
        return DataLoadState.degraded(
          null,
          message: 'Se muestran señales actuales por fuente.',
        );
      }
      return ref.watch(homeRepositoryProvider).loadHomeHighlights();
    });

final frontendHealthProvider =
    Provider<AsyncValue<DataLoadState<FrontendHealthData>>>((ref) {
      final manifestAsync = ref.watch(runManifestProvider);

      return manifestAsync.whenData((manifestState) {
        final manifest = manifestState.data;
        if (manifestState.isError || manifest == null) {
          return DataLoadState.degraded(
            const FrontendHealthData(
              status: 'unknown',
              message: 'metadata unavailable',
              degradedMode: true,
              availableSourcesCount: 0,
            ),
            message: manifestState.message ?? 'metadata unavailable',
          );
        }

        return DataLoadState.data(
          FrontendHealthData(
            status: manifest.qualityGateStatus,
            message: manifest.notes ?? 'metadata available',
            degradedMode: manifest.degradedMode,
            availableSourcesCount: manifest.availableSources.length,
          ),
        );
      });
    });
