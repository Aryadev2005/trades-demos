"""Build one reactivation demo per lead: demos/r/<slug>/index.html  ->  https://trades-demos.vercel.app/r/<slug>/"""
import json, html, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
leads = json.load(open(os.path.join(ROOT, sys.argv[1] if len(sys.argv) > 1 and sys.argv[1].endswith(".json") else "reactivation_leads.json")))
tpl = open(os.path.join(ROOT, "reactivation_template.html")).read()
only = set(a for a in sys.argv[1:] if not a.endswith(".json"))

OFFER = {"heating": "winter boiler check", "roofer": "free post-storm roof check", "landscaper": "early spring booking offer", "salon": "come-back offer for your quiet days", "padel": "off-peak court offer"}
PRIVATE = {"heat", "note", "mobile"}  # outreach-only fields, kept out of the public page
WHO = {"salon": "lapsed clients", "padel": "lapsed players"}

for l in leads:
    if only and l["slug"] not in only:
        continue
    title = f"{l['business']}: past-customer booking assistant"
    desc = f"Built for {l['business']}. Messages your {WHO.get(l['trade'], 'past customers')} a {OFFER[l['trade']]} and books the replies in for you."
    page = (tpl.replace("__TITLE__", html.escape(title))
               .replace("__DESC__", html.escape(desc))
               .replace("__CFG__", json.dumps({k: v for k, v in l.items() if k not in PRIVATE}, ensure_ascii=False).replace("</", "<\\/")))
    out = os.path.join(ROOT, "demos", "r", l["slug"])
    os.makedirs(out, exist_ok=True)
    cur = os.path.join(out, "index.html")
    if os.path.exists(cur) and "Full Book OS" in open(cur).read():
        continue  # hand-built Full Book OS demo: never overwrite it with the basic template
    open(os.path.join(out, "index.html"), "w").write(page)
print("built", len(only) or len(leads))
