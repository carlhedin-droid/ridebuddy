#!/usr/bin/env python3
"""Bygger ett litet tur-index ur SL:s statiska GTFS (Trafiklab GTFS Regional).

SL:s avgångs-API och GTFS-realtidsflödet med bussarnas GPS-positioner använder olika id:n.
Kopplingen görs via tidtabellen: för varje hållplats i området skrivs en fil med
"linje|HH:MM" (ordinarie avgångstid vid hållplatsen) -> GTFS trip_id + skylttext.

Körs dagligen av .github/workflows/trip-index.yml och publiceras på grenen "data":
  <YYYY-MM-DD>/<hållplats-slug>.json

Användning: build_trip_index.py sl.zip utkatalog
"""
import csv
import io
import json
import os
import re
import sys
import zipfile
from collections import defaultdict
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

# Ekerö kommun + Brommaplan. Hållplatser utanför rutan får ingen karta.
BBOX = (59.18, 17.30, 59.46, 17.97)   # syd, väst, nord, öst
TZ = ZoneInfo("Europe/Stockholm")
DAYS = 2                               # i dag och i morgon


def slug(name):
    s = re.sub(r"\(.*?\)", "", name or "").lower().strip()
    s = s.split(",")[0].strip()
    for a, b in (("å", "a"), ("ä", "a"), ("ö", "o"), ("é", "e"), ("ü", "u")):
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def rows(z, name):
    with z.open(name) as f:
        yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig", newline=""))


def main(zpath, out):
    z = zipfile.ZipFile(zpath)
    names = set(z.namelist())
    today = datetime.now(TZ).date()
    dates = [today + timedelta(days=i) for i in range(DAYS)]
    # Tider >= 24:00 hör till föregående trafikdygn.
    service_days = [today - timedelta(days=1)] + dates

    # Vilka service_id gäller vilka trafikdygn
    active = defaultdict(set)   # service_id -> {date}
    if "calendar.txt" in names:
        wd = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
        for r in rows(z, "calendar.txt"):
            a = datetime.strptime(r["start_date"], "%Y%m%d").date()
            b = datetime.strptime(r["end_date"], "%Y%m%d").date()
            for d in service_days:
                if a <= d <= b and r[wd[d.weekday()]] == "1":
                    active[r["service_id"]].add(d)
    if "calendar_dates.txt" in names:
        sd = {d.strftime("%Y%m%d"): d for d in service_days}
        for r in rows(z, "calendar_dates.txt"):
            d = sd.get(r["date"])
            if not d:
                continue
            if r["exception_type"] == "1":
                active[r["service_id"]].add(d)
            else:
                active[r["service_id"]].discard(d)

    # Hållplatser i området, grupperade på namn
    stops = {}
    for r in rows(z, "stops.txt"):
        try:
            lat, lon = float(r["stop_lat"]), float(r["stop_lon"])
        except (ValueError, KeyError):
            continue
        if BBOX[0] <= lat <= BBOX[2] and BBOX[1] <= lon <= BBOX[3]:
            stops[r["stop_id"]] = (slug(r["stop_name"]), r["stop_name"], lat, lon)
    print(f"{len(stops)} stop_id i området", file=sys.stderr)

    routes = {r["route_id"]: (r.get("route_short_name") or "").strip() for r in rows(z, "routes.txt")}
    trips = {}
    for r in rows(z, "trips.txt"):
        days = active.get(r["service_id"])
        if days:
            trips[r["trip_id"]] = (routes.get(r["route_id"], ""), (r.get("trip_headsign") or "").strip(), days)
    print(f"{len(trips)} turer aktuella dygn", file=sys.stderr)

    # slug -> {"n":..., "pts":[(lat,lon)], date -> {"linje|HH:MM": [[trip_id, skylt], ...]}}
    idx = {}
    want = set(dates)
    for r in rows(z, "stop_times.txt"):
        s = stops.get(r["stop_id"])
        if not s:
            continue
        t = trips.get(r["trip_id"])
        if not t:
            continue
        tm = r.get("departure_time") or r.get("arrival_time") or ""
        m = re.match(r"(\d+):(\d\d)", tm)
        if not m:
            continue
        h, mi = int(m.group(1)), int(m.group(2))
        line, head, days = t
        for sday in days:
            d = sday + timedelta(days=h // 24)
            if d not in want:
                continue
            e = idx.setdefault(s[0], {"n": s[1], "pts": set(), "d": defaultdict(dict)})
            e["pts"].add((round(s[2], 5), round(s[3], 5)))
            k = f"{line}|{h % 24:02d}:{mi:02d}"
            e["d"][d.isoformat()].setdefault(k, {})[r["trip_id"]] = head

    for sl, e in idx.items():
        pts = list(e["pts"])
        lat = round(sum(p[0] for p in pts) / len(pts), 5)
        lon = round(sum(p[1] for p in pts) / len(pts), 5)
        for d in dates:
            ds = d.isoformat()
            deps = e["d"].get(ds)
            if not deps:
                continue
            os.makedirs(os.path.join(out, ds), exist_ok=True)
            doc = {"n": e["n"], "lat": lat, "lon": lon,
                   "d": {k: [[tid, hs] for tid, hs in v.items()] for k, v in sorted(deps.items())}}
            with open(os.path.join(out, ds, sl + ".json"), "w", encoding="utf-8") as f:
                json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    with open(os.path.join(out, "index.json"), "w", encoding="utf-8") as f:
        json.dump({"built": datetime.now(TZ).isoformat(timespec="minutes"),
                   "dates": [d.isoformat() for d in dates], "stops": sorted(idx)}, f, ensure_ascii=False)
    print(f"{len(idx)} hållplatser skrivna", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
