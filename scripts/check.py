"""Cross-check database, calendar serialization, area membership and subscription IDs."""
import json,re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from update_calendar import render,utc,fold,personal_events
from refresh import read,write
ROOT=Path(__file__).resolve().parents[1]
def main():
    events=read('events.json',[])
    labels=read('areas.json',{})
    assert list(map(int,labels))==list(range(1,48))
    assert events and all(e.get('verified') and e['areas'] and all(str(i) in labels for i in e['areas']) for e in events)
    payload=(ROOT/'sportkalender.ics').read_bytes()
    selected=personal_events(events)
    assert all(e in selected for e in events if set(e['areas']) & {1,2,3,4,5,12})
    assert render(selected)==payload and b'\n' not in payload.replace(b'\r\n',b'')
    uids=re.findall(r'^UID:(.+?)\r$',payload.replace(b'\r\n ',b'').decode(),re.M)
    assert len(uids)==len(set(uids))==len(selected)
    assert set(uids)=={e['id']+'@sportzentrale-2027' for e in selected}
    assert max(map(len,payload.split(b'\r\n')))<=75
    assert utc('2027-01-19T21:00:00+01:00')=='20270119T200000Z'
    assert utc('2027-07-19T21:00:00+02:00')=='20270719T190000Z'
    orig=events[0];moved=dict(orig,start='2030-01-06',end=None,sequence=orig['sequence']+1,status='CANCELLED')
    cancellation=render([moved]);assert b'STATUS:CANCELLED' in cancellation and b'VALUE=DATE:20300106' in cancellation
    try:render([orig,orig])
    except ValueError:pass
    else:raise ValueError("Doppelte UID akzeptiert")
    sources=read('sources.json',{})
    report=[]
    for k,name in labels.items():
        rows=[e for e in events if int(k) in e['areas']]
        adapters=sorted({e['adapter'] for e in rows if e.get('adapter')})
        missing={c:sum(not e.get('tv',{}).get(c) for e in rows) for c in ('DE','TR','GB','US')}
        report.append(dict(id=int(k),name=name,stored=len(rows),verified=sum(e['verified'] for e in rows),available=None,
            complete=sum(bool(e.get('location') and len(e['start'])>10 and e.get('home') and e.get('away') and all(e.get('tv',{}).get(c) for c in missing)) for e in rows),
            missing_time=sum(len(e['start'])==10 for e in rows),missing_location=sum(not e.get('location') for e in rows),missing_participants=sum(not(e.get('home') and e.get('away')) for e in rows),missing_tv=missing,
            sources=sorted({e['source'] for e in rows}),adapters=adapters,last_success=max((sources.get(a,{}).get('success','') for a in adapters),default='') or None,
            required=not 13<=int(k)<=21, status='Optional: NBA-Highlights' if 13<=int(k)<=21 else 'Teilweise umgesetzt' if rows else 'Offen',automation='Automatische und redaktionelle Quellen' if adapters else 'Redaktionell' if rows else 'Offen'))
    write('coverage.json',dict(checked=max((v.get('checked','') for v in sources.values()),default=datetime.now(timezone.utc).isoformat()),events=len(events),calendar_events=len(selected),required_areas=38,required_with_entries=sum(bool(r['stored']) for r in report if r['required']),areas=report))
    print(len(events),"eindeutige Kalender-IDs · 47 Bereiche · UTF-8/CRLF/Faltung, Änderungen und Zeitzonen geprüft")
if __name__=='__main__':main()
