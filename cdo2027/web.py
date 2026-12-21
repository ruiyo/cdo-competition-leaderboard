"""Only rendered, allowlisted public files are served."""
import csv, io, json, os, tempfile, re
from design import update_pages
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit
from ranking import LABELS,METRICS
from pathlib import Path

def write(path,content):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile('w',encoding='utf8',dir=path.parent,delete=False,newline='') as f:
        f.write(content)
    os.replace(f.name,path)

def publish(dest,data):
    track=data['phase'];folder=dest/track
    rows=data['rows']
    header=['Rank','Team','Points','Valid / 28','Wins']+LABELS
    extra=[(f,i,k) for f in LABELS for i in range(2) for k in METRICS] if track=='validation' else []
    header += [f"{f}_run{i+1}_{'cost_per_node' if k=='cost' else k}" for f,i,k in extra]
    header.append('Algorithm')
    points=[]
    for r in rows:
        name=r['team_name']+(' (reference)' if r['is_baseline'] else '')
        points.append([r['rank'],name,r['total_points'],r['valid_functions'],r['first_place_functions']]+[r['functions'][f]['points'] for f in LABELS])
        points[-1].extend(r['functions'][f].get('runs',[{},{}])[i].get(k) for f,i,k in extra)
        points[-1].append(r.get('algorithm_name') or '')
    stream=io.StringIO();writer=csv.writer(stream);writer.writerow(header)
    for row in points:
        writer.writerow(["'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v for v in row])
    write(folder/'leaderboard.json',json.dumps(data,ensure_ascii=False,allow_nan=False))
    write(folder/'leaderboard.csv','\ufeff'+stream.getvalue())
    for path,markup in update_pages(dest):
        write(path,markup)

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
