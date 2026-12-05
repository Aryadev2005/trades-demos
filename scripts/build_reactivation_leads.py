"""Turn merged Google Places results into reactivation_leads.json (one entry per business with a UK mobile)."""
import json, re, sys

SRCS = sys.argv[1:] or ["/home/claude/work/leads_raw.json", "/home/claude/work/new_raw.json"]
leads = [l for src in SRCS for l in json.load(open(src))]

TRADE_FIX = {
    "All-Round Property Repair & Maintenance": "roofer",
    "Stockport & Tameside Grounds maintenance": "landscaper",
    "Flawless Developments limited": "roofer",
}
NAME_FIX = {
    "Evolution Roofing (evo Roofing Limited)": "Evolution Roofing",
    "G.A.SLATER boiler and heating installations": "G.A. Slater Heating",
    "Mark The Roof in Kings Heath Birmingham UK": "Mark The Roof",
    "JRP Roofing Birmingham & Property Maintenance": "JRP Roofing",
    "Raven Roofing & Cladding.The Roofing Specialist": "Raven Roofing & Cladding",
    "Wirral Plumbing, Heating & Gas Services from A J Harrington": "Wirral Plumbing, Heating & Gas",
    "A&B Roofing specialists Manchester & Stockport": "A&B Roofing Specialists",
    "Merseyside Discount Heating (Gas and Plumbing)": "Merseyside Discount Heating",
    "Wirral Plumbers Electricians & Heating Engineers": "Wirral Plumbers",
    "Karl Fischer Garden Grounds & Tree Maintenance": "Karl Fischer Garden & Tree Maintenance",
    "Harrison E Jones Heating | Liverpool Boiler Installation": "Harrison E Jones Heating",
    "JS ROOFING LTD": "JS Roofing",
    "PIPE GUYS (BHAM ) LTD": "Pipe Guys",
    "Feel the heat ltd": "Feel The Heat",
    "Manchester Plumbing and Heating (Sale)": "Manchester Plumbing and Heating",
    "Ellis Plumbing & Heating Services Birmingham": "Ellis Plumbing & Heating",
    "Your Space Innovations Roofing & Building Services": "Your Space Innovations",
    "Aspire Landscapes Patios Driveways Contractors": "Aspire Landscapes",
    "TCB Garden and Grounds Maintenance Rochdale Oldham": "TCB Garden and Grounds Maintenance",
    "Stockport & Tameside Grounds maintenance": "Stockport & Tameside Grounds Maintenance",
    "All weather Roofing solutions Ltd": "All Weather Roofing Solutions",
    "Response - Boiler Repair": "Response Boiler Repair",
    "Cotton roofing services": "Cotton Roofing Services",
    "Woolton plumbing & heating": "Woolton Plumbing & Heating",
    "L&B plumbing & heating services Ltd": "L&B Plumbing & Heating",
    "Rapid heating & plumbing Ltd": "Rapid Heating & Plumbing",
    "RF landscape MCR limited": "RF Landscape MCR",
    "Fairway landscapes and groundwork ltd": "Fairway Landscapes and Groundwork",
    "J Kelly gardening and landscaping services": "J Kelly Gardening and Landscaping",
    "Manchester trees and landscapes ltd": "Manchester Trees and Landscapes",
    "Flawless Developments limited": "Flawless Developments",
    "MCR Heating and Plumbing ltd": "MCR Heating and Plumbing",
    "Orrell Park Heating Solutions LTD": "Orrell Park Heating Solutions",
    "Everlast Roofing North West LTD": "Everlast Roofing North West",
}

HIGHLIGHTS = [
    (r"tidy|clean|spotless|mess", "leaves everything spotless"),
    (r"on time|punctual|turned up|arrived", "turns up when they say"),
    (r"reasonabl|fair price|price|value|cost", "fair, honest prices"),
    (r"professional", "properly professional"),
    (r"friendly|polite|lovely|pleasant", "friendly to deal with"),
    (r"quick|fast|same day|prompt|efficient", "quick to sort things"),
    (r"recommend", "recommended by customers again and again"),
    (r"explain|advice|honest", "honest advice"),
]


SMALL = {"and", "of", "the", "&"}


def clean(name):
    name = re.split(r"\s+[|\u2014\u2013]\s+|\s+-\s+", name)[0]
    name = re.sub(r"[\s.,]+(ltd|limited|l\.t\.d)\.?$", "", name, flags=re.I).strip(" .,-|")
    words = name.split()
    if name.isupper() or name.islower():
        words = [w if (len(w) <= 3 and w.isupper() and name.isupper()) else w.capitalize() for w in words]
        name = " ".join(words)
    return re.sub(r"\s+", " ", name.replace("( ", "(").replace(" )", ")")).strip()


def slugify(s):
    s = s.lower().replace("&", "and")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def district(addr, city):
    parts = [p.strip() for p in addr.split(",")]
    for p in reversed(parts[:-2]):
        if re.search(r"[A-Za-z]{3}", p) and not re.search(r"\d", p) and len(p) < 25 and not re.search(
                r"\b(Rd|Road|Ln|Lane|Row|St|Street|Ave|Avenue|Plaza|Way|Dr|Drive|Cl|Close|N|Unit|Business|Park|Centre|Center|House|Court|Cottage|Cres|Crescent|Estate|Suite|Floor|Mill|Works|Building|Hall|Farm|Industrial|Trading|Lodge|Chambers|Office|Offices)\b", p):
            return p
    m = re.search(r"([A-Za-z][A-Za-z\-' ]+) [A-Z]{1,2}\d", parts[-2]) if len(parts) > 1 else None
    return m.group(1).strip() if m and len(m.group(1)) < 25 else city


def city_from_postcode(addr, fallback):
    m = re.search(r"\b([A-Z]{1,2})\d{1,2}[A-Z]? \d[A-Z]{2}\b", addr)
    if not m:
        return fallback
    area = m.group(1)
    if area in ("L", "CH", "WA" if False else "_"):
        return "Liverpool"
    if area in ("M", "SK", "OL", "BL", "WN"):
        return "Manchester"
    if area in ("B", "WS", "WV", "DY", "CV"):
        return "Birmingham"
    return fallback


out = []
for l in leads:
    raw = l["name"]
    trade = TRADE_FIX.get(raw, l["trade"])
    name = NAME_FIX.get(raw, raw)
    name = clean(name)
    name = NAME_FIX.get(name, name)
    text = " ".join(l["reviews"]).lower()
    hl = [h for pat, h in HIGHLIGHTS if re.search(pat, text)][:3] or ["recommended by customers"]
    l["city"] = city_from_postcode(l["address"], l["city"])
    out.append(dict(
        slug=slugify(name),
        business=name,
        registered_company=bool(re.search(r"\b(ltd|limited)\b", raw, re.I)),
        trade=trade,
        city=l["city"],
        area=district(l["address"], l["city"]) or l["city"],
        phone=l["phone"],
        whatsapp=l["phone"].lstrip("+"),
        rating=l["rating"],
        review_count=l["reviews_n"],
        highlights=hl,
        website=l.get("website"),
    ))

slugs = [o["slug"] for o in out]
from collections import Counter
for o in out:
    if Counter(slugs)[o["slug"]] > 1:
        o["slug"] += "-" + o["whatsapp"][-4:]
slugs = [o["slug"] for o in out]
assert len(slugs) == len(set(slugs)), "duplicate slug"
json.dump(out, open("reactivation_leads.json", "w"), indent=1, ensure_ascii=False)
print(len(out), "leads")
for o in out:
    print(o["trade"], "|", o["business"], "|", o["area"], "|", o["city"], "|", o["registered_company"], "|", o["highlights"])
