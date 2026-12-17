import json, sys, urllib.request, urllib.parse, os
BASE = "https://services1.arcgis.com/cTNi34MxOdcfum3A/arcgis/rest/services/"
LAYERS = ["mcdowell_R1_R6", "database_mcdowell_ABS", "mcdowell_census_tracts"] + \
         [f"assigned_stops_ct{t}" for t in (9536, 9538, 9539, 9540, 9542)]
out = sys.argv[1]
def get(url, **p):
    q = urllib.parse.urlencode(p)
    with urllib.request.urlopen(url + "?" + q, timeout=120) as r:
        return json.load(r)
for name in LAYERS:
    u = BASE + name + "/FeatureServer/0"
    meta = get(u, f="json")
    if "error" in meta:
        print(name, "ERROR", meta["error"]); continue
    maxrc = meta.get("maxRecordCount", 1000)
    feats, off = [], 0
    while True:
        d = get(u + "/query", where="1=1", outFields="*", outSR=4326, f="geojson",
                resultOffset=off, resultRecordCount=maxrc)
        fs = d.get("features", [])
        feats += fs
        if len(fs) < maxrc and not d.get("properties", {}).get("exceededTransferLimit"):
            break
        off += len(fs)
        if not fs: break
    json.dump({"type": "FeatureCollection", "features": feats}, open(os.path.join(out, name + ".geojson"), "w"))
    print(name, len(feats), "fields:", [f["name"] for f in meta.get("fields", [])])
