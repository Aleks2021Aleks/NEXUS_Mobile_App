import 'package:flutter_test/flutter_test.dart';
import 'package:nexus_mobile/main.dart';

void main() {
  testWidgets('NEXUS home screen renders', (tester) async {
    await tester.pumpWidget(const NexusApp());
    expect(find.text('NEXUS'), findsOneWidget);
    expect(find.text('Грай. Виконуй. Перемагай.'), findsOneWidget);
  });
}
