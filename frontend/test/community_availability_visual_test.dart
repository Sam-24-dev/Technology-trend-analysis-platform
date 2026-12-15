import 'dart:io';
import 'dart:ui' as ui;

import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/providers/app_providers.dart';
import 'package:frontend/screens/home_screen.dart';
import 'package:frontend/screens/reddit_dashboard.dart';
import 'package:frontend/screens/trends_tech_screen.dart';

import 'support/community_fixture.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUpAll(() async {
    final fonts = Platform.environment['TTAP_VISUAL_FONTS'];
    if (fonts != null) {
      for (final entry in {
        'Roboto': 'roboto-regular.ttf',
        'MaterialIcons': 'materialicons-regular.otf',
      }.entries) {
        final loader = FontLoader(entry.key)
          ..addFont(
            File(
              '$fonts/${entry.value}',
            ).readAsBytes().then(ByteData.sublistView),
          );
        await loader.load();
      }
    }
  });
  for (final page in ['home', 'reddit', 'trends']) {
    for (final mobile in [true, false]) {
      testWidgets('synthetic $page ${mobile ? "mobile" : "desktop"}', (
        tester,
      ) async {
        final state = page == 'reddit' ? 'historical' : 'unavailable';
        final service = CommunityFixtureService(state);
        tester.view.physicalSize = mobile
            ? const Size(390, 844)
            : const Size(1280, 960);
        tester.view.devicePixelRatio = 1;
        addTearDown(() {
          tester.view.resetPhysicalSize();
          tester.view.resetDevicePixelRatio();
        });
        final key = GlobalKey();
        await tester.pumpWidget(
          ProviderScope(
            overrides: [dataServiceProvider.overrideWithValue(service)],
            child: RepaintBoundary(
              key: key,
              child: MaterialApp(
                debugShowCheckedModeBanner: false,
                theme: ThemeData(useMaterial3: true, fontFamily: 'Roboto'),
                home: Scaffold(
                  body: switch (page) {
                    'reddit' => RedditDashboard(),
                    'trends' => const TrendsTechScreen(technology: 'python'),
                    _ => const SingleChildScrollView(child: HomeScreen()),
                  },
                ),
              ),
            ),
          ),
        );
        await tester.pumpAndSettle();
        expect(
          find.text(
            page == 'reddit'
                ? 'Datos históricos de Reddit'
                : 'Reddit no está disponible temporalmente',
          ),
          findsOneWidget,
        );
        expect(tester.takeException(), isNull);
        // Optional local review output. CI needs no filesystem output or goldens.
        final output = Platform.environment['TTAP_VISUAL_OUTPUT'];
        if (output != null) {
          final boundary =
              key.currentContext!.findRenderObject()! as RenderRepaintBoundary;
          await tester.runAsync(() async {
            final image = await boundary.toImage();
            try {
              final bytes = await image.toByteData(
                format: ui.ImageByteFormat.png,
              );
              expect(bytes, isNotNull);
              await File(
                '$output/$page-${mobile ? "mobile" : "desktop"}.png',
              ).writeAsBytes(bytes!.buffer.asUint8List());
            } finally {
              image.dispose();
            }
          });
        }
        await tester.pumpWidget(const SizedBox.shrink());
      });
    }
  }
}
