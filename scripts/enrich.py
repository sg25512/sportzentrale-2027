"""Direct public schedule feeds; exact team/date matching, no search scraping."""
import json,re,unicodedata,concurrent.futures
from datetime import datetime,timezone,timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.parse import urlencode
from update_calendar import personal_events
ROOT=Path(__file__).resolve().parents[1]
FEEDS={1:['soccer/tur.1'],2:['soccer/tur.1','soccer/tur.cup','soccer/uefa.champions','soccer/uefa.europa'],3:['soccer/ita.1','soccer/ita.coppa_italia','soccer/uefa.champions'],4:['soccer/esp.1','soccer/esp.copa_del_rey','soccer/uefa.champions'],5:['soccer/esp.1','soccer/esp.copa_del_rey','soccer/uefa.champions'],6:['soccer/uefa.champions'],11:['soccer/uefa.nations'],12:['basketball/fiba'],15:['basketball/nba'],18:['basketball/nba'],19:['basketball/nba'],22:['racing/f1'],24:['racing/nascar-premier'],25:['racing/irl'],45:['mma/ufc']}
def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFKD',str(s).lower()) if c.isascii() and c.isalnum())
def names(team):
    return {norm(team.get(k,'')) for k in ('displayName','shortDisplayName','name','abbreviation','location') if len(norm(team.get(k,'')))>=4}
def fetch(job):
    league,day=job
    url='https://site.api.espn.com/apis/site/v2/sports/'+league+'/scoreboard?'+urlencode({'dates':day,'limit':200})
    try:
        with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=10) as r:
            data=json.load(r)
        return url,data.get('events',[]),None
    except Exception as exc:return url,[],str(exc)
def match(e,row):
    if not e.get('home') or not e.get('away'):return False
    try:
        day=datetime.fromisoformat(row['date'].replace('Z','+00:00')).astimezone(ZoneInfo('Europe/Berlin')).date().isoformat()
    except (ValueError,KeyError,TypeError):return False
    if day!=e['start'][:10]:return False
    for comp in row.get('competitions',[]):
        teams={x.get('homeAway'):names(x.get('team',{})) for x in comp.get('competitors',[])}
        if norm(e['home']) in teams.get('home',set()) and norm(e['away']) in teams.get('away',set()):return True
    return False
def field(value,key):
    return value.get(key,'') if isinstance(value,dict) else value if isinstance(value,str) else ''
def broadcasts(row):
    for comp in row.get('competitions',[]):
        if not isinstance(comp,dict):continue
        for b in comp.get('geoBroadcasts') or []:
            if not isinstance(b,dict):continue
            region=field(b.get('region'),'id')
            market=field(b.get('market'),'type')
            channel=field(b.get('media'),'shortName')
            if str(region).lower()=='us' and str(market).lower()=='national' and isinstance(channel,str) and channel.strip():
                yield 'US',channel.strip()
def self_test():
    for region,market,media in [({'id':'us'},{'type':'National'},{'shortName':'Test TV'}),('us','National','Test TV')]:
        assert list(broadcasts({'competitions':[{'geoBroadcasts':[{'region':region,'market':market,'media':media},'invalid',None]}]}))==[('US','Test TV')]
    assert not list(broadcasts({'competitions':[{'geoBroadcasts':[{'region':'unknown','market':'National','media':'Test TV'}]}]}))
def main():
    self_test()
    path=ROOT/'data/events.json'
    events=json.loads(path.read_text())
    now=datetime.now(timezone.utc)
    selected=[e for e in personal_events(events) if now.date().isoformat()<=e['start'][:10]<=(now+timedelta(days=14)).date().isoformat()]
    jobs={}
    for e in selected:
        for a in e['areas']:
            for league in FEEDS.get(a,[]):
                jobs.setdefault((league,e['start'][:10].replace('-','')),[]).append(e)
    results=[]
    changed=set()
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for job,(url,rows,error) in zip(jobs,pool.map(fetch,jobs)):
            count=0
            for e in jobs[job]:
                hits=[r for r in rows if isinstance(r,dict) and match(e,r)]
                if len(hits)!=1:continue
                row=hits[0]
                if 'T' not in e['start'] and not row.get('dateValid') is False and not row.get('timeValid') is False:
                    try:
                        dt=datetime.fromisoformat(row['date'].replace('Z','+00:00'))
                        if dt.tzinfo and (dt.hour or dt.minute) and row.get('status',{}).get('type',{}).get('name')=='STATUS_SCHEDULED':
                            e['start']=dt.isoformat();e['time_source']=url;changed.add(e['id'])
                    except (ValueError,KeyError,TypeError):pass
                for code,channel in broadcasts(row):
                    b=e.setdefault('broadcast',{}).setdefault(code,[])
                    item={'channel':channel,'source':url,'access':'Einzeltermin: Quellenbeleg'}
                    if item not in b:
                        b.append(item);changed.add(e['id']);count+=1
            results.append({'source':url,'rows':len(rows),'matches':count,'error':error})
    for e in events:
        if e['id'] in changed:e['updated']=now.isoformat();e['sequence']=e.get('sequence',0)+1
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(events,ensure_ascii=False,indent=2)+'\n');tmp.replace(path)
    audit=[]
    for e in personal_events(events):
        missing=[]
        if 'T' not in e['start']:missing.append('time')
        for country in ('DE','TR','GB','US'):
            if not e.get('tv',{}).get(country) and not any(b.get('access')=='Einzeltermin: Quellenbeleg' for b in e.get('broadcast',{}).get(country,[]) if isinstance(b,dict)):missing.append('TV:'+country)
        if not e.get('location'):missing.append('location')
        if missing:audit.append({'id':e['id'],'title':e['title'],'start':e['start'],'missing':missing,'source':e['source']})
    (ROOT/'data/quality-queue.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2))
    report={'checked':now.isoformat(),'events':len(selected),'requests':len(jobs),'changed':len(changed),'sources':results}
    (ROOT/'data/tv-research.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print('TV research:',len(jobs),'requests;',sum(bool(r['error']) for r in results),'errors;',len(changed),'changed')
if __name__=='__main__':main()
