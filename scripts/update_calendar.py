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
def render(events):
    lines=["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//Sportzentrale//Kalender//DE","CALSCALE:GREGORIAN","METHOD:PUBLISH","X-WR-CALNAME:Sportzentrale","X-WR-TIMEZONE:Europe/Berlin"]
    seen=set()
    for e in events:
        uid=e['id']
        if uid in seen or not e['source'].startswith('https://'):raise ValueError(uid)
        seen.add(uid)
        stamp=utc(e['updated'])
        desc=[e['competition'],e.get('round',''),e.get('description','')]
        if len(e['start'])==10:desc.append("Ganztägige Anzeige · Uhrzeit offen")
        else:
            dt=datetime.fromisoformat(e['start'])
            desc.append("Berlin: "+dt.astimezone(ZoneInfo("Europe/Berlin")).strftime("%d.%m.%Y %H:%M %Z"))
            if e.get('zone'):desc.append("Ortszeit: "+dt.astimezone(ZoneInfo(e['zone'])).strftime("%H:%M %Z"))
        for code in ('DE','TR','GB','US'):
            desc.append(code+": "+(", ".join(e.get('tv',{}).get(code,[])) or "Übertragung nicht verifiziert"))
            details=e.get('broadcast',{}).get(code,[])
            for b in details:
                if not b.get('source','').startswith('https://'):continue
                parts=[b.get('channel',''),b.get('platform',''),b.get('access','')]
                if b.get('start'):
                    parts.append("Sendebeginn: "+datetime.fromisoformat(b['start']).astimezone(ZoneInfo("Europe/Berlin")).strftime("%d.%m.%Y %H:%M %Z"))
                desc.append(" · ".join(filter(None,parts))+" | "+b['source'])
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
    content=render(events)
    assert max(map(len,content.split(b'\r\n')))<=75
    (ROOT/'sportkalender.ics').write_bytes(content)
    print(f"{len(events)} VEVENTs")
