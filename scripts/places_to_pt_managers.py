#!/usr/bin/env python3
"""Find Portugal holiday-rental / villa managers on Google Maps, add them as Owner Engine demos,
and rebuild the WhatsApp queue.

    export GOOGLE_MAPS_API_KEY=...                       # Places API (New), billed project
    python3 scripts/places_to_pt_managers.py --dry-run   # search + filter, print who qualifies
    python3 scripts/places_to_pt_managers.py             # add leads, build demos, rebuild queue
    git add pt_leads.json scripts/pt_al_samples.json scripts/pt_al_counts.json demos && git commit -m "More PT demos" && git push

Kept: operational, a Portuguese or UK mobile on the listing (WhatsApp-able), not an estate agency,
hotel or cleaning firm, and not already in pt_leads.json. Numbers go to out/pt_contacts.json
(git-ignored), never into the repo. Google responses are cached in cache/places-pt/; --max-requests caps a run.
Register numbers (licensed villas, new registrations) come live from Portugal's open AL register.
"""
import argparse, json, os, re, subprocess, sys, time, unicodedata, urllib.error, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "cache" / "places-pt"
API = "https://places.googleapis.com/v1/places:searchText"
RNAL = "https://geo.turismodeportugal.pt/server/rest/services/TDP/OpenData_AL/MapServer/6/query"
FIELDS = ",".join("places." + f for f in ["id", "displayName", "formattedAddress", "addressComponents",
                                           "internationalPhoneNumber", "websiteUri", "businessStatus", "types"])
TOWNS = ["Albufeira", "Vilamoura", "Quarteira", "Almancil", "Loulé", "Carvoeiro", "Lagoa Algarve", "Ferragudo",
         "Portimão", "Alvor", "Lagos", "Praia da Luz", "Sagres", "Aljezur", "Silves", "Armação de Pêra", "Tavira",
         "Cabanas de Tavira", "Faro", "Olhão", "São Brás de Alportel", "Castro Marim", "Monte Gordo",
         "Lisboa", "Cascais", "Sintra", "Ericeira", "Setúbal", "Comporta", "Óbidos", "Nazaré", "Peniche",
         "Porto", "Vila Nova de Gaia", "Braga", "Aveiro", "Coimbra", "Viana do Castelo", "Funchal", "Calheta Madeira",
         "Ponta Delgada"]
QUERIES = ["holiday rental management {t}", "villa management {t}", "gestão de alojamento local {t}",
           "property management {t} Portugal"]
SKIP = re.compile(r"imobili|real estate|realty|remax|re/max|century 21|era |keller|hotel|hostel|resort|"
                  r"limpeza|cleaning|lavandaria|laundry|condom|advogad|contabil|seguros|rent a car", re.I)
ALG = {"Albufeira", "Loulé", "Lagoa", "Portimão", "Lagos", "Tavira", "Faro", "Olhão", "Silves", "Vila do Bispo",
       "Aljezur", "Monchique", "São Brás de Alportel", "Castro Marim", "Vila Real de Santo António"}


class Budget:
    def __init__(self, n): self.n, self.used = n, 0

    def spend(self, what):
        if self.used >= self.n:
            raise SystemExit(f"Stopped at --max-requests {self.n} ({what}). Re-run to continue from cache.")
        self.used += 1


def slugify(t):
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", t)).strip("-")[:50]


def search(q, key, budget, pages=2):
    out, token = [], None
    for page in range(pages):
        cf = CACHE / f"{slugify(q)}-p{page + 1}.json"
        if cf.exists():
            data = json.loads(cf.read_text())
        else:
            if not key:
                break
            body = {"textQuery": q, "pageSize": 20, "regionCode": "PT", "languageCode": "en"}
            if token:
                body["pageToken"] = token
                time.sleep(2)
            budget.spend(q)
            req = urllib.request.Request(API, json.dumps(body).encode(), method="POST", headers={
                "Content-Type": "application/json", "X-Goog-Api-Key": key, "X-Goog-FieldMask": FIELDS + ",nextPageToken"})
            try:
                data = json.loads(urllib.request.urlopen(req, timeout=40).read())
            except urllib.error.HTTPError as e:
                raise SystemExit(f"Google API error {e.code}: {e.read().decode('utf-8', 'replace')[:300]}")
            CACHE.mkdir(parents=True, exist_ok=True)
            cf.write_text(json.dumps(data, indent=1))
        out += data.get("places", [])
        token = data.get("nextPageToken")
        if not token:
            break
    return out


def mobile(phone):
    d = re.sub(r"\D", "", phone or "")
    if (d.startswith("3519") and len(d) == 12 and d[4] in "1236") or (d.startswith("447") and len(d) == 12):
        return d
    return None


def rnal(params):
    u = RNAL + "?" + urllib.parse.urlencode({**params, "f": "json"})
    try:
        return json.loads(urllib.request.urlopen(u, timeout=60).read())
    except Exception:
        return {}


def concelho_of(p):
    for c in p.get("addressComponents", []):
        if "administrative_area_level_2" in c.get("types", []):
            return c.get("longText")
    return None


def town_of(p):
    for t in ("locality", "postal_town", "administrative_area_level_3"):
        for c in p.get("addressComponents", []):
            if t in c.get("types", []):
                return c.get("longText")
    return None


def ensure_register(conc, counts, samples):
    """Fill register totals, last-12-month registrations and the latest rows for a municipality."""
    if conc in counts["total"] and conc in samples:
        return
    stats = json.dumps([{"statisticType": "count", "onStatisticField": "OBJECTID", "outStatisticFieldName": "n"}])
    since = time.strftime("%Y-%m-01", time.gmtime(time.time() - 365 * 86400))
    for key, where in (("total", f"Concelho='{conc}'"), ("new_12m", f"Concelho='{conc}' AND DataRegisto >= DATE '{since}'")):
        r = rnal({"where": where, "groupByFieldsForStatistics": "Modalidade", "outStatistics": stats})
        counts[key][conc] = {f["attributes"]["Modalidade"]: f["attributes"]["n"] for f in r.get("features", [])} or None
    samples[conc] = {}
    for mod in ("Moradia", "Apartamento"):
        r = rnal({"where": f"Concelho='{conc}' AND Modalidade='{mod}'", "outFields": "Denominacao,Freguesia,NrUtentes,DataRegisto",
                  "orderByFields": "DataRegisto DESC", "resultRecordCount": 6, "returnGeometry": "false"})
        samples[conc][mod] = [f["attributes"] for f in r.get("features", [])]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--max-requests", type=int, default=400)
    ap.add_argument("--limit", type=int, default=400, help="max new leads to add this run")
    a = ap.parse_args()
    key = os.environ.get("GOOGLE_MAPS_API_KEY", "")
    if not key and not CACHE.exists():
        raise SystemExit("Set GOOGLE_MAPS_API_KEY (Places API New) first.")
    budget = Budget(a.max_requests)

    leads = json.loads((ROOT / "pt_leads.json").read_text())
    cpath = ROOT / "out" / "pt_contacts.json"
    contacts = json.loads(cpath.read_text()) if cpath.exists() else {}
    counts = json.loads((ROOT / "scripts" / "pt_al_counts.json").read_text())
    samples = json.loads((ROOT / "scripts" / "pt_al_samples.json").read_text())
    have_dom = {l["domain"] for l in leads}
    have_num = {c["whatsapp"] for c in contacts.values()}
    slugs = {l["slug"] for l in leads}

    found = {}
    for t in TOWNS:
        for q in QUERIES:
            for p in search(q.format(t=t), key, budget):
                found.setdefault(p["id"], p)
    print(f"{len(found)} places found, {budget.used} Google requests this run")

    new = []
    for p in found.values():
        name = (p.get("displayName") or {}).get("text", "")
        num = mobile(p.get("internationalPhoneNumber"))
        site = p.get("websiteUri") or ""
        dom = re.sub(r"^https?://(www\.)?", "", site).split("/")[0].lower()
        if p.get("businessStatus") != "OPERATIONAL" or not num or SKIP.search(name) or num in have_num:
            continue
        if dom and (dom in have_dom or any(x in dom for x in ("facebook.", "instagram.", "airbnb.", "booking."))):
            continue
        conc = concelho_of(p)
        if conc and conc.lower().startswith("lisbo"): conc = "Lisboa"
        town = town_of(p) or conc or "Portugal"
        region = ("Algarve" if conc in ALG else "Lisbon area" if conc in ("Lisboa", "Cascais", "Sintra", "Mafra")
                  else "Porto & North" if conc in ("Porto", "Vila Nova de Gaia", "Braga", "Viana do Castelo")
                  else "Madeira" if "Madeira" in p.get("formattedAddress", "") else "Azores" if "Açores" in p.get("formattedAddress", "") else "Portugal")
        new.append({"name": name, "num": num, "dom": dom or f"maps.google.com/?cid={p['id']}", "conc": conc, "town": town,
                    "region": region, "lang": "en" if re.search(r"[A-Za-z]+ (villas|rentals|holidays|homes|management|stays)\b", name, re.I) else "pt"})
        have_num.add(num)
    new.sort(key=lambda x: (x["region"] != "Algarve", x["name"]))
    new = new[: a.limit]
    print(f"{len(new)} new managers qualify")
    for n in new[:40]:
        print(f"  {n['name'][:40]:40} {n['town'][:18]:18} +{n['num']} {n['lang']}")
    if a.dry_run:
        return

    for n in new:
        if n["conc"]:
            ensure_register(n["conc"], counts, samples)
        tot = (counts["total"].get(n["conc"]) or {}) if n["conc"] else {}
        fresh = (counts["new_12m"].get(n["conc"]) or {}) if n["conc"] else {}
        slug = "pt-" + slugify(n["name"])
        i = 2
        while slug in slugs:
            slug, i = f"pt-{slugify(n['name'])}-{i}", i + 1
        slugs.add(slug)
        villas, apts = tot.get("Moradia"), tot.get("Apartamento")
        leads.append({"slug": slug, "business": n["name"], "domain": n["dom"], "city": n["town"], "concelho": n["conc"],
                      "region": n["region"], "lang": n["lang"],
                      "focus": "villas" if n["region"] == "Algarve" or (villas and apts and villas > apts * 0.3) else "apartments",
                      "villas": villas, "apartments": apts,
                      "new_villas_12m": fresh.get("Moradia"), "new_apts_12m": fresh.get("Apartamento")})
        contacts[slug] = {"whatsapp": n["num"], "wa_source": "mobile on Google Maps"}

    (ROOT / "pt_leads.json").write_text(json.dumps(leads, ensure_ascii=False, indent=1))
    cpath.parent.mkdir(exist_ok=True)
    cpath.write_text(json.dumps(contacts, indent=1))
    (ROOT / "scripts" / "pt_al_counts.json").write_text(json.dumps(counts, ensure_ascii=False))
    (ROOT / "scripts" / "pt_al_samples.json").write_text(json.dumps(samples, ensure_ascii=False))
    subprocess.run([sys.executable, str(ROOT / "build_pt.py")], check=True)
    subprocess.run([sys.executable, str(ROOT / "scripts" / "pt_queue.py")], check=True)


if __name__ == "__main__":
    main()
