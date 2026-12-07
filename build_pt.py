"""Build one Owner Engine demo per Portugal holiday-rental manager.

Usage:
    python3 build_pt.py              # every lead in pt_leads.json
    python3 build_pt.py pt-sandyblue # one lead by slug

Output: demos/<slug>/index.html, live at https://trades-demos.vercel.app/<slug>/
Register numbers come from Portugal's open AL register (RNAL, Turismo de Portugal):
scripts/pt_al_samples.json holds the latest registrations per municipality.
"""
import json, re, sys
from html import escape
from pathlib import Path

BASE_URL = "https://trades-demos.vercel.app"
HERE = Path(__file__).parent
TEMPLATE = (HERE / "pt_owner_template.html").read_text(encoding="utf-8")
LEADS = json.loads((HERE / "pt_leads.json").read_text(encoding="utf-8"))
SAMPLES = json.loads((HERE / "scripts" / "pt_al_samples.json").read_text(encoding="utf-8"))
m = re.search(r"/\*CONFIG\*/(.*?)/\*END\*/", TEMPLATE, re.S)
DEFAULTS = json.loads(m.group(1))
EN_NAMES = {"Lisboa": "Lisbon"}


def build(lead):
    conc = lead.get("concelho")
    town = lead.get("city") or conc or lead["region"]
    if town in ("Portugal", lead["region"]) and conc:
        town = conc
    en = lead["lang"] != "pt"
    mod = "Moradia" if lead["focus"] == "villas" else "Apartamento"
    cfg = {**DEFAULTS,
           "business": lead["business"],
           "domain": lead["domain"] if not lead["domain"].startswith("maps.") else lead["slug"][3:] + ".pt", "lang": lead["lang"],
           "town": EN_NAMES.get(town, town) if en else town,
           "concelho": (EN_NAMES.get(conc, conc) if en else conc) if conc else None,
           "region": lead["region"], "focus": lead["focus"],
           "villas": lead.get("villas"), "apartments": lead.get("apartments"),
           "new_villas_12m": lead.get("new_villas_12m"), "new_apts_12m": lead.get("new_apts_12m"),
           "samples": (SAMPLES.get(conc) or {}).get(mod, [])[:6] if conc else []}
    data = json.dumps(cfg, ensure_ascii=False, indent=2).replace("</", "<\\/")
    html = TEMPLATE[: m.start(1)] + data + TEMPLATE[m.end(1):]
    e = lambda s: escape(str(s), quote=True)
    url = f"{BASE_URL}/{lead['slug']}/"
    title = (f"Owner Engine para {lead['business']}" if not en else f"Owner Engine for {lead['business']}")
    desc = ("Mais proprietários a contactar-vos primeiro. Pré-visualização privada." if not en
            else "More property owners messaging you first. Private preview.")
    meta = [f"<title>{e(title)}</title>", f'<meta name="description" content="{e(desc)}">',
            '<meta property="og:type" content="website">', f'<meta property="og:url" content="{e(url)}">',
            f'<meta property="og:title" content="{e(title)}">', f'<meta property="og:description" content="{e(desc)}">']
    html = html.replace("<title>Loading…</title>", "\n".join(meta), 1)
    out = HERE / "demos" / lead["slug"] / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out


if __name__ == "__main__":
    wanted = set(sys.argv[1:])
    for lead in LEADS:
        if not wanted or lead["slug"] in wanted:
            build(lead)
    print("built", len(wanted) or len(LEADS), "Portugal demos")
