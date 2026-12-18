"""
Builds app/static/data/munich_districts.geojson, the district shapes of the
3D price map, from OpenStreetMap boundary data:

    python scripts/build_district_shapes.py raw.json

raw.json is the answer of the Overpass API to this query (the 25 city
districts, "Stadtbezirke", of Munich):

    [out:json];
    area["name"="München"]["admin_level"="6"]->.m;
    rel(area.m)["boundary"="administrative"]["admin_level"="9"];
    out geom;

OpenStreetMap stores a boundary as many short lines (ways). The script joins
them into closed rings, simplifies the rings so the file stays small, and
links each city district to the district names used in the dataset. Map
data © OpenStreetMap contributors, available under the ODbL.
"""
import json
import os
import sys

OUTPUT = os.path.join(os.path.dirname(__file__), "..", "app", "static", "data",
                      "munich_districts.geojson")

# Official city district -> district name in the dataset. Two dataset
# districts cover two city districts each; city districts that are not in the
# dataset are drawn flat on the map.
DATASET_NAMES = {
    "Altstadt-Lehel": "Altstadt",
    "Maxvorstadt": "Maxvorstadt",
    "Schwabing-West": "Schwabing",
    "Schwabing-Freimann": "Schwabing",
    "Bogenhausen": "Bogenhausen",
    "Au-Haidhausen": "Haidhausen",
    "Neuhausen-Nymphenburg": "Neuhausen",
    "Sendling": "Sendling",
    "Obergiesing-Fasangarten": "Giesing",
    "Untergiesing-Harlaching": "Giesing",
    "Pasing-Obermenzing": "Pasing",
    "Moosach": "Moosach",
    "Trudering-Riem": "Trudering",
    "Ramersdorf-Perlach": "Perlach",
}

# About 15 m; small enough that the shapes still look right on the map
TOLERANCE = 0.00015


def join_ways(ways):
    """Joins open lines that share end points into closed rings."""
    lines = [list(way) for way in ways if len(way) > 1]
    rings = []
    while lines:
        ring = lines.pop()
        changed = True
        while ring[0] != ring[-1] and changed:
            changed = False
            for i, line in enumerate(lines):
                if line[0] == ring[-1]:
                    ring += line[1:]
                elif line[-1] == ring[-1]:
                    ring += line[-2::-1]
                elif line[-1] == ring[0]:
                    ring = line[:-1] + ring
                elif line[0] == ring[0]:
                    ring = line[:0:-1] + ring
                else:
                    continue
                lines.pop(i)
                changed = True
                break
        if ring[0] == ring[-1] and len(ring) >= 4:
            rings.append(ring)
    return rings


def distance_to_line(point, start, end):
    """Distance of a point from the line through start and end (in degrees)."""
    (x, y), (x1, y1), (x2, y2) = point, start, end
    dx, dy = x2 - x1, y2 - y1
    if dx == 0 and dy == 0:
        return ((x - x1) ** 2 + (y - y1) ** 2) ** 0.5
    return abs(dy * x - dx * y + x2 * y1 - y2 * x1) / (dx * dx + dy * dy) ** 0.5


def simplify(points, tolerance):
    """Douglas-Peucker: keeps only the points that change the shape visibly."""
    if len(points) < 3:
        return points
    index, furthest = 0, 0.0
    for i in range(1, len(points) - 1):
        d = distance_to_line(points[i], points[0], points[-1])
        if d > furthest:
            index, furthest = i, d
    if furthest <= tolerance:
        return [points[0], points[-1]]
    return simplify(points[:index + 1], tolerance)[:-1] + simplify(points[index:], tolerance)


def ring_area(ring):
    """Shoelace formula; used to keep the biggest ring as the outline."""
    return abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(ring, ring[1:]))) / 2


def build(raw):
    features = []
    for element in raw["elements"]:
        name = element["tags"]["name"]
        outer = [[(round(p["lon"], 5), round(p["lat"], 5)) for p in member["geometry"]]
                 for member in element["members"]
                 if member["type"] == "way" and member.get("role") == "outer"]
        rings = [simplify(r, TOLERANCE) for r in join_ways(outer)]
        rings = [r for r in rings if len(r) >= 4]
        if not rings:
            print("skipped, no closed outline:", name)
            continue
        polygons = [[[list(p) for p in r]] for r in sorted(rings, key=ring_area, reverse=True)]
        features.append({
            "type": "Feature",
            "properties": {"city_district": name, "district": DATASET_NAMES.get(name)},
            "geometry": {"type": "MultiPolygon", "coordinates": polygons},
        })
    return {"type": "FeatureCollection", "features": features}


def main():
    with open(sys.argv[1], encoding="utf-8") as file:
        shapes = build(json.load(file))
    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    with open(OUTPUT, "w", encoding="utf-8") as file:
        json.dump(shapes, file, ensure_ascii=False, separators=(",", ":"))
    linked = sum(1 for f in shapes["features"] if f["properties"]["district"])
    points = sum(len(r) for f in shapes["features"]
                 for polygon in f["geometry"]["coordinates"] for r in polygon)
    print(f"{len(shapes['features'])} city districts ({linked} linked to the dataset), "
          f"{points} points, saved to {os.path.normpath(OUTPUT)}")


if __name__ == "__main__":
    main()
