import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/community_availability.dart';
import '../providers/app_providers.dart';

class CommunityAvailabilityNotice extends ConsumerWidget {
  static const _scoreExplanation =
      'Se mantienen las señales de GitHub y Stack Overflow, sin recalcular el indicador.';
  final bool scoreOnly;
  const CommunityAvailabilityNotice({super.key, this.scoreOnly = false});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final availability = ref.watch(communityAvailabilityProvider);
    if (scoreOnly ? availability.allowsScore : !availability.needsNotice) {
      return const SizedBox.shrink();
    }
    final message = scoreOnly
        ? CommunityAvailability.scoreMessage
        : availability.communityMessage;
    final date = scoreOnly ? null : availability.originalDateLabel;
    return Semantics(
      container: true,
      liveRegion: true,
      label: [message, ?date, if (scoreOnly) _scoreExplanation].join('. '),
      child: ExcludeSemantics(
        child: Container(
          key: Key(
            scoreOnly
                ? 'score-unavailable-notice'
                : 'community-availability-notice',
          ),
          padding: const EdgeInsets.all(16),
          margin: const EdgeInsets.symmetric(vertical: 8),
          decoration: BoxDecoration(
            color: const Color(0xFFFFF7ED),
            borderRadius: BorderRadius.circular(12),
            border: Border.all(color: const Color(0xFFFED7AA)),
          ),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Icon(Icons.info_outline, color: Color(0xFF9A3412)),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      message,
                      style: Theme.of(context).textTheme.titleSmall,
                    ),
                    if (date != null) Text(date),
                    if (scoreOnly) const Text(_scoreExplanation),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
