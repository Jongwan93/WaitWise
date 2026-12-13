# src/transit/alerts.py

"""
Service alerts from the TTC alerts feed (/alerts/all): closures, diversions,
reduced service, and escalators or elevators out of service.

Each alert names what it is about in informed_entity rows:
    route_id only           the whole route
    route_id and stop_id    part of a route (e.g. Line 2 between Warden and Kennedy)
    stop_id only            a station or stop (most escalator and elevator alerts)

A route alert is shown on that route wherever it is, since a closure further
along the line still matters to someone boarding elsewhere. A stop-only alert
is shown at the station or stop it names, and on nothing else.

Only alerts active now are shown. The TTC also lists the same nightly closure
once per night ahead of time; those wait until their night comes.
"""

import re

from google.transit import gtfs_realtime_pb2 as rt

from src.transit.gtfs import route_sort_key

# How each effect is shown, most serious first
LEVELS = ("severe", "warning", "info", "access")
EFFECT_LEVEL = {
    "NO_SERVICE": "severe",
    "REDUCED_SERVICE": "warning",
    "SIGNIFICANT_DELAYS": "warning",
    "DETOUR": "warning",
    "MODIFIED_SERVICE": "warning",
    "STOP_MOVED": "warning",
    "ACCESSIBILITY_ISSUE": "access",
}
# Surveys and notices with no effect on service
SKIPPED_EFFECTS = {"NO_EFFECT"}


def _text(translated):
    """English text of a TranslatedString (else the first one), or None."""
    texts = list(translated.translation)
    if not texts:
        return None
    chosen = next((t for t in texts if t.language in ("en", "")), texts[0])
    return chosen.text.strip() or None


def _clean_title(text):
    # Route-change alerts leave the route name out: "– Temporary route change ..."
    return re.sub(r"^[\s–—-]+", "", text or "")


def _clean_description(text):
    if not text:
        return None
    # Paragraphs come as "\n \n"; keep one blank line between them
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text)]
    return "\n\n".join(p for p in paragraphs if p) or None


class Alert:
    def __init__(self, entity):
        alert = entity.alert
        self.periods = [(p.start or None, p.end or None) for p in alert.active_period]
        self.routes, self.stops_only, self.everywhere = set(), set(), False
        for informed in alert.informed_entity:
            if informed.route_id:
                self.routes.add(informed.route_id)
            elif informed.stop_id:
                self.stops_only.add(informed.stop_id)
            else:
                self.everywhere = True
        effect = rt.Alert.Effect.Name(alert.effect)
        self.effect = effect
        self.info = {
            "id": entity.id,
            "effect": effect.lower(),
            "cause": rt.Alert.Cause.Name(alert.cause).lower(),
            "level": EFFECT_LEVEL.get(effect, "info"),
            "title": _clean_title(_text(alert.header_text)),
            "description": _clean_description(_text(alert.description_text)),
            "url": _text(alert.url),
            "routes": sorted(self.routes, key=route_sort_key),
        }

    def period_now(self, now):
        """The active period that covers now as (start, end), or None."""
        if not self.periods:
            return (None, None)
        for start, end in self.periods:
            if (start is None or start <= now) and (end is None or now < end):
                return (start, end)
        return None

    def public(self, now):
        start, end = self.period_now(now)
        return self.info | {"start": start, "end": end}


def _sort_key(alert):
    return (LEVELS.index(alert["level"]), -(alert["start"] or 0), alert["id"])


class Alerts:
    """The alerts in one feed message, with lookups by route and by stop."""

    def __init__(self, feed=None):
        entities = feed.entity if feed is not None else []
        self.items = [Alert(e) for e in entities
                      if e.HasField("alert")
                      and rt.Alert.Effect.Name(e.alert.effect) not in SKIPPED_EFFECTS]

    def _active(self, now, keep):
        found = [a.public(now) for a in self.items if keep(a) and a.period_now(now)]
        return sorted(found, key=_sort_key)

    def active(self, now):
        return self._active(now, lambda a: True)

    def for_route(self, route_id, now):
        """Alerts about a route, anywhere along it."""
        return self._active(now, lambda a: route_id in a.routes)

    def for_stops(self, stop_ids, now):
        """Alerts about any of these stops alone (not about a route), and network-wide ones."""
        stop_ids = set(stop_ids)
        return self._active(now, lambda a: a.everywhere or a.stops_only & stop_ids)

    def at_stop(self, stop_ids, route_id, now):
        """Alerts for someone boarding route_id (if given) at these stops."""
        stop_ids = set(stop_ids)
        return self._active(now, lambda a: (route_id is not None and route_id in a.routes)
                            or a.everywhere or a.stops_only & stop_ids)

    def for_routes(self, route_ids, now):
        """{route_id: alerts} for several routes."""
        return {route_id: self.for_route(route_id, now) for route_id in set(route_ids)}
