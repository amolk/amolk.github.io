#!/usr/bin/env python3
"""Build Dispatches from the Tails from the released stories in tails/stories into public/singularity/dispatches-from-the-tails/.
Usage: python3 tails/build.py"""
import json,glob,re,html,os,math
from urllib.parse import urlparse
from sentences import split as sentences
ROOT=os.path.dirname(os.path.abspath(__file__))
OUT=os.path.join(os.path.dirname(ROOT),'public','singularity','dispatches-from-the-tails')
os.makedirs(OUT,exist_ok=True)
CFG=json.load(open(os.path.join(ROOT,'config.json')))
VIS=json.load(open(os.path.join(ROOT,'data','visuals.json'))) if os.path.exists(os.path.join(ROOT,'data','visuals.json')) else {}
AUD=json.load(open(os.path.join(ROOT,'data','audio.json'))) if os.path.exists(os.path.join(ROOT,'data','audio.json')) else {}

def inline(s):
    s=html.escape(s,quote=False)
    s=re.sub(r'\*\*(.+?)\*\*',r'<strong>\1</strong>',s)
    s=re.sub(r'(?<!\w)\*(?!\s)(.+?)(?<!\s)\*(?!\w)',r'<em>\1</em>',s)
    s=re.sub(r'(?<!\w)_(?!\s)(.+?)(?<!\s)_(?!\w)',r'<em>\1</em>',s)
    return s
def md(block):
    out=[]
    for para in re.split(r'\n\s*\n',block.strip()):
        lines=[l for l in para.split('\n') if l.strip()]
        if not lines: continue
        if all(l.lstrip().startswith('- ') for l in lines):
            out.append('<ul>'+''.join('<li>'+inline(l.lstrip()[2:])+'</li>' for l in lines)+'</ul>')
        elif len(lines)==1 and re.fullmatch(r'\*\*[^*]+\*\*',lines[0].strip()):
            out.append('<h3><span class="s">'+inline(lines[0].strip()[2:-2])+'</span></h3>')
        else:  # one span per sentence, for the read-along highlight
            out.append('<p>'+' '.join('<span class="s">'+inline(x)+'</span>' for x in sentences(' '.join(lines)))+'</p>')
    return ''.join(out)
def parse(p):
    t=open(p,encoding='utf-8').read()
    m=re.match(r'---\n(.*?)\n---\n(.*)',t,re.S)
    meta={}
    for l in m.group(1).split('\n'):
        if ':' in l:
            k,v=l.split(':',1); v=v.strip()
            meta[k.strip()]=v[1:-1] if len(v)>1 and v[0]==v[-1] and v[0] in '"\'' else v
    body=m.group(2)
    parts=re.split(r'^### ',body,flags=re.M)
    meta['body']=md(parts[0])
    meta['words']=len(re.findall(r'\w+',parts[0]))
    meta['valence']=meta.get('valence','').lower().split()[0].strip(',;')
    for sec in parts[1:]:
        title,_,rest=sec.partition('\n'); title=title.strip()
        items=[l.strip()[2:] for l in rest.split('\n') if l.strip().startswith('- ')]
        if title=='How we got here':
            meta['howL']=[dict(zip(('d','t'),[x.strip() for x in i.split(':',1)])) if ':' in i else {'d':'','t':i} for i in items]
        if title=='By the numbers':
            meta['numsL']=[dict(zip(('n','t'),[x.strip() for x in i.split(':',1)])) if ':' in i else {'n':'','t':i} for i in items]
        if title=='What 2026 got wrong':
            meta['wrongT']=' '.join(rest.split())
    qs=[]
    for para in re.split(r'\n\s*\n',parts[0]):
        if para.count('"')%2: continue
        qs+=re.findall(r'(?:^|(?<=[\s(]))"([^"]{60,240}?)"(?=[\s,.;:)]|$)',para)
    qs=[re.sub(r',$','.',q.strip()) for q in qs]
    meta['pull']=max(qs,key=len) if qs else ''
    paras=[p.strip() for p in re.split(r'\n\s*\n',parts[0]) if p.strip() and not p.strip().startswith('**')]
    meta['excerpt']=' '.join(paras[0].split())[:420] if paras else ''
    meta['mins']=max(1,round(meta['words']/230))
    return meta

stories=[]
for p in sorted(glob.glob(os.path.join(ROOT,'stories','*.md'))):
    s=parse(p); s['tale']=int(s['tale'])
    v=VIS.get(s['id'],{})
    s['caption']=v.get('caption',''); s['chart']=v.get('chart'); s['speed']=v.get('speed',0); s['outcome']=v.get('outcome',0)
    try: s['rar']=int(s['odds'].split()[-1].replace(',',''))
    except: s['rar']=10
    for k in ('tail','odds','source'): s.pop(k,None)
    s['img']=os.path.exists(os.path.join(OUT,'images',s['id']+'.jpg'))
    s['audio']=AUD.get(s['id'],{}).get('seconds',0)  # the MP3s live in R2, so audio.json is the record
    s['marks']=AUD.get(s['id'],{}).get('marks',[]) if s['audio'] else []  # start time of each body sentence
    s['qend']=AUD.get(s['id'],{}).get('opening',{}).get('seconds',0) if s['audio'] else 0  # where the opening question ends and the headline begins
    wf=os.path.join(ROOT,'data','words',s['id']+'.json')  # word start times for the cinematic mode (words.py)
    s['words']=1 if s['audio'] and os.path.exists(wf) else 0
    if s['words']:
        os.makedirs(os.path.join(OUT,'words'),exist_ok=True)
        open(os.path.join(OUT,'words',s['id']+'.json'),'w',encoding='utf-8').write(open(wf,encoding='utf-8').read())
    eng=AUD.get(s['id'],{}).get('engine')
    s['credit']={'maya2':'Read by AI voices from Maya Research (Maya2)','elevenlabs':'Read by AI voices from ElevenLabs'}.get(eng,'Read by AI voices on Fish Audio')
    if eng in ('maya2','elevenlabs') and AUD[s['id']].get('opening'):  # the question is read by a Fish Audio voice
        s['credit']+=' and Fish Audio'
    stories.append(s)
stories.sort(key=lambda s:s['tale'])
try: UP=json.load(open(os.path.join(ROOT,'data','upcoming.json')))
except FileNotFoundError: UP=[]
tpl=open(os.path.join(ROOT,'template.html'),encoding='utf-8').read()
URL=CFG['url'].rstrip('/')+'/'
def esc(x): return html.escape(str(x),quote=True)
def page(story,base):
    meta={'total':CFG['total'],'start':CFG['start'],'base':base,'audio':CFG.get('audio_base',''),'story':story['id'] if story else None,'upcoming':UP,
          'chimes':sorted(f[:-4] for f in os.listdir(os.path.join(OUT,'jingles')) if f.startswith('chime') and f.endswith('.mp3'))}  # rotated by dispatch number
    data=json.dumps({'stories':stories,'meta':meta},ensure_ascii=False).replace('</','<\\/')
    if story:
        title=f"{story['headline']} · Dispatches from the Tails"
        desc=f"Dispatch {story['tale']}. {story['outlet']}, {story['report_date'][:4]}. {story['dek']}"
        img=URL+'images/'+story['id']+'.jpg'; url=URL+story['id']+'/'
    else:
        title='Dispatches from the Tails'; desc=CFG['intro']
        last=stories[-1] if stories else None
        img=URL+'images/'+last['id']+'.jpg' if last else ''; url=URL
    M=[f'<meta name="description" content="{esc(desc)}">',f'<link rel="canonical" href="{esc(url)}">',
       '<meta property="og:type" content="article">',f'<meta property="og:site_name" content="Dispatches from the Tails">',
       f'<meta property="og:title" content="{esc(title)}">',f'<meta property="og:description" content="{esc(desc)}">',f'<meta property="og:url" content="{esc(url)}">',
       f'<meta property="og:image" content="{esc(img)}">','<meta property="og:image:width" content="1400"><meta property="og:image:height" content="933">',
       '<meta name="twitter:card" content="summary_large_image">',f'<meta name="twitter:title" content="{esc(title)}">',f'<meta name="twitter:description" content="{esc(desc)}">',f'<meta name="twitter:image" content="{esc(img)}">',
       f'<link rel="alternate" type="application/rss+xml" title="Dispatches from the Tails" href="{esc(URL)}feed.xml">']
    out=tpl.replace('{{TITLE}}',esc(title)).replace('{{META}}','\n'.join(M)).replace('{{INTRO}}',esc(CFG['intro'])).replace('{{LEDE}}',re.sub(r'\bsingularity\b','<a class="sg" href="/singularity/">singularity</a>',esc(CFG.get('lede','')))).replace('{{RANGE}}',esc(CFG['range'])).replace('/*DATA*/null',data).replace('{{GA}}',(lambda g:(f'<script async src="https://www.googletagmanager.com/gtag/js?id={g}"></script><script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag(\'js\',new Date());gtag(\'config\',\'{g}\');</script>' if g else ''))(CFG.get('ga_id','')))
    return out
# The series root as an absolute path ("/singularity/dispatches-from-the-tails/"): every page uses the same base,
# so the reader can move between /<root>/<id>/ paths without reloading and still find images, words and audio.
BASE=urlparse(URL).path
open(os.path.join(OUT,'index.html'),'w',encoding='utf-8').write(page(None,BASE))
for s in stories:
    d=os.path.join(OUT,s['id']); os.makedirs(d,exist_ok=True)
    open(os.path.join(d,'index.html'),'w',encoding='utf-8').write(page(s,BASE))
# RSS
def enclosure(s):
    if not s['audio']: return ''
    return f'<enclosure url="{CFG.get("audio_base") or URL+"audio/"}{s["id"]}.mp3" length="{AUD[s["id"]]["bytes"]}" type="audio/mpeg"/>'
from email.utils import format_datetime
import datetime
items=''.join(f"<item><title>{esc('Dispatch '+str(s['tale'])+': '+s['headline'])}</title><link>{URL}{s['id']}/</link><guid>{URL}{s['id']}/</guid><pubDate>{format_datetime(datetime.datetime.fromisoformat(s['published']+'T07:00:00-08:00'))}</pubDate><description>{esc(s['dek'])}</description>{enclosure(s)}</item>" for s in reversed(stories))
open(os.path.join(OUT,'feed.xml'),'w',encoding='utf-8').write(f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>Dispatches from the Tails</title><link>{URL}</link><description>{esc(CFG["intro"])}</description>{items}</channel></rss>')
print(len(stories),'tales built')
