import Foundation

// What the app shares with the widget (written by src/lib/widget.ios.ts) and
// what the API returns. Names match src/hooks/use-favourites.tsx and src/lib/api.ts.

struct Favourite: Codable, Hashable {
  let stop_id: String
  let stop_name: String
  let route_id: String
  let short_name: String
  let direction_id: Int
  let headsign: String
  let mode: String
  let color: String

  /// Same as favouriteKey() in the app
  var key: String { "\(stop_id)|\(route_id)|\(direction_id)" }

  /// "Union Station" from "South - 510 Spadina towards Union Station"
  var destination: String {
    guard let towards = headsign.range(of: " towards ") else { return headsign }
    return String(headsign[towards.upperBound...])
  }

  /// Opens this route's map in the app
  var url: URL? {
    var parts = URLComponents()
    parts.scheme = "waitwise"
    parts.host = "route"
    parts.path = "/\(route_id)"
    parts.queryItems = [
      URLQueryItem(name: "direction", value: String(direction_id)),
      URLQueryItem(name: "stop", value: stop_id),
      URLQueryItem(name: "stop_name", value: stop_name),
      URLQueryItem(name: "short_name", value: short_name),
      URLQueryItem(name: "headsign", value: headsign),
      URLQueryItem(name: "mode", value: mode),
      URLQueryItem(name: "color", value: color),
      URLQueryItem(name: "from", value: "widget"),
    ]
    // URLComponents leaves "+" alone, but the app reads it as a space
    parts.percentEncodedQuery = parts.percentEncodedQuery?.replacingOccurrences(of: "+", with: "%2B")
    return parts.url
  }
}

/// One time a route was opened in the app
struct Open: Codable {
  let key: String
  let at: Double
}

struct SharedState: Codable {
  var apiUrl: String
  var favourites: [Favourite]
  var opens: [Open]
  var order: String // "now" or "saved"
}

struct Arrival: Codable, Hashable {
  let arrival: Double
  let source: String // "live" or "schedule"
}

/// The last arrivals received for a favourite, kept for when the server cannot be reached
struct Fetched: Codable {
  let at: Date
  let arrivals: [Arrival]
}

enum Store {
  static let defaults = UserDefaults(suiteName: "group.com.waitwise.app")

  static func state() -> SharedState? {
    guard let json = defaults?.string(forKey: "state") else { return nil }
    return try? JSONDecoder().decode(SharedState.self, from: Data(json.utf8))
  }

  static func lastFetched() -> [String: Fetched] {
    guard let data = defaults?.data(forKey: "fetched") else { return [:] }
    return (try? JSONDecoder().decode([String: Fetched].self, from: data)) ?? [:]
  }

  static func saveFetched(_ fetched: [String: Fetched]) {
    defaults?.set(try? JSONEncoder().encode(fetched), forKey: "fetched")
  }
}

enum API {
  static let limit = 10

  private struct Response: Decodable { let arrivals: [Arrival] }

  static func arrivals(for f: Favourite, apiUrl: String) async throws -> Fetched {
    guard var parts = URLComponents(string: apiUrl) else { throw URLError(.badURL) }
    parts.path += "/api/stops/\(f.stop_id)/arrivals"
    parts.queryItems = [
      URLQueryItem(name: "route", value: f.route_id),
      URLQueryItem(name: "direction", value: String(f.direction_id)),
      URLQueryItem(name: "limit", value: String(limit)),
    ]
    guard let url = parts.url else { throw URLError(.badURL) }
    let request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 10)
    let (data, response) = try await URLSession.shared.data(for: request)
    guard (response as? HTTPURLResponse)?.statusCode == 200 else { throw URLError(.badServerResponse) }
    return Fetched(at: Date(), arrivals: try JSONDecoder().decode(Response.self, from: data).arrivals)
  }
}
