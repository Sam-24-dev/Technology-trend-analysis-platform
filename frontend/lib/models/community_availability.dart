import 'data_load_state.dart';
import 'run_manifest_models.dart';

class CommunityAvailability {
  final RunManifestPublic? manifest;
  final bool invalid;
  final bool pending;

  const CommunityAvailability({
    this.manifest,
    this.invalid = false,
    this.pending = false,
  });

  factory CommunityAvailability.fromState(
    DataLoadState<RunManifestPublic> state,
  ) => CommunityAvailability(
    manifest: state.data,
    invalid: state.isError || state.data == null,
  );

  bool get isRecovery => manifest?.isRecovery == true;
  bool get isHistorical => manifest?.communityStatus == 'historical';
  bool get allowsCommunity =>
      !invalid &&
      !pending &&
      (!isRecovery || manifest!.communityStatus != 'unavailable');
  bool get allowsCurrentCommunity => allowsCommunity && !isHistorical;
  bool get allowsScore => !invalid && !pending && !isRecovery;
  bool get needsNotice => invalid || isRecovery;
  String get communityMessage {
    if (invalid) return 'No se pudo verificar la disponibilidad de Reddit.';
    if (pending) return 'Comprobando disponibilidad de Reddit…';
    if (isHistorical) return 'Datos históricos de Reddit';
    if (!allowsCommunity) return 'Reddit no está disponible temporalmente';
    return 'Datos de Reddit';
  }

  String? get originalDateLabel {
    if (manifest == null || !allowsCommunity) return null;
    final label = buildSourceFreshnessLabel(manifest, 'reddit');
    return label.replaceFirst(
      RegExp(r'^Reddit(?: \(histórico\))?: '),
      'Última actualización disponible: ',
    );
  }

  static const scoreMessage = 'Trend Score temporalmente no disponible';
}
