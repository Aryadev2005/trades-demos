"""Build one reactivation demo per lead: demos/r/<slug>/index.html  ->  https://trades-demos.vercel.app/r/<slug>/"""
import json, html, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
leads = json.load(open(os.path.join(ROOT, "reactivation_leads.json")))
tpl = open(os.path.join(ROOT, "reactivation_template.html")).read()
only = set(sys.argv[1:])

OFFER = {"heating": "winter boiler check", "roofer": "free post-storm roof check", "landscaper": "early spring booking offer"}

for l in leads:
    if only and l["slug"] not in only:
        continue
    title = f"{l['business']}: past-customer booking assistant"
    desc = f"Built for {l['business']}. Texts your past customers a {OFFER[l['trade']]} and books the replies in for you."
    page = (tpl.replace("__TITLE__", html.escape(title))
               .replace("__DESC__", html.escape(desc))
               .replace("__CFG__", json.dumps(l, ensure_ascii=False).replace("</", "<\\/")))
    out = os.path.join(ROOT, "demos", "r", l["slug"])
    os.makedirs(out, exist_ok=True)
    open(os.path.join(out, "index.html"), "w").write(page)
print("built", len(only) or len(leads))
