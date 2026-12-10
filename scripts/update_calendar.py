"""Generate and validate the subscription from the same records as the website."""
import json
from datetime import datetime, date, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1]
def esc(value):
    return str(value).replace("\\","\\\\").replace("\r","").replace("\n","\\n").replace(";","\\;").replace(",","\\,")
def fold(line):
    fragments=[]
    part=""
    for char in line:
        if len((part+char).encode())>75:
            fragments.append(part)
            part=" "
        part+=char
    return "\r\n".join(fragments+[part])
def utc(value):
    dt=datetime.fromisoformat(value)
    if dt.tzinfo is None:raise ValueError("Zeitzone fehlt: "+value)
    return dt.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
def when(key,value):
    if len(value)==10:return key+";VALUE=DATE:"+date.fromisoformat(value).strftime("%Y%m%d")
    return key+":"+utc(value)
def personal_events(events):
    """Keep full database for website; select a compact subscription."""
    import re
    top=r'real madrid|barcelona|galatasaray|juventus|bayern|dortmund|liverpool|arsenal|chelsea|manchester city|manchester united|paris saint|psg|inter milan|ac milan|atlético|atletico'
    nations=r'germany|deutschland|france|frankreich|spain|spanien|england|portugal|italy|italien|netherlands|niederlande|brazil|brasilien|argentina|argentinien'
    def keep(e):
        a=set(e['areas']); t=e['title'].lower(); r=str(e.get('round') or '').lower(); c=e['competition'].lower(); x=t+' '+r
        if a & {1,2,3,4,5,12}:return True
        if a & {7,8,9,10,11,6}:
            if re.search(r'final|viertel|halbfinal|achtelfinal|round of 16|quarter|semi|eröffnung|opening',x):return True
            return len(re.findall(top if 6 in a else nations,t))>=2
        if a & {15,18,19}:return True
        if 22 in a:return bool(re.match(r'qualifying|sprint|race\b',t)) and 'practice' not in t
        if 23 in a:return 'test' not in t and ('grand prix' in t or bool(re.search(r'qualifying|sprint|race',t)))
        if 24 in a:return bool(re.search(r'daytona 500|coca.cola 600|southern 500|brickyard|championship|finale',t))
        if 25 in a:return bool(re.search(r'indianapolis 500|indy 500|finale|championship',t)) or e is last.get(25)
        if 26 in a:return bool(re.search(r'monaco|berlin|london|finale',t)) or e is last.get(26)
        if 27 in a:return bool(re.search(r'le mans|spa|silverstone|bahrain',t))
        if 28 in a:return 'rahmen' in t or 'stage' not in t and 'etappe' not in t
        if 29 in a:return bool(re.search(r'suzuka|fuji',t)) or e is last.get(29)
        if 30 in a:return bool(re.search(r'eröffnung|abschluss|opening|closing|final',x))
        if 31 in a:return ('world athletics championships' in t or ('final' in r and 'semi' not in r and bool(re.search(r'100 metres|200 metres|4x100|marathon|decathlon|heptathlon',t))))
        if a & {32,33,34,38,39,40,41}:return not bool(re.search(r'qualification|preliminary|round 1',x))
        if 35 in a:return True
        if a & {36,37,43}:return False
        if 42 in a:return 'marathon' in t and not re.search(r'half|halb|relay',t) and bool(re.search(r'berlin|london|boston|chicago|new york|tokyo|sydney|paris',t))
        if 44 in a:return bool(re.search(r'fury|joshua|bivol|usyk|canelo|ennis|titel|world title|championship',x))
        if 45 in a:return bool(re.search(r'/ufc-\d+(?:/|$)',e['source'])) or bool(re.search(r'oliveira|pereira|topuria|makhachev|saint denis',t))
        if 46 in a:return 'oktagon' in t or 'hauptkampf' in r
        return False
    last={n:max((e for e in events if n in e['areas'] and e['start'][:4] in ('2026','2027')),key=lambda e:e['start'],default=None) for n in (25,26,29)}
    return [e for e in events if keep(e)]

def render(events):
    lines=["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//Sportzentrale//Kalender//DE","CALSCALE:GREGORIAN","METHOD:PUBLISH","X-WR-CALNAME:Sportzentrale","X-WR-TIMEZONE:Europe/Berlin"]
    seen=set()
    for e in events:
        uid=e['id']
        if uid in seen or not e['source'].startswith('https://'):raise ValueError(uid)
        seen.add(uid)
        stamp=utc(e['updated'])
        a=set(e['areas'])
        context=[]
        if a & {1,2,3,4,5,12}:context.append("Persönliches Highlight: Lieblingsmannschaft")
        if a & {22,23,24,25,26,27,28,29}:context.append("Motorsport: "+e['title'])
        elif a & set(range(30,44)):context.append("Wettkampf: "+e['title'])
        elif a & {44,45,46,47}:context.append("Kampfsportveranstaltung: "+e['title'])
        elif e.get('home') and e.get('away'):context.append("Begegnung: "+e['home']+" gegen "+e['away'])
        desc=["KURZINFO", *context, "Sport: "+e['sport'], "Wettbewerb: "+e['competition']]
        for field,label in [('round','Phase / Spieltag'),('season','Saison'),('location','Austragungsort'),('country','Land')]:
            if e.get(field):desc.append(label+": "+str(e[field]))
        if e.get('home') and e.get('away'):desc.append("Teilnehmer: "+e['home']+" – "+e['away'])
        if e.get('description'):desc.append(e['description'])
        desc.append("ZEITEN")
        if e.get('end') and len(e['end'])>10:
            desc.append("Ende (Berlin): "+datetime.fromisoformat(e['end']).astimezone(ZoneInfo("Europe/Berlin")).strftime("%d.%m.%Y %H:%M"))

        if len(e['start'])==10:desc.append("Ganztägige Anzeige · Uhrzeit offen")
        else:
            dt=datetime.fromisoformat(e['start'])
            desc.append("Berlin: "+dt.astimezone(ZoneInfo("Europe/Berlin")).strftime("%d.%m.%Y %H:%M %Z"))
            if e.get('zone'):desc.append("Ortszeit: "+dt.astimezone(ZoneInfo(e['zone'])).strftime("%H:%M %Z"))
        desc.append('TV UND STREAMING')
        for code in ('DE','TR','GB','US'):
            details=e.get('broadcast',{}).get(code,[])
            exact=[b['channel'] for b in details if b.get('access')=='Einzeltermin: Quellenbeleg' and b.get('channel')]
            channels=list(dict.fromkeys(e.get('tv',{}).get(code,[])+exact))
            desc.append(code+": "+(", ".join(channels) or ("Konkrete Übertragung offen; Anbieterhinweise unten" if details else "Übertragung nicht verifiziert")))
            for b in details:
                if not b.get('source','').startswith('https://'):continue
                parts=[b.get('channel',''),b.get('platform',''),b.get('access','')]
                if b.get('start'):
                    parts.append("Sendebeginn: "+datetime.fromisoformat(b['start']).astimezone(ZoneInfo("Europe/Berlin")).strftime("%d.%m.%Y %H:%M %Z"))
                desc.append(" · ".join(filter(None,parts))+" | "+b['source'])
        desc.append('Veranstaltungsquelle: '+e['source'])
        lines+=["BEGIN:VEVENT","UID:"+esc(uid)+"@sportzentrale-2027","DTSTAMP:"+stamp,"LAST-MODIFIED:"+stamp,"SEQUENCE:"+str(e['sequence']),when("DTSTART",e['start'])]
        if e.get('end'):
            if len(e['end'])==10 and len(e['start'])!=10:raise ValueError(uid)
            if when("T",e['end'])<=when("T",e['start']):raise ValueError(uid+" Ende")
            lines.append(when("DTEND",e['end']))
        lines+=["SUMMARY:"+esc(("★ " if e.get('favorite') else "")+e['title']),"STATUS:"+e['status'],"CATEGORIES:"+esc(e['sport'])+","+esc(e['competition']),"DESCRIPTION:"+esc("\n".join(filter(None,desc))),"URL:"+e['source']]
        if e.get('location'):lines.append("LOCATION:"+esc(e['location']))
        lines.append("END:VEVENT")
    return ("\r\n".join(map(fold,lines+["END:VCALENDAR"]))+"\r\n").encode()
if __name__=="__main__":
    events=json.loads((ROOT/'data/events.json').read_text())
    content=render(personal_events(events))
    assert max(map(len,content.split(b'\r\n')))<=75
    (ROOT/'sportkalender.ics').write_bytes(content)
    print(f"{len(events)} VEVENTs")
