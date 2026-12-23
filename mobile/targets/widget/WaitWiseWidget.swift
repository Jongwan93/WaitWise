import SwiftUI
import WidgetKit

@main
struct WaitWiseWidget: Widget {
  // src/lib/widget.ios.ts reloads the widget by this name
  static let kind = "arrivals"

  var body: some WidgetConfiguration {
    AppIntentConfiguration(kind: Self.kind, intent: ChooseFavouriteIntent.self, provider: Provider()) { entry in
      ArrivalsView(entry: entry).containerBackground(.background, for: .widget)
    }
    .configurationDisplayName("Next arrivals")
    .description("Live arrivals for the routes you ride at this time of day.")
    .supportedFamilies([.systemSmall, .systemMedium])
  }
}
