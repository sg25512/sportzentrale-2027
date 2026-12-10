import json
from pathlib import Path
from datetime import datetime, timezone, date
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
def esc(s):
    return str(s).replace("\\","\\\\").replace("\n","\\n").replace(";","\\;").replace(",","\\,").replace("\r","")
def fold(s):
    parts=[]; line=""
    for c in s:
        if len((line+c).encode("utf-8"))>75:
            parts.append(line); line=" "
        line+=c
    return "\r\n".join(parts+[line])
events=json.loads((ROOT/"data/events.json").read_text())
lines=["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//Sportzentrale//2027//DE","CALSCALE:GREGORIAN","METHOD:PUBLISH","X-WR-CALNAME:Sportzentrale 2027","X-WR-TIMEZONE:Europe/Berlin"]
seen=set()
for e in sorted(events,key=lambda e:(e["start"],e["id"])):
    if e["id"] in seen: raise ValueError("Duplicate event ID")
    seen.add(e["id"])
    if not e.get("source","").startswith("https://"): raise ValueError("Missing source")
    stamp=datetime.fromisoformat(e["updated"])
    if stamp.tzinfo is None: raise ValueError("Missing timestamp timezone")
    lines+=["BEGIN:VEVENT","UID:"+esc(e["id"])+"@sportzentrale-2027","DTSTAMP:"+stamp.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),"SEQUENCE:"+str(int(e.get("sequence",0))),"SUMMARY:"+esc(e["title"])]
    if len(e["start"])==10:
        lines+=["DTSTART;VALUE=DATE:"+date.fromisoformat(e["start"]).strftime("%Y%m%d")]
    else:
        start=datetime.fromisoformat(e["start"])
        if start.tzinfo is None: raise ValueError("Missing event timezone")
        lines+=["DTSTART:"+start.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")]
    lines+=["DESCRIPTION:"+esc(e.get("description","")+("\nUhrzeit folgt" if len(e["start"])==10 else "")+"\nQuelle: "+e["source"]),"END:VEVENT"]
lines+=["END:VCALENDAR"]
(ROOT/"sportkalender.ics").write_bytes(("\r\n".join(map(fold,lines))+"\r\n").encode())
print(f"Generated {len(events)} events")
