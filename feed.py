"""Pinterest auto-publish feeds (RSS 2.0). Each run releases the day's new pins; Pinterest reads the feeds itself.
Runs daily from icarus-site-rebuild.sh before the commit. Only unused gallery photos; one release per day.
usage: feed.py   writes pinterest/{calendars,art,shirts}.xml + pins/<id>-f<n>.jpg   state: data/feed.json"""
import csv,json,html,re,datetime as dt
from email.utils import format_datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from xml.sax.saxutils import escape
from PIL import Image,ImageDraw
import numpy as np,pins as P
R=Path(__file__).resolve().parent;S=R/'data/feed.json';O=R/'pinterest';O.mkdir(exist_ok=True);now=dt.datetime.now(ZoneInfo('America/New_York'));day=now.date().isoformat()
FEEDS={'calendars':('calendar',1,'2027 art calendars'),'art':('art',2,'Classical art prints'),'shirts':('apparel',3,'Mythology and history shirts')}
st=json.loads(S.read_text()) if S.exists() else {'day':'','items':[]};link={r['id']:r['link'] for r in csv.DictReader(open(R/'catalog.csv'))}
L=json.loads((R/'data/listings.json').read_text());tags={str(k):v for k,v in ((d['id'],d.get('tags') or []) for d in json.loads(Path('/root/icarus-site-data.json').read_text()))} if Path('/root/icarus-site-data.json').exists() else {}
def pin(photo,name,kicker,path):  # light layout, distinct from the December pins
    W,H=P.W,P.H;im=Image.new('RGB',(W,H),P.PAPER);d=ImageDraw.Draw(im);s=max(W/photo.width,1080/photo.height);p=photo.resize((round(photo.width*s),round(photo.height*s)),Image.LANCZOS);x,y=(p.width-W)//2,(p.height-1080)//2;im.paste(p.crop((x,y,x+W,y+1080)),(0,420))
    P.tracked(d,(W/2,100),kicker.upper(),P.font('JosefinSans[wght].ttf',26,600),(140,104,48),7);f=P.fit(d,name,'CormorantGaramond[wght].ttf',600,880,88,58);ln=P.wrap(d,name,f,880)[:2];y=250 if len(ln)==1 else 205
    for l in ln:d.text((W/2,y),l,font=f,fill=P.INK,anchor='ms');y+=int(f.size*1.05)
    P.tracked(d,(W/2,378),'ICARUS PRINT CO.',P.font('CormorantGaramond[wght].ttf',30,600),(120,108,92),8);im.save(path,'JPEG',quality=86,optimize=True,progressive=True)
def usable(kind,n,im):
    if kind=='art' and n not in (2,3):return False
    a=np.asarray(im.resize((60,60)),'f4');white=(a.min(2)>243).mean();return white<.45 or kind=='calendar'  # skip plain cut-outs
if st['day']!=day:
    used={(x['id'],x['n']) for x in st['items']};count={}
    for x in st['items']:count[x['id']]=count.get(x['id'],0)+1
    for feed,(kind,q,_) in FEEDS.items():
        if kind=='calendar' and now.date()>dt.date(2027,1,20):continue
        pool=[p for p in L if P.classify(p['title'])==kind and str(p['id']) in link and 'printable' not in p['title'].lower() and not any(w in p['title'].lower() for w in P.SEASONAL)]
        pool.sort(key=lambda p:(count.get(p['id'],0),-((p.get('favs') or 0)*5+(p.get('views') or 0))));got=0
        for p in pool:
            if got==q:break
            for n in range({'calendar':2,'art':2,'apparel':1}[kind],len(p['images'])):
                if (p['id'],n) in used:continue
                im=P.get(p['images'][n]['full'])
                if not usable(kind,n,im):continue
                t,desc,kick,_=P.copy(dict(p,tags=tags.get(str(p['id']),[])),kind,1);name=re.sub(r'^2027\s+','',html.unescape(p['title'].split('|')[0]).strip());kick='Graphic tee' if kick=='Comfort Colors tee' else kick
                desc=desc.replace('A thoughtful gift for art, history and book lovers. ','').replace('Vintage-style graphic','Graphic').replace('Graphic t-shirt for','Graphic tee for')
                f=f"{p['id']}-f{n}.jpg";pin(im,name,kick,P.OUT/f);st['items'].append(dict(id=p['id'],n=n,feed=feed,title=t,desc=desc,link=link[str(p['id'])],img=f'{P.SITE}/pins/{f}',size=(P.OUT/f).stat().st_size,at=now.isoformat()));used.add((p['id'],n));got+=1;break
    st['day']=day;S.write_text(json.dumps(st,indent=1,ensure_ascii=False))
for feed,(_,_,name) in FEEDS.items():
    x=[f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>Icarus Print Co. - {name}</title><link>{P.SITE}/</link><description>{name} from Icarus Print Co.</description>']
    for i in [i for i in st['items'] if i['feed']==feed][-60:][::-1]:x.append(f"<item><title>{escape(i['title'])}</title><link>{i['link']}?pin={i['n']}</link><guid isPermaLink=\"false\">{i['id']}-{i['n']}</guid><pubDate>{format_datetime(dt.datetime.fromisoformat(i['at']))}</pubDate><description>{escape(i['desc'])}</description><enclosure url=\"{i['img']}\" length=\"{i['size']}\" type=\"image/jpeg\"/></item>")
    (O/f'{feed}.xml').write_text('\n'.join(x)+'\n</channel></rss>\n')
print(day,len(st['items']),'pins in feeds',[(i['feed'],i['title'][:50],i['n']) for i in st['items'] if i['at'][:10]==day])
