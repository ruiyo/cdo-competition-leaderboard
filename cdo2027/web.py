"""Only rendered, allowlisted public files are served."""
import csv, io, json, html, os, tempfile, re
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit
from ranking import LABELS
from pathlib import Path

def write(path,content):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile('w',encoding='utf8',dir=path.parent,delete=False,newline='') as f:
        f.write(content)
    os.replace(f.name,path)

def esc(x):
    return html.escape('—' if x is None else str(x))

def page(title,body,refresh=False):
    return '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'''+('<meta http-equiv="refresh" content="120">' if refresh else '')+'''<title>CDO 2027 | '''+esc(title)+'''</title><style>
body{margin:4vw;font:16px/1.55 system-ui;color:#173047;background:#f5f8fa}h1{font-size:clamp(26px,4vw,40px);letter-spacing:-1px;line-height:1.2}a{color:#006960;font-weight:600}nav{display:flex;gap:22px;flex-wrap:wrap}p{color:#455a6b}.wrap{overflow:auto;background:white;border-radius:12px;border:1px solid #d6dfe6;margin:18px 0}table{border-collapse:collapse;white-space:nowrap;width:100%;font-variant-numeric:tabular-nums}td,th{padding:12px;text-align:right;border-bottom:1px solid #e5ebef}th{background:#153649;color:white}td:nth-child(2),th:nth-child(2){position:sticky;left:0;text-align:left}td:nth-child(2){background:#fff}td:nth-child(3){color:#07675c;font-weight:bold}tr:hover td{background:#edf8f6}summary{cursor:pointer;font-weight:600}.warn{color:#8e4502}</style><body>'''+body+'</body></html>'

def table(headers,rows):
    return '<div class="wrap"><table><thead><tr>'+''.join('<th>'+esc(c)+'</th>' for c in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+esc(v)+'</td>' for v in row)+'</tr>' for row in rows)+'</tbody></table></div>'

def publish(dest,data):
    track=data['phase'];folder=dest/track
    status='Provisional' if data['provisional'] else 'Final'
    title=track.title()+' · '+status+' standings'
    rows=data['rows']
    header=['Rank','Team','Points','Valid / 28','Wins']+LABELS
    points=[];fitness=[]
    for r in rows:
        name=r['team_name']+(' (reference)' if r['is_baseline'] else '')
        points.append([r['rank'],name,r['total_points'],r['valid_functions'],r['first_place_functions']]+[r['functions'][f]['points'] for f in LABELS])
        fitness.append([r['rank'],name]+[r['functions'][f]['fitness'] for f in LABELS])
    stream=io.StringIO();writer=csv.writer(stream);writer.writerow(header)
    for row in points:
        writer.writerow(["'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v for v in row])
    body='<nav><a href="../index.html">CDO 2027</a><a href="leaderboard.csv">Download CSV</a><a href="leaderboard.json">JSON</a></nav><h1>'+title+'</h1>'
    body+='<p>Updated '+esc(data['updated'])+' · '+str(sum(not r['is_baseline'] for r in rows))+' teams</p>'
    if data['pending_count']:body+='<p class="warn">Pending or under review: '+str(data['pending_count'])+'. Results may change.</p>'
    body+='<p>Both runs must qualify. Higher total points win. Ties use valid functions, then wins including shared wins. Reference entries are excluded.</p>'
    body+=table(header,points) if rows else '<p>No completed entries yet.</p>'
    body+='<details><summary>Eligible mean Fitness · lower is better</summary>'+table(['Rank','Team']+LABELS,fitness)+'</details>'
    write(folder/'leaderboard.json',json.dumps(data,ensure_ascii=False,allow_nan=False))
    write(folder/'leaderboard.csv','\ufeff'+stream.getvalue())
    write(folder/'index.html',page(title,body,data['provisional']))
    links=''.join('<a href="'+s+'/index.html">'+s.title()+' standings →</a>' for s in ('validation','test') if (dest/s/'index.html').exists())
    write(dest/'index.html',page('Points','<h1>CDO 2027 · '+status+' standings</h1><nav>'+links+'</nav>',data['provisional']))

def serve(dest,port):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            name=urlsplit(self.path).path.strip('/')
            if not name or name in ('validation','test','final','final/validation','final/test'):
                if name and not urlsplit(self.path).path.endswith('/'):
                    self.send_response(301);self.send_header('Location','/'+name+'/');self.end_headers();return
                name=(name+'/' if name else '')+'index.html'
            if not re.fullmatch(r'(?:final/)?(?:index\.html|(?:validation|test)/(?:index\.html|leaderboard\.(?:json|csv)))',name):
                return self.send_error(404)
            path=dest/name
            if not path.resolve().is_relative_to(dest.resolve()) or not path.is_file():return self.send_error(404)
            raw=path.read_bytes()
            self.send_response(200)
            self.send_header('Content-Type',{'.html':'text/html','.csv':'text/csv','.json':'application/json'}[path.suffix]+'; charset=utf-8')
            self.send_header('Content-Length',str(len(raw)));self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(raw)
        def log_message(self,*a):pass
    return ThreadingHTTPServer(('127.0.0.1',port),Handler)
