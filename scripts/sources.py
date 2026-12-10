"""Public schedules. Source IDs remain stable across date changes."""
import html
import json
import re
import subprocess
from datetime import datetime, date, timedelta
from urllib.request import urlopen, Request
from zoneinfo import ZoneInfo

BERLIN = ZoneInfo("Europe/Berlin")
NBA = "https://ak-static.cms.nba.com/wp-content/uploads/sites/46/2026/08/2026-27-NBA-Regular-Season-Schedule-By-Date.pdf"
EURO = "https://editorial.uefa.com/resources/02ac-223fc7bd54f3-1a91ca1b4057-1000/eq_26-28_qualifying_group_stage_fixtures_by_group.pdf"

def fetch(url):
    try:
        with urlopen(Request(url), timeout=22) as response:
            return response.read()
    except OSError:
        return subprocess.run(["curl","-fsSL","--max-time","25",url],stdout=subprocess.PIPE,check=True).stdout

def pdf(url):
    return subprocess.run(["pdftotext","-layout","-","-"],input=fetch(url),stdout=subprocess.PIPE,check=True).stdout.decode()

def simple(s):
    return " ".join(html.unescape(re.sub("<[^>]+>", " ", s)).split())

def event(uid,title,start,source,areas,sport,competition,**fields):
    return dict(id=uid,title=title,start=start,source=source,areas=areas,sport=sport,competition=competition,**fields)

def nba(year):
    season=f"{year}-{str(year+1)[-2:]}"
    url=NBA.replace("2026-27",season).replace("/2026/",f"/{year}/")
    rows=pdf(url)
    clock=r'(\d{1,2}:\d{2} [AP]M)'
    pattern=r'^\s*(\d+)\s+\w+\.\s+(\d+/\d+/\d+)\s+(.+?)\s+(?:at|vs)\s+(.+?)\s+'+clock+r'\s+'+clock+r'(.*)$'
    for line in rows.splitlines():
        if not re.match(r'^\s*\d+\s+\w+\.\s+\d+/',line): continue
        m=re.match(pattern,line)
        if not m: raise ValueError(f"Unbekannte NBA-Spielzeile: {line}")
        num,day,away,home,local,et,notes=m.groups()
        start=datetime.strptime(day+" "+et,"%m/%d/%y %I:%M %p").replace(tzinfo=ZoneInfo("America/New_York"))
        notes=notes.split()
        channels={"NBC":"NBC","PCK":"Peacock","TELE":"Telemundo","Prime":"Prime Video","NBCSN":"NBCSN","ABC":"ABC","ESPN":"ESPN"}
        tv=[channels[c] for token in notes for c in token.split("/") if c in channels]
        venues={"D":"Accor Arena, Paris","E":"Co-op Live, Manchester","A":"Moody Center, Austin","B":"Arena CDMX, Mexico City"}
        yield event(f"nba-{year}-{num}",home+" – "+away,start.isoformat(),url,[14,15] if "C" in notes else [14],"Basketball","NBA Regular Season",home=home,away=away,season=season,tv={"US":tv} if tv else {},location=next((venues[n] for n in notes if n in venues),""),description="NBA-Saisonspielplan nach Spielnummer. Spätere Änderungen sind möglich.")

def euro():
    group=None
    for line in pdf(EURO).splitlines():
        match=re.search(r'GROUP ([A-Z]) FIXTURES',line)
        if match: group=match[1]
        if not re.match(r'^\s*\d+\s+\d{2}\.\d{2}\.20',line):continue
        md,day,weekday,time,home,away=re.split(r'\s{2,}',line.strip())
        start=(datetime.strptime(day,"%d.%m.%Y").date() if "/" in time else datetime.strptime(day+" "+time,"%d.%m.%Y %H:%M").replace(tzinfo=BERLIN))
        areas=[10]+([1] if "Türkiye" in (home,away) else [])
        yield event(f"eq28-{group}-{home}-{away}".replace(" ","_"),home+" – "+away,start.isoformat(),EURO,areas,"Fußball","EM-Qualifikation",home=home,away=away,description="Bedingte Anstoßzeiten laut UEFA: "+time if "/" in time else "",round=f"Gruppe {group} · Spieltag {md}",favorite=1 in areas)

def laliga(club):
    url="https://www.laliga.com/en-GB/clubs/"+club+"/next-matches"
    page=fetch(url).decode()
    data=json.loads(re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>',page,re.S)[1])['props']['pageProps']
    for g in data['matches']:
        home,away=(g[k]['nickname'] for k in ('home_team','away_team'))
        clubs=[g[k]['slug'] for k in ('home_team','away_team')]
        comp=g['competition']['name']
        areas=[n for name,n in [('real-madrid',4),('fc-barcelona',5)] if name in clubs]
        if 'Champions League' in comp:areas.append(6)
        start=g.get('time') or g['date'][:10]
        venue=g.get('venue') or {}
        yield event(f"laliga-{g['id']}",home+" – "+away,start,url,areas,"Fußball",comp,home=home,away=away,season=g['season']['name'],round=str(g['gameweek']['week']),favorite=True,location=", ".join(filter(None,[venue.get('name'),venue.get('city')])),zone=venue.get('timezone'),status={"Cancelled":"CANCELLED","Postponed":"TENTATIVE"}.get(g['status'],"CONFIRMED" if g.get('time') else "TENTATIVE"),description="Offizieller Spieltagsrahmen, Anstoß offen." if not g.get('time') else "")

def nascar(year):
    url=f"https://cf.nascar.com/cacher/{year}/race_list_basic.json"
    for r in json.loads(fetch(url))['series_1']:
        tv=r['television_broadcaster']
        yield event(f"nascar-{r['race_id']}",r['race_name'],r['race_date'][:10],url,[24],"Motorsport","NASCAR Cup Series",location=r['track_name'],tv={"US":[tv]} if tv else {})

def motogp(year):
    url=f"https://api.motogp.pulselive.com/motogp/v1/events?seasonYear={year}"
    for g in json.loads(fetch(url)):
        if not g['show_in_calendar'] or g['season']['year']!=year or not any(c['name']=='MotoGP' for c in g['categories']):continue
        venue=g['circuit'] or {}
        yield event("motogp-"+g['id'],g['name'].strip()+" · Rahmen",g['date_start'][:10],url,[23],"Motorsport","MotoGP",end=(date.fromisoformat(g['date_end'][:10])+timedelta(days=1)).isoformat(),location=", ".join(filter(None,[venue.get('name'),venue.get('city')])),country=g['country'],description="Veranstaltungszeitraum. Einzelne Sessions werden separat geprüft.")

def indy():
    base="https://www.indycar.com"
    page=fetch(base+"/schedule").decode()
    seen=set()
    for block in re.split(r'<div class="event-card event-card-',page)[1:]:
        m=re.search(r'href="(/Schedule/(20\d\d)/[^"]+)" class="event-card-link"',block,re.I)
        if not m or m[1] in seen:continue
        seen.add(m[1])
        def field(name):
            match=re.search(r'class="event-card-'+name+r'">([^<]+)<',block)
            return simple(match[1]) if match else ""
        day=datetime.strptime(field('header-date')+' '+m[2],'%b %d %Y').date()
        network=re.search(r'class="event-card-header-network">(.*?)</div>',block,re.S)
        tv=[simple(x).removesuffix(' Logo') for x in re.findall(r'alt="([^"]+)"',network[1])] if network else []
        yield event("indy-"+m[1].split('/')[-2]+'-'+m[1].split('/')[-1],field("title"),day.isoformat(),base+m[1],[25],"Motorsport","IndyCar",location=field("track-name")+", "+field("track-location"),tv={"US":tv} if tv else {})

def tff(week):
    url=f"https://www.tff.org/Default.aspx?pageId=198&hafta={week}"
    page=fetch(url).decode("cp1254")
    for row in re.findall(r'<tr class="haftaninMaclariTr">(.*?)</tr>',page,re.S):
        if 'kulupID=3604' not in row:continue
        def value(key):
            m=re.search(r'_'+key+r'">([^<]*)',row)
            return simple(m[1]) if m else ''
        day=value("lblTarih")
        if not day:return
        hour=value("lblSaat")
        d=datetime.strptime(day,'%d.%m.%Y').date()
        start=datetime.fromisoformat(d.isoformat()+'T'+hour).replace(tzinfo=ZoneInfo("Europe/Istanbul")).isoformat() if hour else d.isoformat()
        home,away=value('Label4'),value('Label1')
        ident=re.search(r'macId=(\d+)',row)[1]
        yield event("tff-"+ident,home+" – "+away,start,"https://www.tff.org/Default.aspx?pageId=29&macId="+ident,[2],"Fußball","Süper Lig",home=home,away=away,round=str(week),favorite=True,country="TR")

def next_props(url):
    page=fetch(url).decode()
    return json.loads(re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>',page,re.S)[1])['props']['pageProps']

def athletics(first,last):
    url=f"https://worldathletics.org/competition/calendar-results?startDate={first}&endDate={last}"
    data=next_props(url)['initialEvents']
    if data['parameters']['startDate']!=str(first):raise ValueError("Datumsfilter ignoriert")
    if data['hits']>len(data['results']):
        if first==last:
            for offset in range(100,data['hits'],100):
                extra=next_props(url+f"&offset={offset}")['initialEvents']
                if extra['parameters']['offset']!=offset:raise ValueError("Offset nicht angewendet")
                data['results'].extend(extra['results'])
        else:
            mid=first+(last-first)//2
            yield from athletics(first,mid)
            yield from athletics(mid+timedelta(days=1),last)
            return
    for g in data['results']:
        if g['undeterminedCompetitionPeriod']:continue
        name=g['name']
        group=g['competitionGroup'] or ''
        checks=[(30,"Olympic Games"),(32,"World Athletics Indoor Championships"),(31,"World Athletics Championships"),(33,"European Athletics Championships"),(34,"European Athletics Indoor Championships"),(35,"Diamond League"),(36,"Continental Tour"),(37,"Indoor Tour"),(38,"World Athletics Relays"),(39,"Cross Country Championships"),(40,"World Athletics Road Running Championships"),(41,"European Athletics Team Championships"),(42,"Label Road Races"),(43,"Combined Events Tour")]
        areas=[n for n,title in checks if title.lower() in (group+' '+name).lower()]
        if not areas:continue
        source=("https://worldathletics.org"+g['wasUrl']) if (g.get('wasUrl') or '').startswith('/') else url
        yield event("wa-"+str(g['id']),name,g['startDate'],source,areas,"Olympia" if 30 in areas else "Leichtathletik",group,location=g['venue'],end=(date.fromisoformat(g['endDate'])+timedelta(days=1)).isoformat(),description="Veröffentlichter Veranstaltungszeitraum.")

def beijing():
    url="https://worldathletics.org/competitions/world-athletics-championships/beijing27/timetable"
    for r in next_props(url)['eventTimetable']:
        # The timetable encodes Beijing wall time with a synthetic Z (18:33 evening session).
        start=datetime.fromisoformat(r['phaseDateAndTime']).replace(tzinfo=ZoneInfo("Asia/Shanghai"))
        title=" · ".join(filter(None,[r['discipline']['name'],r['sexNameUrlSlug'],r['phaseName'],r['unitName']]))
        yield event("wa-phase-"+str(r['id']),title,start.isoformat(),url,[31],"Leichtathletik","Leichtathletik-WM Peking",location="Peking, China",zone="Asia/Shanghai",round=r['phaseName'])

def ufc():
    base="https://www.ufc.com"
    page=fetch(base+"/events").decode()
    for block in page.split('c-card-event--result__headline">')[1:]:
        link=re.match(r'<a href="(/event/[^"]+)">([^<]+)',block)
        if not link:continue
        path,name=link.groups()
        location=re.search(r'c-card-event--result__location">(.*?)</p>',block,re.S)
        venue=simple(location[1]) if location else ""
        for key,label in [('main','Main Card'),('prelims','Prelims'),('early','Early Prelims')]:
            time=re.search('data-'+key+r'-card-timestamp="(\d+)"',block)
            if not time:continue
            start=datetime.fromtimestamp(int(time[1]),ZoneInfo("UTC"))
            yield event(path.split('/')[-1]+"-"+key,name+' · '+label,start.isoformat(),base+path,[45],"MMA","UFC",location=venue,round=label)
        if not time and 'data-main-card-timestamp' not in block:continue
        main=re.search(r'data-main-card-timestamp="(\d+)"',block)
        if not main or datetime.fromtimestamp(int(main[1]),BERLIN).date()<datetime.now(BERLIN).date():continue
        fightpage=fetch(base+path).decode()
        for row in fightpage.split('c-listing-fight__corner-name c-listing-fight__corner-name--red">')[1:]:
            corners=re.findall(r'<a href="[^"]*/athlete/([^"]+)"[^>]*>(.*?)</a>',row,re.S)
            if len(corners)<2:continue
            (red,a),(blue,b)=corners[:2]
            # A card start is not a bout start. Record the event-local day only where declared.
            yield event(path.split('/')[-1]+'-'+'-'.join(sorted((red,blue))),simple(a)+' – '+simple(b),datetime.fromtimestamp(int(main[1]),BERLIN).date().isoformat(),base+path,[45],"MMA","UFC",home=simple(a),away=simple(b),location=venue,description="Kampftag nach deutscher Zeit. Individuelle Startzeit offen.")

def wrc():
    url="https://www.wrc.com/en/calendar"
    for block in fetch(url).decode().split('class="event-feed-card__title">')[1:]:
        title=simple(block.split('</div>')[0])
        m=re.search(r'datetime="(\d{4}-\d\d-\d\d)[^"]*">([^<]+)',block)
        venue=re.search(r'class="event-feed-card__location-text">([^<]+)',block)
        if m:yield event("wrc-"+re.sub(r'[^\w]+','-',title.lower()),title+" · Rahmen",m[1],url,[28],"Motorsport","WRC",location=venue[1] if venue else "",description=simple(m[2]))

def extra_jobs(today):
    return {}

def f1season(year):
    base="https://www.formula1.com"
    page=fetch(f"{base}/en/racing/{year}").decode()
    paths=list(dict.fromkeys(re.findall(r'href="(/en/racing/'+str(year)+r'/[^"/]+)"',page)))
    if not paths:raise ValueError("Keine Rennseiten")
    for path in paths:
        url=base+path
        page=fetch(url).decode()
        ld=re.search(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>',page,re.S)
        if not ld:continue
        parent=json.loads(ld[1])
        for item in parent.get('subEvent',[]):
            key=item['@id'].split('#')[-1].lower()
            slug=path.rsplit('/',1)[1]
            yield event(f"f1-{year}-{slug}-{key}",item['name'],item['startDate'],url,[22],"Motorsport","Formel 1",location=parent['location']['name'],end=item.get('endDate') if (item.get('endDate') or '')>item['startDate'] else None,status='CANCELLED' if 'Cancelled' in item.get('eventStatus','') else 'CONFIRMED')

def extra_jobs(today):
    return {f"Formel 1 {y}":(lambda year=y:f1season(year)) for y in range(today.year,today.year+2)}

def juventus():
    url="https://www.juventus.com/en/teams/first-team-men/fixtures-results/"
    for block in fetch(url).decode().split('next-matches-component__matchtime"')[1:]:
        time=re.search(r'data-matchtime="([^"]+)" data-venue="([^"]*)"',block)
        clubs=re.findall(r'class="jcom-nm__team__name">([^<]+)',block)
        if not time or len(clubs)<2:continue
        h,a=map(html.unescape,clubs[:2])
        start=datetime.strptime(time[1],'%d/%m/%Y %H:%M:%S').replace(tzinfo=ZoneInfo('UTC'))
        known={("Hapoel Be'er Sheva","Juventus"):'juve-uel-6',('Juventus','Monza'):'juve-2627-seriea-15',('Roma','Juventus'):'juve-2627-seriea-16'}
        uid=known.get((h,a)) if start.year==2026 else None
        comp='Europa League' if uid=='juve-uel-6' else 'Serie A' if uid else 'Juventus-Spielplan'
        yield event(uid or f"juve-{start.year}-{h}-{a}-{comp}",h+" – "+a,start.isoformat(),url,[3],"Fußball",comp,location=html.unescape(time[2]),home=h,away=a,favorite=True)


def nba_day(day):
    url="https://www.nba.com/games?date="+str(day)
    props=next_props(url)
    if props['selectedDate']!=str(day):raise ValueError("NBA Tagesfilter ignoriert")
    for module in props['gameCardFeed']['modules']:
        for card in module.get('cards',[]):
            g=card.get('cardData',{})
            if not g.get('gameId') or not g.get('gameTimeUtc'):continue
            year=int(g['seasonYear'][:4])
            area={'Regular Season':14,'Preseason':13,'Playoffs':17,'Play-In':16,'All Star':19,'Summer League':21}.get(g.get('seasonType'))
            if not area:continue
            uid='nba-'+str(year)+'-'+str(int(g['gameId'][-5:])) if area==14 else 'nba-game-'+g['gameId']
            h,a=(g[k]['teamName'] for k in ('homeTeam','awayTeam'))
            if not h or not a:continue
            label=str(g.get('gameLabel') or '')+' '+str(g.get('seriesText') or '')
            areas=[area]
            if area==17 and re.search(r'\bNBA Finals\b',label,re.I):areas.append(18)
            if area==14 and re.search(r'\bNBA Cup\b',label,re.I):areas.append(15)
            if day==date(2026,12,11) and 'cup' in str(g.get('gameLabel','')+' '+g.get('info','')).lower():uid='nba-cup-26-final';area=15;areas=[15]
            source='https://www.nba.com/game/'+g['gameId']
            yield event(uid,h+' – '+a,g['gameTimeUtc'],source,areas,'Basketball','NBA '+g['seasonType'],home=h,away=a,season=g['seasonYear'],description=g.get('gameLabel') or '')


# Official public NBA schedule feed, independent of the HTML games page.
def nba_feed():
    url="https://cdn.nba.com/static/json/staticData/scheduleLeagueV2_1.json"
    league=json.loads(fetch(url))['leagueSchedule']
    year=int(league['seasonYear'][:4])
    for day in league['gameDates']:
        for g in day['games']:
            gid=str(g['gameId'])
            area={'001':13,'002':14,'003':19,'004':17,'005':16,'006':15}.get(gid[:3])
            if not area:continue
            h,a=g['homeTeam'],g['awayTeam']
            if not h.get('teamId') or not a.get('teamId'):continue
            home=' '.join(filter(None,[h.get('teamCity'),h.get('teamName')]))
            away=' '.join(filter(None,[a.get('teamCity'),a.get('teamName')]))
            if not home or not away:continue
            raw=g.get('gameDateTimeUTC')
            if not raw:continue
            start=datetime.fromisoformat(raw.replace('Z','+00:00'))
            if start.tzinfo is None:continue
            label=' '.join(str(g.get(k) or '') for k in ('gameLabel','gameSubLabel','seriesText'))
            areas=[area]
            if area==17 and re.search(r'\bNBA Finals\b',label,re.I):areas.append(18)
            if area==14 and re.search(r'\bNBA Cup\b',label,re.I):areas.append(15)
            uid=f"nba-{year}-{int(gid[-5:])}" if area==14 else 'nba-game-'+gid
            yield event(uid,home+' – '+away,start.isoformat(),url,areas,'Basketball','NBA',home=home,away=away,season=league['seasonYear'],location=', '.join(filter(None,[g.get('arenaName'),g.get('arenaCity')])),description=label.strip())

_previous_extra_jobs=extra_jobs
def extra_jobs(today):
    return {**_previous_extra_jobs(today),'NBA offizieller JSON-Spielplan':nba_feed}


# Independent public scoreboard fallback. Only concrete scheduled matchups.
def nba_espn(day):
    url="https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates="+day.strftime('%Y%m%d')+"&limit=100"
    payload=json.loads(fetch(url))
    for g in payload.get('events',[]):
        season=g.get('season',{})
        typ=season.get('type')
        area={1:13,2:14,3:17}.get(typ)
        if not area:continue
        for match in g.get('competitions',[]):
            teams={t['homeAway']:t for t in match.get('competitors',[]) if t.get('homeAway') in ('home','away')}
            if len(teams)!=2:continue
            h,a=(teams[k]['team'].get('displayName') for k in ('home','away'))
            if not h or not a:continue
            label=' '.join(str(n.get('headline','')) for n in match.get('notes',[]))
            areas=[area]
            if re.search(r'play.in',label,re.I):areas=[16]
            if re.search(r'NBA Finals',label,re.I):areas=[17,18]
            if re.search(r'NBA Cup',label,re.I):areas.append(15)
            raw=match.get('date') or g.get('date')
            if not raw:continue
            start=datetime.fromisoformat(raw.replace('Z','+00:00'))
            if start.tzinfo is None:continue
            venue=match.get('venue') or {}
            yield event('espn-nba-'+str(g['id']),h+' – '+a,start.isoformat(),url,areas,'Basketball','NBA',home=h,away=a,location=venue.get('fullName',''),description=label)
