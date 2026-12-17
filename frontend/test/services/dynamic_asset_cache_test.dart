import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/services/csv_service.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test(
    'dynamic CSV and JSON loads do not reuse previous asset bytes',
    () async {
      var version = 1;
      final messenger =
          TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
      messenger.setMockMessageHandler('flutter/assets', (message) async {
        final path = utf8.decode(
          message!.buffer.asUint8List(
            message.offsetInBytes,
            message.lengthInBytes,
          ),
        );
        final value = path.endsWith('.json')
            ? '{"version":$version}'
            : 'name,value\nReact,$version\n';
        return ByteData.sublistView(Uint8List.fromList(utf8.encode(value)));
      });
      addTearDown(
        () => messenger.setMockMessageHandler('flutter/assets', null),
      );

      expect(
        (await CsvService.loadJsonAsMap(
          'assets/data/cache_probe.json',
        ))['version'],
        1,
      );
      expect(
        (await CsvService.loadCsvAsMap(
          'assets/data/cache_probe.csv',
        )).first['value'],
        '1',
      );
      version = 2;
      expect(
        (await CsvService.loadJsonAsMap(
          'assets/data/cache_probe.json',
        ))['version'],
        2,
      );
      expect(
        (await CsvService.loadCsvAsMap(
          'assets/data/cache_probe.csv',
        )).first['value'],
        '2',
      );
    },
  );
}
