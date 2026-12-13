# tests/test_alerts.py

"""Tests for service alerts (src/transit/alerts.py)."""

from google.transit import gtfs_realtime_pb2 as rt

from src.transit.alerts import Alerts

NOW = 1_800_000_000


def alert_feed(*alerts):
    """alerts: dicts with id, effect, title, and optional routes, stops, pairs,
    periods [(start, end)], description, url, everywhere."""
    message = rt.FeedMessage()
    message.header.gtfs_realtime_version = "2.0"
    for spec in alerts:
        alert = message.entity.add(id=spec["id"]).alert
        alert.effect = rt.Alert.Effect.Value(spec["effect"])
        alert.header_text.translation.add(text=spec["title"], language="en")
        if "description" in spec:
            alert.description_text.translation.add(text=spec["description"], language="en")
        if "url" in spec:
            alert.url.translation.add(text=spec["url"], language="en")
        for start, end in spec.get("periods", []):
            period = alert.active_period.add()
            if start:
                period.start = start
            if end:
                period.end = end
        for route in spec.get("routes", []):
            alert.informed_entity.add(route_id=route)
        for stop in spec.get("stops", []):
            alert.informed_entity.add(stop_id=stop)
        for route, stop in spec.get("pairs", []):
            alert.informed_entity.add(route_id=route, stop_id=stop)
        if spec.get("everywhere"):
            alert.informed_entity.add(agency_id="1")
    return message


CLOSURE = {"id": "a1", "effect": "NO_SERVICE", "pairs": [("2", "13732"), ("2", "14947")],
           "title": "Line 2: No service between Warden and Kennedy.",
           "periods": [(NOW - 3600, NOW + 3600)]}
DIVERSION = {"id": "a2", "effect": "MODIFIED_SERVICE", "routes": ["504", "304", "53"],
             "title": "– Temporary route change due to construction",
             "description": "504 King streetcars will divert.\n \nStops not served: King St.",
             "url": "https://example.com/504"}
ESCALATOR = {"id": "a3", "effect": "ACCESSIBILITY_ISSUE", "stops": ["101", "102"],
             "title": "Bloor-Yonge: Escalator out of service."}
TONIGHT = {"id": "a4", "effect": "REDUCED_SERVICE", "routes": ["1"],
           "title": "Line 1: Limited service tonight.", "periods": [(NOW + 7200, NOW + 9000)]}
SURVEY = {"id": "a5", "effect": "NO_EFFECT", "routes": ["5"], "title": "Tell us about Line 5."}


def ids(alerts):
    return [a["id"] for a in alerts]


def test_only_alerts_active_now():
    alerts = Alerts(alert_feed(CLOSURE, DIVERSION, ESCALATOR, TONIGHT, SURVEY))
    # Most serious first; the survey is skipped and tonight's closure waits
    assert ids(alerts.active(NOW)) == ["a1", "a2", "a3"]
    assert ids(alerts.active(NOW + 8000)) == ["a4", "a2", "a3"]


def test_alert_details_are_tidied():
    [diversion] = Alerts(alert_feed(DIVERSION)).active(NOW)
    assert diversion["title"] == "Temporary route change due to construction"
    assert diversion["description"] == "504 King streetcars will divert.\n\nStops not served: King St."
    assert diversion["routes"] == ["53", "304", "504"]
    assert (diversion["level"], diversion["effect"]) == ("warning", "modified_service")
    assert diversion["url"] == "https://example.com/504"
    assert (diversion["start"], diversion["end"]) == (None, None)
    [closure] = Alerts(alert_feed(CLOSURE)).active(NOW)
    assert (closure["level"], closure["end"], closure["description"]) == ("severe", NOW + 3600, None)


def test_route_alerts_cover_the_whole_route():
    alerts = Alerts(alert_feed(CLOSURE, DIVERSION, ESCALATOR))
    assert ids(alerts.for_route("2", NOW)) == ["a1"]
    assert ids(alerts.for_route("304", NOW)) == ["a2"]
    assert alerts.for_route("97", NOW) == []


def test_stop_alerts_stay_at_their_stop():
    alerts = Alerts(alert_feed(CLOSURE, DIVERSION, ESCALATOR))
    assert ids(alerts.for_stops({"100", "101", "102"}, NOW)) == ["a3"]
    # A stop named in a route alert does not make it a stop alert
    assert alerts.for_stops({"13732"}, NOW) == []
    assert ids(alerts.at_stop({"100", "101"}, "2", NOW)) == ["a1", "a3"]
    assert ids(alerts.at_stop({"200"}, None, NOW)) == []


def test_network_wide_alerts_show_everywhere():
    everywhere = {"id": "a6", "effect": "SIGNIFICANT_DELAYS", "everywhere": True,
                  "title": "Delays on all routes."}
    alerts = Alerts(alert_feed(everywhere))
    assert ids(alerts.for_stops({"300"}, NOW)) == ["a6"]


def test_no_feed_yet():
    assert Alerts().active(NOW) == []
