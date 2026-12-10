import concurrent.futures
import json
from pathlib import Path
from datetime import datetime, date, timedelta, timezone
from functools import partial
import sources as s

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data'
def read(name,default):
    path=DATA/name
    return json.loads(path.read_text()) if path.exists() else default

def write(name,obj):
    tmp=(DATA/name).with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':'))+'\n')
    tmp.replace(DATA/name)

def refresh(prefixes=()):
    now=datetime.now(timezone.utc).isoformat(timespec='seconds')
    today=datetime.now(s.BERLIN).date()
    year=today.year
    existing={e['id']:e for e in read('events.json',[])}
    aliases=read('aliases.json',{})
    updates={}
    status=read('sources.json',{})
    jobs={}
    jobs.update({'EM-Qualifikation 2028':s.euro,'IndyCar':s.indy,'UFC':s.ufc,'WRC':s.wrc,'Peking 2027':s.beijing})
    for club in ('real-madrid','fc-barcelona'):jobs[club]=partial(s.laliga,club)
    for y in (year,year+1):
        for name,adapter in [('NASCAR',s.nascar),('MotoGP',s.motogp)]:jobs[f'{name} {y}']=partial(adapter,y)
    for w in range(1,35):jobs[f'TFF {w}']=partial(s.tff,w)
    for y in range(year,year+2):
        for month in range(1,13):
            first=max(date(y,month,1),today)
            last=(date(y+int(month==12),month%12+1,1)-timedelta(days=1))
            if first<=last:jobs[f'World Athletics {y}-{month:02}']=partial(s.athletics,first,last)
    jobs['World Athletics Langzeit']=partial(s.athletics,date(year+2,1,1),date(year+8,12,31))
    jobs.update(s.extra_jobs(today))
    jobs['Juventus']=s.juventus
    jobs={k:v for k,v in jobs.items() if not k.startswith('NBA')}
    if prefixes:jobs={k:v for k,v in jobs.items() if k.startswith(prefixes)}
    def run(job):
        rows=list(job())
        return rows
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        futures={key:pool.submit(run,fn) for key,fn in jobs.items()}
        for key,future in futures.items():
            try:
                rows=future.result()
                if not rows:
                    status[key]={**status.get(key,{}),'checked':now,'count':0,'warning':'Keine Termine geliefert; Vollständigkeit nicht bestätigt'}
                    continue
                status[key]={'checked':now,'success':now,'count':len(rows)}
                for e in rows:
                    if e['start'][:10] < (today-timedelta(days=1)).isoformat():continue
                    if not e.get('source','').startswith('https://') or not e.get('title') or not e.get('areas'):
                        raise ValueError('Unvollständiger Quelldatensatz')
                    datetime.fromisoformat(e['start'])
                    ident=aliases.get(e['id'],e['id'])
                    e.update(id=ident,adapter=key)
                    if ident.startswith('espn-nba-'):
                        def norm(t):return ''.join(ch for ch in t.lower() if ch.isalnum())
                        candidates={**existing,**updates}
                        matches=[k for k,v in candidates.items() if v.get('sport')=='Basketball' and k.startswith('nba-') and norm(v.get('home',''))==norm(e.get('home','')) and norm(v.get('away',''))==norm(e.get('away','')) and len(v['start'])>10 and abs((datetime.fromisoformat(v['start'])-datetime.fromisoformat(e['start'])).total_seconds())<21600] if len(e['start'])>10 else []
                        if len(matches)==1:
                            ident=matches[0]
                            e['id']=ident
                        elif 14 in e['areas']:
                            # Regular-season PDF already covers these games; avoid unmatched duplicates.
                            continue
                    baseline=updates.get(ident,existing.get(ident,{}))
                    if baseline:
                        e['areas']=sorted(set(baseline.get('areas',[])) | set(e.get('areas',[])))
                        if baseline.get('favorite'):e['favorite']=True
                        if len(baseline.get('start',''))>10 and len(e.get('start',''))==10 and baseline['start'][:10]==e['start']:
                            e['start']=baseline['start']
                        if baseline.get('start')==e.get('start'):
                            for field in ('location','end','zone','country'):
                                if baseline.get(field) and not e.get(field):e[field]=baseline[field]
                            if baseline.get('tv') or e.get('tv'):
                                e['tv']={**baseline.get('tv',{}),**e.get('tv',{})}
                    updates[ident]=e
            except Exception as exc:
                status[key]={**status.get(key,{}),'checked':now,'error':str(exc)}
                print(key,str(exc),flush=True)
    for e in read('curated.json',[]):
        if e['id'] not in existing:updates.setdefault(e['id'],e)
    for uid,e in updates.items():
        prev=existing.get(uid,{})
        e.setdefault('status','CONFIRMED' if len(e['start'])>10 else 'TENTATIVE')
        e['verified']=True
        old={k:v for k,v in prev.items() if k not in ('updated','sequence')}
        changed=old!=e
        e['updated']=now if changed else prev['updated']
        e['sequence']=prev.get('sequence',0)+int(bool(prev) and changed)
        existing[uid]=e
    # An absent source row alone cannot establish a cancellation.
    active=[e for e in existing.values() if e.get('verified') and (e.get('end') or e['start'])[:10]>=(today-timedelta(days=1)).isoformat()]
    # User scope: NBA highlights only; retain all other sports.
    nba_areas=set(range(13,22))
    def wanted(e):
        areas=set(e.get('areas',[]))
        if not areas or not areas.issubset(nba_areas):return True
        label=(e.get('title','')+' '+e.get('description','')).lower()
        return bool(areas & {18,19}) or (15 in areas and ('final' in label or 'championship game' in label) and 'semifinal' not in label and 'quarterfinal' not in label)
    active=[e for e in active if wanted(e) and e['id']!='fiba-tur-ltu-2027']
    # One UFC calendar entry per event, with bouts and preliminary times in notes.
    groups={}
    for e in active:
        if 45 in e['areas'] and '/event/' in e['source']:
            groups.setdefault(e['source'].rstrip('/'),[]).append(e)
    removed=set()
    for rows in groups.values():
        main=next((e for e in rows if e.get('round')=='Main Card'),None)
        if main is None:
            continue
        notes=[]
        for e in rows:
            if e is main:continue
            if e.get('home') and e.get('away'):
                notes.append(e['title'])
            elif e.get('round') in ('Prelims','Early Prelims'):
                notes.append(e['round']+': '+datetime.fromisoformat(e['start']).astimezone(s.BERLIN).strftime('%d.%m. %H:%M') if len(e['start'])>10 else e['round']+': Uhrzeit offen')
            removed.add(e['id'])
        if not notes:continue
        description='Kampfprogramm (Einzelkampfzeiten offen):\n'+'\n'.join(dict.fromkeys(notes))
        prev=existing.get(main['id'],{})
        if main.get('description')!=description:
            main['description']=description
            main['updated']=now
            main['sequence']=main.get('sequence',0)+1
    active=[e for e in active if e['id'] not in removed]
    # Official competition-level rights, not individual channel schedules.
    rights_url='https://www.formula1.com/en/information/f1-broadcast-information.45y3LNsT1D6VoK0ZmX8ciJ'
    rights={}
    try:
        page=s.fetch(rights_url).decode()
        import re
        for row in re.findall(r'<tr\b[^>]*>(.*?)</tr>',page,re.S|re.I):
            cells=re.findall(r'<t[dh]\b[^>]*>(.*?)</t[dh]>',row,re.S|re.I)
            if len(cells)<2:continue
            country=s.simple(cells[0]).strip()
            code={'Germany':'DE','Turkey':'TR','United Kingdom & Republic of Ireland':'GB','USA':'US'}.get(country)
            if code:
                names=s.simple(cells[1])
                if names:rights[code]=names
        if len(rights)!=4:raise ValueError('F1 Senderliste nicht vollständig lesbar')
        status['F1 TV-Rechte']={'checked':now,'success':now,'count':len(rights)}
    except Exception as exc:
        status['F1 TV-Rechte']={**status.get('F1 TV-Rechte',{}),'checked':now,'error':str(exc)}
        rights={'DE':'Sky Deutschland / RTL','TR':'beIN SPORTS','GB':'Sky Sports / Channel 4','US':'Apple TV'}
    uefa_url='https://de.uefa.com/uefachampionsleague/news/0255-0e9532f825bf-79b488cb43e2-1000--wo-wird-die-uefa-champions-league-ubertragen/'
    uefa_rights={'DE':'DAZN, Amazon Prime; ZDF nur Highlights','TR':'TRT','GB':'TNT Sports, Amazon Prime; BBC nur Highlights','US':'Paramount+, TUDN, DAZN'}
    try:
        import re
        page=s.fetch(uefa_url).decode()
        plain=s.simple(page)
        if '2026/27' not in plain:raise ValueError('Saison nicht bestätigt')
        parsed={}
        for label,code in [('Deutschland','DE'),('Türkei','TR'),('Großbritannien','GB'),('USA','US')]:
            m=re.search(r'(?:^|\s)'+label+r'\s*:\s*([^<]+?)(?:</|<br)',page,re.I)
            if m:parsed[code]=s.simple(m[1])
        if len(parsed)!=4:raise ValueError('UEFA Senderliste nicht vollständig lesbar')
        uefa_rights=parsed
        status['UEFA TV-Rechte']={'checked':now,'success':now,'count':4}
    except Exception as exc:
        status['UEFA TV-Rechte']={**status.get('UEFA TV-Rechte',{}),'checked':now,'error':str(exc)}
    for e in active:
        a=set(e['areas']); y=e['start'][:4]
        info={}
        if 22 in a and y in ('2026','2027'):
            info={k:[{'channel':v,'source':rights_url,'access':'Wettbewerbsrechte; konkrete Session im Senderprogramm prüfen'}] for k,v in rights.items()}
        if 23 in a and y=='2027':
            info={'DE':[{'channel':'Sky Sport','source':'https://www.motogp.com/de/news/2026/04/02/rtl-deutschland-and-motogp-expand-partnership-all-races-fully-exclusive-in-germany-through-2030/1080751','access':'Pay-TV; ausgewählte Rennen zusätzlich Free-TV'}],'US':[{'channel':'ESPN','source':'https://www.motogp.com/de/news/2026/06/23/motogp-and-espn-announce-multi-year-broadcast-agreement-across-the-united-states-and-latin-america/1185285','access':'Wettbewerbsrechte; konkreter Kanal offen'}]}
        if 6 in a and '2026-07-01'<=e['start'][:10]<='2027-06-30':
            info={k:[{'channel':v,'source':uefa_url,'access':'Saisonrechte 2026/27; Einzelspiel und Live-Kanal separat prüfen'}] for k,v in uefa_rights.items()}
        if 12 in a and y=='2027' and ('qual' in e['competition'].lower() or 'qual' in e['title'].lower()):
            info={k:[{'platform':'BasketballTV auf DAZN','source':'https://www.fiba.basketball/en/events/fiba-basketball-world-cup-2027-european-qualifiers/where-to-watch','access':'Streaming mit möglichen regionalen Sperren; Einzelspiel prüfen'}] for k in ('DE','TR','GB','US')}
        if info:
            merged={**e.get('broadcast',{}),**info}
            if merged!=e.get('broadcast'):
                e['broadcast']=merged
                e['updated']=now
                e['sequence']=e.get('sequence',0)+1
    write('events.json',sorted(active,key=lambda e:(e['start'],e['id'])))
    write('sources.json',status)
    print(len(active),'Termine')
if __name__=='__main__':
    import sys
    refresh(tuple(sys.argv[1:]))
