import Foundation

// The same order as the app's favourites screen (src/lib/smart-order.ts), without
// the distance: the widget does not know where the phone is. Keep the two in step.

enum SmartOrder {
  static let windowMinutes = 90.0
  static let historyDays = 60.0

  private static let toronto: Calendar = {
    var calendar = Calendar(identifier: .gregorian)
    calendar.timeZone = TimeZone(identifier: "America/Toronto")!
    return calendar
  }()

  private static func localTime(_ epoch: Double) -> (minutes: Double, weekend: Bool) {
    let date = Date(timeIntervalSince1970: epoch)
    let parts = toronto.dateComponents([.hour, .minute, .weekday], from: date)
    return (Double(parts.hour! * 60 + parts.minute!), parts.weekday == 1 || parts.weekday == 7)
  }

  /// How much each route is opened around this time, on the same kind of day
  static func usageNow(_ opens: [Open], now: Double) -> [String: Double] {
    let here = localTime(now)
    var scores: [String: Double] = [:]
    for open in opens where open.at <= now && now - open.at <= historyDays * 86400 {
      let then = localTime(open.at)
      if then.weekend != here.weekend { continue }
      let apart = abs(then.minutes - here.minutes)
      let minutes = min(apart, 1440 - apart)
      if minutes > windowMinutes { continue }
      // Added up in the same order as in the app, so both round to the same whole number
      scores[open.key] = (scores[open.key] ?? 0) + 1 - minutes / windowMinutes
    }
    return scores
  }

  /// Favourites to show now. `first` (a favourite's key) goes on top when given.
  static func order(_ state: SharedState, now: Double, first: String? = nil) -> [Favourite] {
    let usage = state.order == "saved" ? [:] : usageNow(state.opens, now: now)
    return state.favourites.enumerated()
      .map { (index: $0.offset, favourite: $0.element, usage: (usage[$0.element.key] ?? 0).rounded()) }
      .sorted { a, b in
        let (aFirst, bFirst) = (a.favourite.key == first, b.favourite.key == first)
        if aFirst != bFirst { return aFirst }
        return a.usage != b.usage ? a.usage > b.usage : a.index < b.index
      }
      .map(\.favourite)
  }
}
