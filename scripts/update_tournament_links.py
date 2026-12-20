#!/usr/bin/env python3
"""Enriquece calendarios JSON con enlaces individuales verificados de Skermo.
No modifica rankings. Se ejecuta tras los scripts existentes en GitHub Actions.
"""
import argparse,json,re,unicodedata,urllib.parse,urllib.request
from pathlib import Path
from bs4 import BeautifulSoup
BASE={'regional':'https://app.skermo.org/calendar/public/FME?setLang=es','nacional':'https://app.skermo.org/calendar/public/RFEE?setLang=es'}
FILES={'regional':'regional-fme.json','nacional':'nacional-rfee.json'}
def norm(s):
 s=unicodedata.normalize('NFD',str(s or '').upper());return re.sub(r'[^A-Z0-9]+',' ',''.join(c for c in s if not unicodedata.combining(c))).strip()
def day(s):
 m=re.match(r'(\d{2})/(\d{2})/(\d{4})',str(s or ''));return m.group(0) if m else ''
def candidates(html,base):
 soup=BeautifulSoup(html,'html.parser');out=[]
 for row in soup.select('tr'):
  cells=row.find_all('td',recursive=False)
  if len(cells)<6:continue
  vals=[c.get_text(' ',strip=True) for c in cells]
  if not day(vals[0]):continue
  # Formato Skermo: fecha, nombre, arma, genero, categoria, modalidad
  if norm(vals[2])!='SABLE' or norm(vals[3])!='FEMENINO':continue
  link=cells[1].find('a',href=True)
  if not link:continue
  href=urllib.parse.urljoin(base,link['href'])
  parsed=urllib.parse.urlparse(href)
  if parsed.netloc!='app.skermo.org' or not re.fullmatch(r'detail\d+',parsed.fragment):continue
  out.append({'date':day(vals[0]),'name':vals[1],'category':norm(vals[4]),'modality':norm(vals[5]),'url':href})
 return out
def match(event,rows):
 # Solo coincidencia exacta de fecha, nombre y categoria; sin aproximaciones.
 name=norm(event.get('name'));date=day(event.get('date'))
 cats=[norm(x) for x in event.get('categories',[]) if x!='TODAS'] or [norm(event.get('category'))]
 matches=[r for r in rows if r['date']==date and norm(r['name'])==name and r['category'] in cats]
 # No elegir arbitrariamente si hay dos modalidades del mismo torneo.
 if len(matches)==1:return matches[0]
 if len(matches)>1:
  mod={'I':'INDIVIDUAL','E':'EQUIPOS'}.get(event.get('modality'),norm(event.get('modality')))
  narrowed=[r for r in matches if r['modality'].startswith(mod)] if mod else []
  if len(narrowed)==1:return narrowed[0]
 return None
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--data-dir',default='data');ap.add_argument('--html-dir',help='HTML local para pruebas sin red');args=ap.parse_args()
 folder=Path(args.data_dir)
 for scope,base in BASE.items():
  path=folder/FILES[scope]
  if not path.exists():print('No existe:',path);continue
  try:
   if args.html_dir:html=(Path(args.html_dir)/(scope+'.html')).read_text(encoding='utf-8')
   else:
    req=urllib.request.Request(base,headers={'User-Agent':'Mozilla/5.0 (compatible; EsgrimaCalendarLinks/1.0)'})
    with urllib.request.urlopen(req,timeout=30) as r:html=r.read().decode('utf-8','replace')
   rows=candidates(html,base)
   if not rows:print(scope,'sin filas verificables; JSON intacto');continue
   data=json.loads(path.read_text(encoding='utf-8'));matched=0
   for event in data.get('calendar',[]):
    found=match(event,rows)
    if found:
     event['event_url']=found['url'];event['event_link_status']='verified';matched+=1
    else:
     # No conservar enlaces específicos antiguos que no estén comprobados.
     event.pop('event_url',None);event['event_link_status']='unverified'
   path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
   print(scope,'enlaces verificados',matched,'de',len(data.get('calendar',[])))
  except Exception as e:print(scope,'error, JSON intacto:',type(e).__name__,str(e))
if __name__=='__main__':main()
