import AppIntents
import SwiftUI
import WidgetKit

struct ArrivalsView: View {
  @Environment(\.widgetFamily) private var family
  let entry: ArrivalsEntry

  var body: some View {
    if entry.rows.isEmpty {
      EmptyFavourites()
    } else if family == .systemSmall {
      SmallView(entry: entry, row: entry.rows[0])
    } else {
      MediumView(entry: entry)
    }
  }
}

private struct EmptyFavourites: View {
  var body: some View {
    VStack(spacing: 6) {
      Image(systemName: "star").font(.system(size: 22)).foregroundStyle(.secondary)
      Text("Open WaitWise and star the routes you ride")
        .font(.system(size: 13))
        .multilineTextAlignment(.center)
        .foregroundStyle(.secondary)
    }
    .frame(maxWidth: .infinity, maxHeight: .infinity)
  }
}

struct SmallView: View {
  let entry: ArrivalsEntry
  let row: Row

  var body: some View {
    VStack(alignment: .leading, spacing: 0) {
      HStack {
        RouteChip(favourite: row.favourite)
        Spacer()
        RefreshButton()
      }
      Text(row.favourite.destination)
        .font(.system(size: 13, weight: .semibold))
        .lineLimit(1)
        .padding(.top, 6)
      Text(row.favourite.stop_name).font(.system(size: 11)).foregroundStyle(.secondary).lineLimit(1)
      Spacer(minLength: 2)
      Times(row: row, entry: entry, large: true)
      Updated(entry: entry).padding(.top, 2)
    }
    .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .leading)
    .widgetURL(row.favourite.url)
  }
}

struct MediumView: View {
  let entry: ArrivalsEntry

  var body: some View {
    VStack(alignment: .leading, spacing: 6) {
      ForEach(entry.rows, id: \.favourite.key) { row in
        if let url = row.favourite.url {
          Link(destination: url) { RowView(entry: entry, row: row) }
        }
      }
      Spacer(minLength: 0)
      HStack {
        Updated(entry: entry)
        Spacer()
        RefreshButton()
      }
    }
    .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
  }
}

private struct RowView: View {
  let entry: ArrivalsEntry
  let row: Row

  var body: some View {
    HStack(spacing: 8) {
      RouteChip(favourite: row.favourite)
      VStack(alignment: .leading, spacing: 0) {
        Text(row.favourite.destination).font(.system(size: 13, weight: .semibold))
        Text(row.favourite.stop_name).font(.system(size: 11)).foregroundStyle(.secondary)
      }
      .lineLimit(1)
      Spacer(minLength: 4)
      Times(row: row, entry: entry, large: false).layoutPriority(1)
    }
  }
}

/// "3 min" and the ones after it. Times from the timetable, not a live vehicle, are grey.
private struct Times: View {
  let row: Row
  let entry: ArrivalsEntry
  let large: Bool

  private func minutes(_ a: Arrival) -> Int {
    max(0, Int(((a.arrival - entry.date.timeIntervalSince1970) / 60).rounded()))
  }

  var body: some View {
    let arrivals = entry.upcoming(row)
    if let arrivals, let first = arrivals.first {
      let next = arrivals.dropFirst().prefix(2).map { String(minutes($0)) }.joined(separator: ", ")
      VStack(alignment: large ? .leading : .trailing, spacing: 0) {
        Text(minutes(first) == 0 ? "Due" : "\(minutes(first)) min")
          .font(.system(size: large ? 28 : 15, weight: .bold).monospacedDigit())
          .foregroundStyle(first.source == "live" ? .primary : .secondary)
        if !next.isEmpty {
          Text("then \(next)").font(.system(size: large ? 13 : 11).monospacedDigit()).foregroundStyle(.secondary)
        }
      }
      .lineLimit(1)
    } else {
      Text(arrivals != nil ? "None soon" : row.fetchedAt == nil ? "Not available" : "Out of date")
        .font(.system(size: large ? 15 : 12))
        .foregroundStyle(.secondary)
        .lineLimit(1)
    }
  }
}

private struct Updated: View {
  let entry: ArrivalsEntry

  var body: some View {
    if let updated = entry.updated {
      // Orange when the countdown runs on older predictions
      let old = entry.date.timeIntervalSince(updated) > 20 * 60
      Text("Updated \(updated, format: .dateTime.hour().minute())")
        .font(.system(size: 10))
        .foregroundStyle(old ? AnyShapeStyle(.orange) : AnyShapeStyle(.secondary))
        .lineLimit(1)
    }
  }
}

private struct RefreshButton: View {
  var body: some View {
    Button(intent: RefreshIntent()) {
      // Larger to tap than it looks: a near miss would open the app
      Image(systemName: "arrow.clockwise").font(.system(size: 12, weight: .semibold))
        .frame(width: 44, height: 40)
        .contentShape(Rectangle())
    }
    .buttonStyle(.plain)
    .padding(.horizontal, -15)
    .padding(.vertical, -12)
    .foregroundStyle(.secondary)
    .accessibilityLabel("Refresh")
  }
}

/// Route number on the route's colour, as in src/components/route-chip.tsx
private struct RouteChip: View {
  let favourite: Favourite

  private var hex: String {
    if !favourite.color.isEmpty { return favourite.color.uppercased() }
    switch favourite.mode {
    case "subway": return "F2C200"
    case "streetcar": return "DA291C"
    case "bus": return "2B6CB0"
    default: return "555B63"
    }
  }

  private var background: Color {
    let value = Int(hex, radix: 16) ?? 0x555B63
    return Color(
      red: Double(value >> 16 & 0xFF) / 255, green: Double(value >> 8 & 0xFF) / 255, blue: Double(value & 0xFF) / 255)
  }

  var body: some View {
    Text(favourite.short_name)
      .font(.system(size: 13, weight: .bold).monospacedDigit())
      .foregroundStyle(favourite.mode == "subway" && hex != "008000" ? .black : .white)
      .padding(.horizontal, 5)
      .padding(.vertical, 2)
      .frame(minWidth: 36)
      .background(background, in: RoundedRectangle(cornerRadius: 4))
  }
}
