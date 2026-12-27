"""Build a small local map from OpenStreetMap public vector data (ODbL)."""
import json, pathlib, urllib.request, urllib.parse
ROOT=pathlib.Path(__file__).resolve().parent
houses=json.loads((ROOT/"houses.json").read_text())["houses"]
points=[[55.896060,37.466143]]+[h["coords"] for h in houses if h.get("coords")]+[h["approxCoords"] for h in houses if h.get("approxCoords")]
south=min(p[0] for p in points)-.018;north=max(p[0] for p in points)+.018
west=min(p[1] for p in points)-.025;east=max(p[1] for p in points)+.025
assert north-south<.25 and east-west<.4,"Map area too large"
existing=ROOT/"map-data.json"
if existing.exists():
    prev=json.loads(existing.read_text(encoding="utf-8"));s,w,n,e=prev['bbox']
    if all(s+.008<=point[0]<=n-.008 and w+.012<=point[1]<=e-.012 for point in points):
        print('Cached map already covers shortlist');raise SystemExit(0)
bbox=",".join(map(str,(south,west,north,east)))
query=f'''[out:json][timeout:40];(
way["highway"~"^(motorway|trunk|primary|secondary|tertiary|residential|unclassified)$"]({bbox});
way["railway"="rail"]({bbox});
way["waterway"~"^(river|canal|stream)$"]({bbox});
way["natural"="water"]({bbox});
relation["natural"="water"]({bbox});
way["landuse"~"^(forest|grass|recreation_ground)$"]({bbox});
way["natural"="wood"]({bbox});
node["place"~"^(city|town|village|suburb)$"]({bbox});
);out tags geom({bbox});'''
req=urllib.request.Request("https://overpass-api.de/api/interpreter",data=urllib.parse.urlencode({"data":query}).encode(),headers={"User-Agent":"HomesMap/1.0 (small family real-estate map; ODbL attribution shown)","Accept":"application/json"})
with urllib.request.urlopen(req,timeout=90) as res:raw=json.load(res)
features=[]
def line(geom):
    return [[round(p["lat"],5),round(p["lon"],5)] for p in geom if p and "lat" in p and "lon" in p]
for e in raw.get("elements",[]):
    t=e.get("tags",{})
    if e["type"]=="node":
        if t.get("name") and "lat" in e:features.append({"kind":"label","name":t["name"],"p":[round(e["lat"],5),round(e["lon"],5)]})
        continue
    kind="major" if t.get("highway") in ("motorway","trunk","primary","secondary") else "road" if t.get("highway") else "rail" if t.get("railway") else "waterline" if t.get("waterway") else "water" if t.get("natural")=="water" else "green"
    if e["type"]=="relation":
        for member in e.get("members",[]):
            pts=line(member.get("geometry",[]))
            if len(pts)>1: features.append({"kind":"waterline","p":pts})
    else:
        pts=line(e.get("geometry",[]))
        if len(pts)>1:
            if kind in ("water","green") and pts[0]!=pts[-1]:kind="waterline" if kind=="water" else "greenline"
            features.append({"kind":kind,"p":pts})
if len(features)<20:raise RuntimeError("Incomplete map data")
out={"attribution":"© OpenStreetMap contributors, ODbL","bbox":[south,west,north,east],"features":features}
(ROOT/"map-data.json").write_text(json.dumps(out,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
print(f"{len(features)} map features cached")
