"""Self-contained public leaderboard layout. No external assets or private context."""
import math
from datetime import datetime, timezone
from html import escape

from ranking import LABELS,METRICS

def icon(name):
    shapes={
      'nodes':'<path d="m6 16 6-11 6 11H6Zm6-11v14"/><g fill="currentColor" stroke="none"><circle cx="12" cy="5" r="3.6"/><circle cx="5" cy="17" r="3.6"/><circle cx="19" cy="17" r="3.6"/><circle cx="12" cy="12" r="2"/></g>',
      'rules':'<path d="M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14"/>',
      'link':'<path d="M6 18 18 6M7 6h11v11"/>',
      'time':'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
      'teams':'<circle cx="9" cy="8" r="3.5"/><path d="M2 20v-1a7 5 0 0 1 14 0v1M16 5a3.4 3.4 0 0 1 0 6.5M18 15q4 1 4 5"/>',
      'functions':'<path d="M3 12h9M5 21c6 0 3-18 10-18h1M13 13l7 7m0-7-7 7"/>',
      'pending':'<path d="M5 3h14M5 21h14M7 3v4c0 2 3 4 5 5-2 1-5 3-5 5v4M17 3v4c0 2-3 4-5 5 2 1 5 3 5 5v4"/>',
      'download':'<path d="M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4"/>',
      'code':'<path d="m7 7-5 5 5 5M17 7l5 5-5 5M14 4l-4 16"/>',
      'close':'<path d="m6 6 12 12M6 18 18 6"/>',
      'search':'<circle cx="10" cy="10" r="6.7"/><path d="m15 15 6 6"/>',
      'bars':'<path d="M4 20V10h4v10m2 0V4h4v16m2 0v-7h4v7M2 20h20"/>',
    }
    return '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">'+shapes[name]+'</svg>'

def surface():
    # Curved mesh illustrating a distributed optimization landscape.
    def point(i,j):
        x=i*12+j*2.4
        y=112+j*5.6+36*math.sin(i*.13+j*.1)-89*math.exp(-((i-34+j*.32)/8.4)**2)*math.cos(j*.105)+20*math.cos(i*.21-j*.16)
        return f'{x:.1f},{y:.1f}'
    grid=[]
    for j in range(32):
        grid.append('<polyline points="'+' '.join(point(i,j) for i in range(65))+'" opacity="'+str(round(.68-.015*j,2))+'"/>')
    for i in range(65):
        grid.append('<polyline opacity=".24" points="'+' '.join(point(i,j) for j in range(32))+'"/>')
    for i in range(0,64,3):
        for j in range(0,29,4):
            x,y=point(i,j).split(',')
            grid.append(f'<circle cx="{x}" cy="{y}" r="1.25" fill="#78edd7" stroke="none"/>')
    for i,j in [(12,8),(23,16),(29,4),(37,8),(45,12),(53,4),(58,20)]:
        x,y=point(i,j).split(',')
        grid.append(f'<g transform="translate({x} {y})"><circle r="11" fill="#51fdd5" fill-opacity=".15"/><circle r="4" fill="#b3fff0" stroke="#68f2d6"/></g>')
    return '<svg class="surface" aria-hidden="true" viewBox="0 0 760 320" fill="none" stroke="#43cdb7" stroke-width=".85">'+''.join(grid)+'</svg>'

def num(x):
    if x is None:return '—'
    return str(int(x)) if int(x)==x else str(x)

def summary(row):
    valid=row['valid_functions']
    return (f'<td class="points">{num(row["total_points"])}</td><td><span class="meter"><i style="width:{valid/28*100:.2f}%"></i></span>{valid}<small> / 28</small></td>'
            f'<td>{num(row["first_place_functions"])}</td>')

def metric(value,key):
    if value is None:return '—'
    over=(key=='disagreement' and value>=.001) or (key=='cost' and value>3000000)
    fmt='.6e' if key=='disagreement' else ',.2f' if key=='cost' else ',d'
    shown=format(value,fmt)
    if key=='cost' and value>3000000 and shown=='3,000,000.00':shown=str(value)
    if key=='disagreement' and value<.001 and float(shown)>=.001:shown=str(value)
    return f'<span class="{"over" if over else "reading"}" title="{value}">{shown}</span>'

def peaks(row):
    values=[run for d in row['functions'].values() for run in d.get('runs',[]) if run]
    return ''.join('<td>'+metric(max((v[k] for v in values),default=None),k)+'</td>'
                   for k in ('disagreement','cost'))

def run_cells(d):
    runs=d.get('runs',[{},{}])
    return ''.join('<td>'+'<br>'.join(metric(run.get(key),key) for run in runs)+'</td>' for key in METRICS)

def diagnostics(rows):
    lines=[]
    for row in rows:
        team=escape(row['team_name'])
        if row['is_baseline']:team+=' <span class="ref">Reference</span>'
        for f in LABELS:
            d=row['functions'][f]
            status='Eligible' if d['eligible'] else 'Ineligible'
            lines.append(f'<tr><td>{f}</td><td>{team}</td><td>Run 1<br>Run 2</td>{run_cells(d)}<td>{status}</td></tr>')
    return ('<div class="scroll measurements" tabindex="0"><table aria-label="Final metrics by function"><thead><tr>'
            '<th>Task</th><th>Team</th><th>Run</th><th>Final consensus error D</th><th>Communication / node</th>'
            '<th>System cost</th><th>Eligibility</th></tr></thead><tbody>'+''.join(lines)+'</tbody></table></div>')

def leaderboard(rows,mode,metrics=False):
    if mode==3:return diagnostics(rows)
    heads=['Rank','Team']+(['Points','Valid functions','Wins'] if mode==0 else LABELS)
    if metrics and mode==0:heads+=['Max final D','Max cost / node']
    lines=[]
    for row in rows:
        rank=row['rank']
        team=escape(row['team_name'])
        if row['is_baseline']: team+=' <span class="ref">Reference</span>'
        cells=f'<td><span class="place p{rank}">{num(rank)}</span></td><td>{team}</td>'
        if mode==0:cells+=summary(row)+(peaks(row) if metrics else "")
        else:
            for f in LABELS:
                rec=row['functions'][f]
                v=rec['points' if mode==1 else 'fitness']
                shown=num(v) if mode==1 or v is None else format(v,'.6g')
                cells+=f'<td title="{f} · {num(v)}">{shown}</td>'
        lines.append('<tr>'+cells+'</tr>')
    return ('<div class="scroll" tabindex="0"><table aria-label="'+['Overall standings','Points by function','Mean fitness by function'][mode]+'"><thead><tr>'+''.join('<th scope="col">'+h+'</th>' for h in heads)+'</tr></thead><tbody>'+''.join(lines)+'</tbody></table></div>')

EMPTY='''<svg class="emptyart" viewBox="0 0 156 94" aria-hidden="true">
<ellipse cx="78" cy="81" rx="70" ry="8" fill="#eff5f7"/>
<g stroke="#81c7bf" stroke-width="1.5" fill="#fff"><path d="M16 63L37 34L58 43L78 14L107 30L128 19L142 50" fill="none" stroke-dasharray="3 4"/>
<circle cx="16" cy="63" r="3"/><circle cx="37" cy="34" r="4"/><circle cx="58" cy="43" r="3"/><circle cx="107" cy="30" r="4"/><circle cx="128" cy="19" r="3"/><circle cx="142" cy="50" r="3"/></g>
<g stroke-width="1.5"><rect x="33" y="53" width="30" height="27" rx="4" fill="#d8f4ef" stroke="#69b8ad"/><rect x="63" y="35" width="31" height="45" rx="4" fill="#0c9388" stroke="#087e76"/><rect x="94" y="61" width="30" height="19" rx="4" fill="#e3ebf4" stroke="#9bb4cc"/></g>
<circle cx="78" cy="15" r="13" fill="#def8f2"/><path d="M78 6l2.7 5.5 6.1.9-4.4 4.3 1 6-5.4-2.9-5.4 2.9 1-6-4.4-4.3 6.1-.9z" fill="#099487"/>
</svg>'''

CSS="""
.panel .tabs{flex-wrap:wrap;row-gap:12px}
.over{color:#ae3519;background:#ffede7;border-radius:4px;font-weight:650}
.measurements td,.live td{line-height:1.7;font-variant-numeric:tabular-nums}
.measurements :is(td,th):first-child{position:sticky;left:0;z-index:1;width:58px;padding:10px}
.measurements th:first-child{z-index:4}
.measurements :is(td,th):nth-child(2){left:58px;min-width:92px}
.measurements td,.measurements th{padding:12px 16px}

.live p,#delay{font-size:13px;color:#50657b;line-height:1.6;margin-top:9px}
#delay{background:#fff1ce;color:#794607;padding:10px 16px;border-radius:9px}
.live summary{cursor:pointer;padding:18px 24px;border-top:1px solid #dde6ee;font-size:14px;overflow-wrap:anywhere}
.live summary>*{margin-right:14px;line-height:2}.live summary b{color:#077d71}
.live progress{accent-color:#078d80;width:96px}.live summary:hover{background:#f3fbfa}
.live :is(td,th):nth-child(2){left:auto}.live :is(td,th):first-child{position:sticky;left:0;z-index:1}.live th:first-child{z-index:4}

*{box-sizing:border-box}body{margin:0;background:#f4f7fa;color:#132940;font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;font-variant-numeric:tabular-nums}
a,button,input{color:inherit;font:inherit}button,a{cursor:pointer;text-decoration:none}button{border:0;background:none;padding:0}svg{width:18px;height:18px;flex:none}a,button,.flex{display:inline-flex;align-items:center;gap:8px}a:hover,button:hover{color:#087d73}button:focus-visible,a:focus-visible,input:focus-visible,.scroll:focus-visible{outline:3px solid #3cbdb0;outline-offset:2px}
.shell{max-width:1160px;width:91%;margin:auto}.between{display:flex;align-items:center;justify-content:space-between;gap:16px}header{background:white}header .shell{height:72px}.brand{font-size:21px;font-weight:750;letter-spacing:-.8px;gap:10px}.brand b{color:#09877a;font-weight:650}.logo{width:36px;height:36px;display:grid;place-items:center;background:#0b887e;color:white;border-radius:11px}.logo svg{height:27px;width:27px}nav{display:flex;gap:26px;font-size:14px;font-weight:550;color:#455871}
.hero{position:relative;overflow:hidden;background:radial-gradient(ellipse at 82% 98%,#125561,transparent 60%),linear-gradient(117deg,#0c1d37,#112f47);color:#fff}.surface{position:absolute;width:clamp(690px,59%,1120px);height:auto;right:-3%;top:50%;transform:translateY(-51%);mask-image:linear-gradient(90deg,transparent,#000 35%);opacity:.93}
.copy{position:relative;padding:48px 0 91px}.kicker{font-size:12px;color:#70ebd4;font-weight:650;letter-spacing:1.75px;text-transform:uppercase}.kicker:before{content:"";display:inline-block;background:#55d5bf;width:23px;height:2px;vertical-align:middle;margin-right:10px}
h1,h2,h3,p{margin:0}h1{font-size:clamp(34px,4vw,54px);font-weight:650;letter-spacing:-.045em;line-height:1.13;margin:11px 0 18px}.meta{display:flex;gap:16px;align-items:center;color:#d0dce9;font-size:13px}.status{border:1px solid #587187;border-radius:20px;padding:3px 11px;background:#ffffff0b;font-size:12px;color:#ecf3fa;font-weight:500}.meta svg{width:15px}.metrics,.panel{border-radius:17px;background:white;border:1px solid #e0e8ef;box-shadow:0 5px 16px #162f4606}.metrics{position:relative;margin-top:-49px;display:grid;grid-template-columns:repeat(3,1fr);padding:23px 0;box-shadow:0 8px 26px #1027410a}.metric{display:flex;align-items:center;gap:16px;padding:0 10%}.metric+.metric{border-left:1px solid #e2eaf0}.metric>span{display:grid;place-items:center;width:46px;height:46px;border-radius:13px;background:#e3f7f2;color:#087e73}.metric:nth-child(2)>span{color:#4566b3;background:#edf2fd}.metric:last-child>span{background:#fff4e4;color:#ad6310}.metric svg{width:23px;height:23px}.metric strong{display:block;font-size:27px;line-height:1.15;letter-spacing:-1px}.metric p{margin-top:3px;color:#5b6c81;font-size:13px}
.panel{margin-top:26px;overflow:hidden}.tools{padding:24px 28px}h2{font-size:22px;letter-spacing:-.7px}.actions{display:flex;gap:9px}.actions a,.actions label{border:1px solid #d9e3ed;border-radius:8px;font-size:13px;font-weight:550;padding:9px 13px;min-height:38px}.actions svg{width:16px;height:16px}.actions a:hover{background:#eff9f8}.actions a:first-of-type{color:#087c71;border-color:#a9d8d0;background:#f3fcfa}.actions label{color:#718096}.actions input{width:130px;border:none;font-weight:400;color:#16304a}
.tabs{display:flex;gap:26px;padding:0 28px;border-bottom:1px solid #dde6ee}.tabs button{border-bottom:3px solid transparent;margin-bottom:-1px;padding:0 1px 13px;font-size:14px;color:#5e7188;font-weight:550}.tabs button[aria-pressed=true]{border-color:#078d80;color:#077d71}.scroll{overflow:auto;max-height:64vh}table{border-spacing:0;width:100%;white-space:nowrap;text-align:right;font-size:14px}td,th{padding:17px 28px;border-bottom:1px solid #e8edf3}th{background:#f7f9fc;font-size:12px;letter-spacing:.35px;color:#50657b;font-weight:600;position:sticky;top:0;z-index:2}tr:last-child td{border-bottom:none}td{background:white}td:first-child,th:first-child{width:92px;text-align:center}td:nth-child(2),th:nth-child(2){text-align:left;position:sticky;left:0;max-width:34vw;white-space:normal;overflow-wrap:anywhere;font-weight:600}th:nth-child(2){z-index:3}tbody tr:hover td{background:#f3fbfa}.points{color:#087e74;font-size:16px;font-weight:700}.meter{display:inline-block;vertical-align:middle;width:72px;height:6px;background:#e7edf1;border-radius:6px;margin-right:12px}.meter i{display:block;background:#20ac99;border-radius:6px;height:100%}small,.ref{color:#64758a}.ref{display:inline-block;font-size:11px;background:#eef2f7;border-radius:6px;padding:2px 6px}.place{font-weight:650;display:inline-grid;place-items:center;width:28px;height:28px;border-radius:8px}.p1{color:#996000;background:#fff0cb}.p2{background:#e8eff6;color:#4a6281}.p3{background:#fcece1;color:#a55322}
.empty{text-align:center;padding:32px 20px 46px}.emptyart{width:145px;height:88px}h3{font-size:19px;letter-spacing:-.4px;margin:8px 0 5px}.empty p,.note,footer{font-size:14px;color:#607187}.note{padding:12px 28px;font-size:13px;background:#fafcfd}.empty p{max-width:435px;margin:auto}footer{padding:23px 0 36px;font-size:12px}.empty a{margin-top:18px;font-weight:600;font-size:14px;color:#087b71}dialog{border:0;border-radius:18px;max-width:min(490px,92vw);padding:28px;color:#152b43}dialog::backdrop{background:#071e36a6}dialog p{margin:15px 0 0;color:#486078}dialog button{padding:7px} [hidden]{display:none!important}
@media(max-width:850px){.surface{right:-25%;opacity:.55}.metric{gap:10px;padding:0 7%}td,th{padding:15px}.meter{display:none}.tools{padding:20px}.tabs{padding:0 20px}.actions input{width:92px}}
@media(max-width:620px){header .shell{height:60px}.brand{font-size:18px;gap:7px}.logo{width:30px;height:30px}.logo svg{width:22px}nav{font-size:13px;gap:13px}nav svg{display:none}.surface{opacity:.38;right:-310px;top:62%}.copy{padding:34px 0 72px}.kicker{font-size:10px}h1{max-width:310px;font-size:38px;margin:10px 0 15px}.meta{gap:8px;font-size:11px;flex-wrap:wrap}.status{font-size:11px;padding:2px 7px}.meta svg{display:none}.metrics{padding:16px 0;margin-top:-37px}.metric{display:block;text-align:center;padding:0 2px}.metric>span{width:30px;height:30px;margin:0 auto 6px;border-radius:9px}.metric svg{width:17px}.metric strong{font-size:22px}.metric p{font-size:11px}.panel{margin-top:16px}.tools{padding:17px 14px;gap:9px;flex-wrap:wrap}h2{font-size:19px}.actions{gap:5px;flex-wrap:wrap}.actions a,.actions label{font-size:12px;padding:7px 9px;min-height:33px}.actions svg{width:14px}.tabs{padding:0 14px;gap:18px}.tabs button{font-size:12px;padding-bottom:10px}.empty{padding:24px 16px 32px}.empty p,.note{font-size:13px}.note{padding:12px 14px}footer{flex-wrap:wrap;gap:6px!important}td,th{padding:11px 9px;font-size:12px}th:nth-child(2),td:nth-child(2){min-width:84px}td:first-child,th:first-child{width:46px}.points{font-size:14px}.shell{width:92%}}
"""

JS="""
const delay=document.querySelector('#delay');
if(delay.dataset.active==='1' && Date.now()-Date.parse(delay.dataset.time)>1800000)delay.hidden=false;
try {
 const boxes=[...document.querySelectorAll('.live details')];
 const key='open:'+location.pathname;
 const saved=JSON.parse(sessionStorage.getItem(key)||'[]');
 for(const box of boxes){
   box.open=saved.includes(box.querySelector('strong').textContent);
   box.ontoggle=()=>sessionStorage.setItem(key,JSON.stringify(boxes.filter(b=>b.open).map(b=>b.querySelector('strong').textContent)));
 }
} catch {}

const panels=document.querySelectorAll('section[data-view]'), buttons=document.querySelectorAll('.tabs button'), search=document.querySelector('input');
function choose(i){
 panels.forEach((p,n)=>p.hidden=i!==n);
 buttons.forEach((b,n)=>b.setAttribute('aria-pressed',i===n?'true':'false'));
}
buttons.forEach((b,i)=>b.onclick=()=>choose(i));
if(search)search.oninput=()=>panels.forEach(p=>{
 let n=0;
 p.querySelectorAll('tbody tr').forEach(r=>{
 r.hidden=!r.cells[1].textContent.toLowerCase().includes(search.value.trim().toLowerCase());
 if(!r.hidden)n++;
 });
 p.querySelector('.nomatch').hidden=n>0;
});
const modal=document.querySelector('dialog');
document.querySelector('#rules').onclick=()=>modal.showModal();
modal.querySelector('button').onclick=()=>modal.close();
"""

def live(data):
    if not data.get('progress'):return ''
    cards=[]
    for row in data['progress']:
        name=escape(str(row['team_name']))+f" · #{row['attempt']}"
        if row['reference']:name+=' · Reference'
        lines=[]
        for f,d in row['functions'].items():
            fitness='—' if d.get('fitness') is None else format(d['fitness'],'.7g')
            lines.append(f'<tr><td>{f}</td><td>{escape(d["status"])}</td><td>{fitness}</td><td>Run 1<br>Run 2</td>{run_cells(d)}<td>{num(d.get("points"))}</td></tr>')
        cards.append(f"""<details><summary><strong>{name}</strong>
<span>{row['status']} · {row['finished']}/28 finished</span>
<progress value="{row['verified']}" max="28"></progress>
<span>{row['verified']} verified · {row['valid']} eligible · {row['failed']} failed</span>
<b>{num(row['points'])} preview pts</b></summary>
<div class="scroll"><table><thead><tr><th>Task</th><th>Status</th><th>Mean Fitness</th><th>Run</th><th>Final consensus error D</th><th>Communication / node</th><th>System cost</th><th>Preview pts</th></tr></thead>
<tbody>{''.join(lines)}</tbody></table></div></details>""")
    field="test" if data.get("internal") else "official"
    return f"""<section class="panel live"><div class="tools"><h2>Evaluation progress</h2>
<p>One row per pending attempt. Expand for verified results. Each run must meet D &lt; 0.001 and cost per node ≤ 3,000,000. Highlighted values exceed the allowed range.
Preview points compare each entry with the current {field} field, excluding its previous result. They do not affect standings.</p></div>"""+''.join(cards)+'</section>'

def render(data,root,tracks):
    rows=data['rows'];track=data['phase'];title=track.title()+' leaderboard'
    prefix=track+'/' if root else ''
    home='./index.html' if root else '../index.html'
    internal=data.get('internal',False)
    rule='MASOIE and CCSA-DES compete separately during internal testing. Scores are unofficial.' if internal else 'Reference baselines are excluded.'
    status='Internal test' if internal else 'Provisional' if data['provisional'] else 'Final'
    stamp=datetime.fromisoformat(data['updated'].replace('Z','+00:00')).astimezone(timezone.utc).strftime('%d %b %Y, %H:%M UTC')
    meta='<meta http-equiv="refresh" content="120">' if data['provisional'] else ''
    url='https://www.codabench.org/competitions/18987/' if track=='validation' else 'https://www.codabench.org/'
    base='./' if root else '../'
    nav=''.join(f'<a href="{base}{t}/index.html">{t.title()}</a>' for t in tracks if t!=track)
    metrics=''.join(f'<div class="metric"><span>{icon(key)}</span><div><strong>{v}</strong><p>{label}</p></div></div>' for key,v,label in [
        ('teams',sum(not r['is_baseline'] for r in rows),'Ranked teams'),('functions',28,'Functions'),('pending',data['pending_count'],'Pending entries')])
    search=f'<label class="flex">{icon("search")}<input type="search" placeholder="Find team" aria-label="Find team"></label>' if rows else ''
    tabs='';views=''
    if rows:
        metrics_enabled=track=='validation'
        more=['Consensus &amp; communication'] if metrics_enabled else []
        intro='Max final D and cost per node are separate maxima across completed runs, including ineligible results. See Consensus &amp; communication for both runs.' if metrics_enabled else ''
        hint=['Each function shows both runs. D &lt; 0.001 and cost per node ≤ 3,000,000 are required in each run. System cost counts messages plus transmitted individuals. Highlighted values fail a constraint. A dash means unavailable.'] if metrics_enabled else []
        tabs='<div class="tabs">'+''.join(f'<button aria-pressed="{str(i==0).lower()}">{n}</button>' for i,n in enumerate(['Overall','Function points','Fitness']+more))+'</div>'
        for i,n in enumerate([intro,'Points per function · An ineligible result earns 0 points.','Mean Fitness of two qualifying runs · Lower is better. A dash indicates an ineligible result.']+hint):
            note=f'<p class="note">{n}</p>' if n else ''
            views+='<section data-view'+(' hidden' if i else '')+'>'+note+leaderboard(rows,i,metrics_enabled)+'<p hidden class="empty nomatch">No matching teams.</p></section>'
    else:
        msg='Entries are being evaluated or reviewed.' if data['pending_count'] else 'Teams will appear here once their results for all 28 functions have been verified.'
        views=f'<section class="empty">{EMPTY}<h3>Awaiting verified results</h3><p>{msg}</p><a href="{url}">View competition {icon("link")}</a></section>'
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">{meta}<title>{title} · CDO 2027</title><style>{CSS}@media(max-width:620px){{nav{{flex-wrap:wrap;justify-content:flex-end;gap:5px 12px}}.brand{{white-space:nowrap}}header .shell{{min-height:64px;height:auto;padding:10px 0}}.metric p{{font-size:11px}}.tabs{{gap:13px}}.actions{{max-width:100%}}.actions input{{width:80px}}.actions label{{min-width:0}}}}</style></head>
<body><header><div class="shell between"><a class="brand" href="{home}"><span class="logo">{icon("nodes")}</span><span>CDO <b>2027</b></span></a>
<nav>{nav}<button id="rules">{icon('rules')} Scoring rules</button><a href="{url}">Codabench {icon("link")}</a></nav></div></header>
<main><div class="hero">{surface()}<div class="shell copy"><div class="kicker">CDO Competition 2027</div><h1>{title}</h1>
<div class="meta"><span class="status">{status}</span><span class="flex">{icon('time')} Updated {stamp}</span></div></div></div>
<div class="shell"><section aria-label="Competition statistics" class="metrics">{metrics}</section>
<p hidden id="delay" data-time="{escape(data['updated'])}" data-active="{int(data['provisional'])}">Sync delayed · Last successful update was over 30 minutes ago. Results may be incomplete.</p>
{'<p class="note"><b>Internal test</b> · MASOIE and CCSA-DES earn points after all 28 reports are verified. These standings are unofficial.</p>' if internal else ''}
{live(data)}<div class="panel"><div class="tools between"><h2>Standings</h2><div class="actions">{search}<a href="{prefix}leaderboard.csv" download>{icon('download')} CSV</a><a href="{prefix}leaderboard.json">{icon('code')} JSON</a></div></div>
{tabs}{views}</div>
<footer class="between"><span>CDO 2027 · Competition standings</span><span>{'Scheduled sync every 15 minutes' if data['provisional'] else 'Final results'}</span></footer></div></main>
<dialog aria-labelledby="how"><div class="between"><h2 id="how">Scoring rules</h2><button aria-label="Close">{icon('close')}</button></div>
<p><b>Eligibility.</b> Both runs must have total disagreement below 0.001 and average communication cost per node at most 3,000,000.</p>
<p><b>Function points.</b> Eligible teams rank by mean Fitness, lowest first. With <i>m</i> eligible teams, rank <i>r</i> earns <i>m − r + 1</i> points. Ties share the average rank. Ineligible teams earn zero on that function.</p>
<p><b>Overall.</b> Higher total points across 28 functions win. Ties are resolved by valid functions, then wins including joint wins. Remaining ties share a rank. {rule}</p></dialog>
<script>{JS}</script></body></html>'''

def update_pages(dest):
    import json
    data={t:json.loads((dest/t/'leaderboard.json').read_text(encoding='utf8')) for t in ['validation','test'] if (dest/t/'leaderboard.json').exists()}
    for track,d in data.items():
        yield dest/track/'index.html',render(d,False,data)
    yield dest/'index.html',render(next(iter(data.values())),True,data)
