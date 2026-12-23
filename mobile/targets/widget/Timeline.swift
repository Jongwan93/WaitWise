import AppIntents
import WidgetKit

struct FavouriteEntity: AppEntity {
  static let typeDisplayRepresentation: TypeDisplayRepresentation = "Favourite"
  static let defaultQuery = FavouriteQuery()

  /// The default: no favourite is put first
  static let usual = FavouriteEntity(id: "usual", title: "Usual for this time", stop: nil)

  let id: String
  let title: String
  let stop: String?

  private init(id: String, title: String, stop: String?) {
    self.id = id
    self.title = title
    self.stop = stop
  }

  init(_ f: Favourite) {
    id = f.key
    title = "\(f.short_name) \(f.destination)"
    stop = f.stop_name
  }

  var displayRepresentation: DisplayRepresentation {
    guard let stop else { return DisplayRepresentation(title: "\(title)") }
    return DisplayRepresentation(title: "\(title)", subtitle: "\(stop)")
  }
}

struct FavouriteQuery: EntityQuery {
  func entities(for ids: [String]) async throws -> [FavouriteEntity] {
    try await suggestedEntities().filter { ids.contains($0.id) }
  }

  func suggestedEntities() async throws -> [FavouriteEntity] {
    [.usual] + (Store.state()?.favourites ?? []).map { FavouriteEntity($0) }
  }

  func defaultResult() async -> FavouriteEntity? { .usual }
}

struct ChooseFavouriteIntent: WidgetConfigurationIntent {
  static let title: LocalizedStringResource = "Favourite"
  static let description = IntentDescription("The favourite to show first.")

  @Parameter(title: "Show first")
  var favourite: FavouriteEntity?
}

/// The refresh button. WidgetKit asks for a new timeline when it finishes.
struct RefreshIntent: AppIntent {
  static let title: LocalizedStringResource = "Refresh arrivals"
  static let isDiscoverable = false

  func perform() async throws -> some IntentResult { .result() }
}

struct Row: Hashable {
  let favourite: Favourite
  /// nil when nothing has been received
  let arrivals: [Arrival]?
  let fetchedAt: Date?
}

struct ArrivalsEntry: TimelineEntry {
  /// Arrivals older than this are not shown: no time is better than a wrong one
  static let maxAge: TimeInterval = 60 * 60

  let date: Date
  let rows: [Row]

  /// Arrivals still to come at this entry's time, or nil when not known
  func upcoming(_ row: Row) -> [Arrival]? {
    guard let arrivals = row.arrivals, let at = row.fetchedAt,
          date.timeIntervalSince(at) < Self.maxAge else { return nil }
    let left = arrivals.filter { $0.arrival > date.timeIntervalSince1970 - 30 }
    // A full answer that has run out says nothing about the vehicles after it
    return left.isEmpty && arrivals.count >= API.limit ? nil : left
  }

  /// When the oldest row was received
  var updated: Date? { rows.compactMap(\.fetchedAt).min() }
}

struct Provider: AppIntentTimelineProvider {
  // WidgetKit allows about 40-70 reloads a day and spaces them out itself
  static let reload: TimeInterval = 15 * 60
  static let retry: TimeInterval = 5 * 60

  func placeholder(in context: Context) -> ArrivalsEntry { .sample }

  func snapshot(for intent: ChooseFavouriteIntent, in context: Context) async -> ArrivalsEntry {
    // The widget gallery, before anything is starred
    if context.isPreview && (Store.state()?.favourites ?? []).isEmpty { return .sample }
    let (rows, _) = await load(intent, count: count(context.family))
    return ArrivalsEntry(date: Date(), rows: rows)
  }

  func timeline(for intent: ChooseFavouriteIntent, in context: Context) async -> Timeline<ArrivalsEntry> {
    let (rows, complete) = await load(intent, count: count(context.family))
    let now = Date()
    // The app reloads the widget when a favourite is added
    if rows.isEmpty { return Timeline(entries: [ArrivalsEntry(date: now, rows: [])], policy: .never) }
    // One entry a minute counts down without a reload. The last is past maxAge, so
    // if the reload is late the widget stops showing times.
    let entries = (0...60).map { ArrivalsEntry(date: now.addingTimeInterval(Double($0) * 60), rows: rows) }
    return Timeline(entries: entries, policy: .after(now.addingTimeInterval(complete ? Self.reload : Self.retry)))
  }

  private func count(_ family: WidgetFamily) -> Int { family == .systemSmall ? 1 : 3 }

  /// Rows to show, and whether every one was just received
  private func load(_ intent: ChooseFavouriteIntent, count: Int) async -> ([Row], Bool) {
    guard let state = Store.state() else { return ([], true) }
    let shown = SmartOrder.order(state, now: Date().timeIntervalSince1970, first: intent.favourite?.id)
      .prefix(count)
    let received = await withTaskGroup(of: (String, Fetched?).self) { group in
      for f in shown {
        group.addTask { (f.key, try? await API.arrivals(for: f, apiUrl: state.apiUrl)) }
      }
      var all: [String: Fetched] = [:]
      for await (key, fetched) in group { all[key] = fetched }
      return all
    }
    // Keep the last good copy of every favourite still saved
    let saved = Set(state.favourites.map(\.key))
    let known = Store.lastFetched().filter { saved.contains($0.key) }.merging(received) { $1 }
    Store.saveFetched(known)
    let rows = shown.map { Row(favourite: $0, arrivals: known[$0.key]?.arrivals, fetchedAt: known[$0.key]?.at) }
    return (rows, received.count == shown.count)
  }
}

extension ArrivalsEntry {
  /// Shown in the widget gallery
  static var sample: ArrivalsEntry {
    let now = Date()
    func row(_ name: String, _ headsign: String, _ stop: String, _ mode: String, _ color: String, _ minutes: [Double]) -> Row {
      let favourite = Favourite(
        stop_id: name, stop_name: stop, route_id: name, short_name: name, direction_id: 0,
        headsign: headsign, mode: mode, color: color)
      let arrivals = minutes.map { Arrival(arrival: now.timeIntervalSince1970 + $0 * 60, source: "live") }
      return Row(favourite: favourite, arrivals: arrivals, fetchedAt: now)
    }
    return ArrivalsEntry(date: now, rows: [
      row("510", "South - 510 Spadina towards Union Station", "Spadina Ave at Queen St West", "streetcar", "DA291C", [3, 9, 16]),
      row("1", "Yonge-University Line towards Finch Station", "Union", "subway", "F8C300", [2, 5, 9]),
      row("29", "North - 29 Dufferin towards Wilson Station", "Dufferin St at King St West", "bus", "", [6, 14, 21]),
    ])
  }
}
