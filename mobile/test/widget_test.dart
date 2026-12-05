import 'package:flutter_test/flutter_test.dart';
import 'package:nexus_mobile/main.dart';

void main() {
  test('NEXUS root widget can be constructed', () {
    expect(const NexusApp(), isA<NexusApp>());
  });
}
