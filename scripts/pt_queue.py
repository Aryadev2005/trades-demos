"""Write out/Portugal Villa Managers WhatsApp Queue.html from pt_leads.json + out/pt_contacts.json (numbers stay out of git)."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
L=json.loads((ROOT/'pt_leads.json').read_text())
C=json.loads((ROOT/'out'/'pt_contacts.json').read_text())
L=[{**l,**C[l['slug']]} for l in L if l['slug'] in C]
EN_NAMES={'Lisboa':'Lisbon'}
def fmt(n,pt): return f"{n:,}".replace(',', ' ' if pt else ',')
def msg(l):
    pt=l['lang']=='pt'; V=l['focus']=='villas'
    conc=l['concelho']; place=(conc if pt else EN_NAMES.get(conc,conc)) if conc else None
    town=l['city'] if l['city'] not in ('Portugal',l['region']) else (place or l['region'])
    if not pt: town=EN_NAMES.get(town,town)
    fresh=l['new_villas_12m'] if V else l['new_apts_12m']
    link=f"https://trades-demos.vercel.app/{l['slug']}/"
    b=l['business']
    if pt:
        hook=((f"Nos últimos 12 meses foram registadas {fmt(fresh,1)} novas moradias em AL em {place} (registo público RNAL). Cada uma é um proprietário a escolher gestor." if V else f"Nos últimos 12 meses foram registados {fmt(fresh,1)} novos apartamentos em AL em {place} (registo público RNAL). Cada um é um proprietário a escolher gestor.") if fresh else
              f"Quando um proprietário em {town} pesquisa “gestão de alojamento local”, a {b} aparece primeiro?")
        return (f"Olá equipa {b} 👋\n\n{hook}\n\nPreparei para a {b} um sistema que faz esses proprietários falarem convosco primeiro. Aqui está a vossa pré-visualização:\n{link}\n\n"
                f"A configuração é por minha conta. Só pagam quando estiver a trazer contactos de proprietários.\n\nVale 10 minutos? Respondam SIM.\n– Aryadev, Codzo")
    hook=(f"{fmt(fresh,0)} new holiday {'villas' if V else 'apartments'} were registered in {place} in the last 12 months (Portugal's public AL register). Every one is an owner picking a manager." if fresh else
          f"When a holiday-home owner in {town} Googles “property management”, does {b} come up first?")
    return (f"Hi {b} team 👋\n\n{hook}\n\nI built {b} a system that gets those owners messaging you first. Here's your private preview:\n{link}\n\n"
            f"Setup is on me. You only pay once it's bringing you owner enquiries.\n\nWorth 10 minutes? Just reply YES.\n– Aryadev, Codzo")
order={'Algarve':0,'Lisbon area':1,'Porto & North':2,'Madeira':3,'Azores':4,'Portugal':5}
L.sort(key=lambda l:(order.get(l['region'],9),l['lang']!='en',-(l['new_villas_12m'] or 0)))
rows=[{'id':l['slug'],'b':l['business'],'site':l['domain'],'town':l['city'],'region':l['region'],'lang':l['lang'].upper(),'wa':l['whatsapp'],'src':l['wa_source'],
       'demo':f"https://trades-demos.vercel.app/{l['slug']}/",'msg':msg(l)} for l in L]
html=open(ROOT/'scripts'/'pt_queue_template.html').read().replace('/*ROWS*/[]',json.dumps(rows,ensure_ascii=False).replace('</','<\\/'))
open(ROOT/'out'/'Portugal Villa Managers WhatsApp Queue.html','w').write(html)
print('queue:',len(rows),'managers ->',ROOT/'out'/'Portugal Villa Managers WhatsApp Queue.html')
