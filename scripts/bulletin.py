"""Store only timestamped headlines and active game states from NBA.com."""
from datetime import datetime,timezone,timedelta
from sources import next_props,BERLIN
from refresh import write,read
def collect():
    now=datetime.now(timezone.utc)
    url="https://www.nba.com/games?date="+now.astimezone(BERLIN).date().isoformat()
    props=next_props(url)
    items=props['headlines']['headlines']['items']
    news=[{'title':i['title'],'url':i['permalink'],'date':i['date']} for i in items if i['permalink'].startswith('https://www.nba.com/') and i.get('date')]
    live=[]
    for module in props['gameCardFeed']['modules']:
        for card in module.get('cards',[]):
            g=card.get('cardData',{})
            if g.get('gameStatus')==2:
                live.append({'title':g['awayTeam']['teamName']+' – '+g['homeTeam']['teamName'],'score':str(g['awayTeam']['score'])+' : '+str(g['homeTeam']['score']),'url':'https://www.nba.com/game/'+g['gameId']})
    write('bulletin.json',{'checked':now.isoformat(),'news':news,'live':live})
if __name__=='__main__':
    try:collect()
    except Exception as exc:
        print("NBA-Nachrichten und Spielstände: "+str(exc))
        if not read('bulletin.json',{}):write('bulletin.json',{'checked':None,'news':[],'live':[]})
