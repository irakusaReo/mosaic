"""Capture small, trimmed API responses for the Vitest screen tests (synthetic data only).

Run with the API on :8000:  python3 scripts/fixtures.py
"""
import json, urllib.request
from pathlib import Path

BASE = "http://localhost:8000/api/v1"
OUT = Path(__file__).resolve().parents[1] / "src/test/fixtures.json"

def get(p):
    with urllib.request.urlopen(BASE + p) as r:
        return json.load(r)

def post(p, body):
    req = urllib.request.Request(BASE + p, data=json.dumps(body).encode(), headers={"content-type": "application/json"})
    with urllib.request.urlopen(req) as r:
        return json.load(r)

def page(dataset, n):
    r = get(f"/releases?dataset={dataset}&page=1")
    items = r["items"][-n:] if r["total"] <= r["page_size"] else get(f"/releases?dataset={dataset}&page={-(-r['total'] // r['page_size'])}")["items"][-n:]
    return {**r, "items": items, "total": len(items), "page": 1}

prs = page("presence_weekly", 3)
odm = page("od_monthly", 2)
wk = prs["items"][-1]["period_start"]
pres = get(f"/presence?week={wk}"); pres["rows"] = pres["rows"][:12]
pres_prev = get(f"/presence?week={prs['items'][-2]['period_start']}"); pres_prev["rows"] = pres_prev["rows"][:12]
net = get(f"/network?week={wk}"); net["rows"] = net["rows"][:12]
od = get(f"/od?month={odm['items'][-1]['period_start'][:7]}")
od["top"] = od["top"][:6]
k = 6
od["matrix"] = {"codes": od["matrix"]["codes"][:k], "names": od["matrix"]["names"][:k], "values": [row[:k] for row in od["matrix"]["values"][:k]]}
od_detail = get(f"/releases/{od['release_id']}"); od_detail["preview"] = od_detail["preview"][:5]
all_rel = get("/releases?page=1"); all_rel["items"] = all_rel["items"][:6]
audit = get("/privacy/audit?limit=20&offset=0"); audit["items"] = audit["items"][:5]
mp = get("/mpesa?preview=true")
counties = sorted({r["county_code"] for r in mp["rows"]})[:2]
mp["rows"] = [r for r in mp["rows"] if r["county_code"] in counties][-24:]
series = get(f"/presence/series?unit_id={pres['rows'][0]['unit_id']}")
series["points"] = series["points"][-20:]
alerts = get("/ai/alerts"); alerts["alerts"] = alerts["alerts"][-3:]; alerts["meta"]["release_ids"] = alerts["meta"]["release_ids"][-5:]
card = get("/ai/forecast-scorecard"); card["counties"] = card["counties"][:3]
twin_counties = get("/twin/counties")
twin_county = get("/twin/23")
bt = get("/twin/backtest"); bt["units"] = bt["units"][:4]
# 07 golden path: Turkana, three sites, both conditions (pins inside the county)
PINS = [{"lat": 4.17, "lon": 35.358}, {"lat": 3.166, "lon": 35.18}, {"lat": 2.066, "lon": 35.788}]
fac = {c: post("/twin/23/scenario", {"type": "facility_placement", "params": {"points": PINS, "radius_km": 25, "condition": c}}) for c in ("normal", "drought")}
fixtures = {
    "releases:presence_weekly": prs, "releases:od_monthly": odm, "releases:all": all_rel,
    "presence:current": pres, "presence:previous": pres_prev, "network": net, "od": od, "release:od": od_detail,
    "budget": get("/privacy/budget"), "audit": audit, "verify": {"ok": True, "checked": 332, "first_bad_seq": None},
    "facts": get("/meta/facts"), "report": get("/report/national"), "mpesa": mp,
    "series": series, "alerts": alerts, "scorecard": card,
    "twin:counties": twin_counties, "twin:county": twin_county, "twin:backtest": bt,
    "twin:facility:normal": fac["normal"], "twin:facility:drought": fac["drought"],
}
OUT.write_text(json.dumps(fixtures, indent=1) + "\n")
print(OUT, OUT.stat().st_size, "bytes")
