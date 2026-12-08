"""Draw the maps for a location: python3 _scripts/map.py "Taipei, Taiwan" 25.041 121.544 [zoom]

zoom is how far out to draw: 1 is about 4.7 km across, 2 is twice as wide. Default 1.
Writes, from OpenStreetMap, centered on the lat/lon you give:
  img/maps/<slug>.svg        grey streets (landing banner, empty project cards)
  img/maps/<slug>-metro.svg  metro lines in their colors, drawn in on load, with moving trains (landing banner)
"""
import json, math, re, sys, urllib.parse, urllib.request

name, lat, lon = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
zoom = float(sys.argv[4]) if len(sys.argv) > 4 else 1
slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
S, N, W, E = lat - 0.012 * zoom, lat + 0.012 * zoom, lon - 0.0235 * zoom, lon + 0.0235 * zoom
BBOX = f"({S},{W},{N},{E})"


def fetch(query):
    q = f"[out:json][timeout:120];{query};out geom;"
    for url in ("https://maps.mail.ru/osm/tools/overpass/api/interpreter",
                "https://overpass.private.coffee/api/interpreter",
                "https://overpass-api.de/api/interpreter"):
        try:
            req = urllib.request.Request(url, urllib.parse.urlencode({"data": q}).encode(),
                                         headers={"User-Agent": "static-site-map-render/1.0"})
            return json.load(urllib.request.urlopen(req, timeout=180))["elements"]
        except (OSError, ValueError) as e:  # busy server or empty reply: try the next one
            print(f"{url}: {e}")
    sys.exit("All map servers failed. Try again in a minute.")


k = math.cos(math.radians(lat))
w, h = 3200, 2000
s = min(w / ((E - W) * k), h / (N - S))
ox, oy = (w - (E - W) * k * s) / 2, (h - (N - S) * s) / 2


def xy(p):
    return (round(ox + (p["lon"] - W) * k * s), round(oy + (N - p["lat"]) * s))


def d(pts):
    return "M" + "L".join(f"{x} {y}" for x, y in pts)


def svg(body, fill=True):
    rect = f'<rect width="{w}" height="{h}" fill="#f6f6f6"/>' if fill else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" '
            f'preserveAspectRatio="xMidYMid slice">{rect}{body}</svg>')


# Streets: zoomed out, only the bigger roads, so the map stays light
roads = ["motorway", "trunk", "primary", "secondary"]
if zoom <= 2.5:
    roads += ["tertiary"]
if zoom <= 1.5:
    roads += ["unclassified", "residential", "living_street"]
streets = fetch(f'way["highway"~"^({"|".join(roads)})$"]' + BBOX)
size = {"motorway": 0, "trunk": 0, "primary": 0, "secondary": 1, "tertiary": 1}
paths = [[], [], []]
for way in streets:
    if way.get("geometry"):
        paths[size.get(way["tags"]["highway"], 2)].append(d(map(xy, way["geometry"])))
open(f"img/maps/{slug}.svg", "w").write(svg(
    '<g fill="none" stroke="#dcdcdc" stroke-linecap="round" stroke-linejoin="round">'
    + "".join(f'<path stroke-width="{sw}" d="{"".join(paths[i])}"/>' for i, sw in ((2, 3.5), (1, 7), (0, 14)))
    + "</g>"))
print(f"img/maps/{slug}.svg: {len(streets)} streets")


# Metro: one line per color, built by chaining each route's track ways end to end
def chain(ways):
    out = []
    for pts in ways:
        if out and out[-1][-1] == pts[0]:
            out[-1] += pts[1:]
        elif out and out[-1][-1] == pts[-1]:
            out[-1] += pts[::-1][1:]
        elif out and len(out[-1]) and out[-1][0] in (pts[0], pts[-1]):  # first way was backwards
            out[-1].reverse()
            out[-1] += (pts if out[-1][-1] == pts[0] else pts[::-1])[1:]
        else:
            out.append(list(pts))
    return out


def in_view(pts, pad=200):
    """Split a track into the runs that stay on the map, so trains don't spend their lap off screen."""
    runs, run = [], []
    for x, y in pts:
        if -pad <= x <= w + pad and -pad <= y <= h + pad:
            run.append((x, y))
        elif run:
            runs.append(run); run = []
    return runs + [run] if run else runs


def stops_on(track, nodes, near=80):
    """Where each station sits along the track: (fraction from 0 to 1, point, track direction)."""
    run = [0.0]
    for a, b in zip(track, track[1:]):
        run.append(run[-1] + math.dist(a, b))
    out = []
    for p in nodes:
        best = None
        for (a, b), r in zip(zip(track, track[1:]), run):
            seg = math.dist(a, b) or 1
            t = max(0, min(1, ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / seg ** 2))
            q = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
            if best is None or math.dist(p, q) < best[0]:
                best = (math.dist(p, q), (r + t * seg) / run[-1], q, ((b[0] - a[0]) / seg, (b[1] - a[1]) / seg))
        if best and best[0] < near and 0.02 < best[1] < 0.98:
            out.append(best[1:])
    out.sort()
    return [s for i, s in enumerate(out) if i == 0 or s[0] - out[i - 1][0] > 0.02], run[-1]


def smooth(pts, rounds=3):
    """Round off corners (Chaikin): each pass cuts every corner a quarter of the way in."""
    for _ in range(rounds):
        out = [pts[0]]
        for a, b in zip(pts, pts[1:]):
            out += [(0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]), (0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1])]
        pts = out + [pts[-1]]
    keep = [pts[0]]  # then drop points closer than a pixel apart, to keep the file small
    for p in pts[1:]:
        if math.dist(p, keep[-1]) > 6:
            keep.append(p)
    return [(round(x), round(y)) for x, y in keep]


SKIP = ["Circular", "Airport"]  # lines to leave out, by part of their name
def join(pieces, gap=400):
    """Join track pieces whose ends nearly meet (gaps in the OSM data), starting from the longest."""
    pieces = sorted(pieces, key=len, reverse=True)
    out = []
    while pieces:
        t = pieces.pop(0)
        while True:
            best = None
            for k, piece in enumerate(pieces):
                for q in (piece, piece[::-1]):
                    for at_end, dist in ((True, math.dist(t[-1], q[0])), (False, math.dist(q[-1], t[0]))):
                        if dist < gap and (best is None or dist < best[0]):
                            best = (dist, k, q, at_end)
            if not best:
                break
            _, k, q, at_end = best
            pieces.pop(k)
            t = t + q if at_end else q + t
        out.append(t)
    return out


def length_of(pts):
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))


NAMED = {"orange": "#f8b61c"}  # OSM sometimes stores a color name
best = {}  # color -> (joined track, station nodes), from the route with the longest track
for route in fetch('relation["route"~"^(subway|light_rail)$"]' + BBOX):
    if any(word in route["tags"].get("name:en", route["tags"].get("name", "")) for word in SKIP):
        continue
    color = route["tags"].get("colour", "#888888")
    color = NAMED.get(color.lower(), color)
    ways = [list(map(xy, m["geometry"])) for m in route.get("members", [])
            if m["type"] == "way" and m.get("role", "") == "" and m.get("geometry")]
    track = max(join(chain(ways)), key=length_of, default=None)  # both directions share the track: keep one
    if track and length_of(track) > length_of(best.get(color, ([],))[0]):
        best[color] = (track, [xy(m) for m in route.get("members", []) if m["type"] == "node" and "lat" in m])

# Each stretch of a line that's on the map is drawn and gets its own trains
tracks = []  # (color, track, stops, length)
for color, (track, nodes) in best.items():
    for run in in_view(track):
        run = smooth(run)
        if length_of(run) > 300:
            tracks.append((color, run, *stops_on(run, nodes)))
total = {c: sum(t[3] for t in tracks if t[0] == c) for c in best}

# Trains: two per line, half a trip apart, three cars each, stopping at stations
CAR, GAP = 80, 10   # car length and gap, map units
SLOW, FAST = 55, 130  # map units per second: the shortest line runs slowest, the longest fastest
DWELL = 2             # seconds at each station; 0 = no stops
STATIONS = "none"     # station look: dot, ring, tick, solid, or none


def schedule(stops, length, speed):
    """keyPoints/keyTimes for one trip: run between stations, wait DWELL at each."""
    pts, times, t = [0.0], [0.0], 0.0
    for f in [f for f, *_ in stops] + [1.0]:
        t += (f - pts[-1]) * length / speed
        pts.append(f); times.append(t)
        if DWELL and f < 1:
            t += DWELL
            pts.append(f); times.append(t)
    return pts, [x / t for x in times], t


body = ['<style>'
        '.line { stroke-dasharray: 1; stroke-dashoffset: 1; animation: draw 2.5s ease-out forwards; }'
        '@keyframes draw { to { stroke-dashoffset: 0; } }'
        '@media (prefers-reduced-motion: reduce) { .line { animation: none; stroke-dashoffset: 0; } .train { display: none; } }'
        '</style><g fill="none" stroke-width="12" stroke-linecap="round" stroke-linejoin="round" opacity=".6">']
for i, (color, track, stops, length) in enumerate(tracks):
    body.append(f'<path id="l{i}" class="line" pathLength="1" stroke="{color}" d="{d(track)}"/>')
body.append('</g>')
# Stations: one marker per place, so a transfer station isn't drawn once per line
places = []  # [x, y, colors, direction]
for color, _, stops, _ in tracks:
    for _, (x, y), dxy in stops:
        hit = next((p for p in places if math.dist(p[:2], (x, y)) < 60), None)
        if hit:
            hit[2].append(color)
        else:
            places.append([x, y, [color], dxy])
marks = []
for x, y, colors, (dx, dy) in places:
    transfer = len(colors) > 1
    if STATIONS == "dot":
        marks.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="16" fill="white" stroke="#9a9a9a" stroke-width="6"/>')
    elif STATIONS == "ring":
        marks.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{26 if transfer else 18}" fill="white" '
                     f'stroke="{"#555" if transfer else colors[0]}" stroke-width="8"/>')
    elif STATIONS == "tick":
        if transfer:
            marks.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="26" fill="white" stroke="#333" stroke-width="8"/>')
        else:  # short notch on one side of the line, like the London map
            marks.append(f'<path d="M{x:.0f} {y:.0f}l{-dy * 40:.0f} {dx * 40:.0f}" stroke="{colors[0]}" stroke-width="14" stroke-linecap="butt" opacity=".8"/>')
    elif STATIONS == "solid":
        marks.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{26 if transfer else 19}" fill="{"white" if transfer else colors[0]}" '
                     f'stroke="{"#333" if transfer else "white"}" stroke-width="{8 if transfer else 6}"/>')
body += marks

order = sorted(total, key=total.get)  # lines by length on the map
for i, (color, track, stops, length) in enumerate(tracks):
    rank = order.index(color) / max(1, len(order) - 1)
    pts, times, trip = schedule(stops if DWELL else [], length, SLOW + (FAST - SLOW) * rank)
    for j in range(2):
        for c in range(3):
            back = c * (CAR + GAP) / length  # cars behind the lead keep their distance, even when stopped
            kp = ";".join(f"{max(0, p - back):.4f}" for p in pts)
            body.append(f'<rect class="train" x="{-CAR / 2}" y="-14" width="{CAR}" height="28" rx="9" fill="{color}">'
                        f'<animateMotion dur="{trip:.1f}s" begin="{-trip / 2 * j:.1f}s" rotate="auto" repeatCount="indefinite" '
                        f'calcMode="linear" keyPoints="{kp}" keyTimes="{";".join(f"{x:.4f}" for x in times)}">'
                        f'<mpath href="#l{i}"/></animateMotion></rect>')
open(f"img/maps/{slug}-metro.svg", "w").write(svg("".join(body), fill=False))
print(f"img/maps/{slug}-metro.svg: {len(total)} lines in {len(tracks)} stretches, {len(places)} stations")
