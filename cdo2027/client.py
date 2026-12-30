"""Read organizer metadata and score archives. No remote writes."""
import io, json, re, zipfile, urllib.request as http
from urllib.parse import urlencode, urlsplit
from urllib.error import HTTPError, URLError
import socket, ssl, http.client as protocol

class Diagnostic(RuntimeError):
    """Only static labels and numeric status codes may enter this error."""

def network_reason(e):
    cause = e.reason if isinstance(e,URLError) else e
    if isinstance(cause,ssl.SSLCertVerificationError):return 'TLS_CERT_VERIFY_FAILED'
    if isinstance(cause,ssl.SSLError):return 'TLS_HANDSHAKE_FAILED'
    if isinstance(cause,socket.gaierror):return 'DNS_LOOKUP_FAILED'
    if isinstance(cause,TimeoutError):return 'TIMEOUT'
    if isinstance(cause,ConnectionRefusedError):return 'CONNECTION_REFUSED'
    if isinstance(cause,protocol.RemoteDisconnected):return 'REMOTE_DISCONNECTED'
    if isinstance(cause,ConnectionResetError):return 'CONNECTION_RESET'
    if 'tunnel connection failed' in str(cause).lower():return 'PROXY_TUNNEL_FAILED'
    code=getattr(cause,'winerror',None) or getattr(cause,'errno',None)
    return 'NETWORK_ERROR'+(' code='+str(code) if type(code)==int else '')

def endpoint(url,auth):
    if not auth:return 'score_archive'
    path=urlsplit(url).path
    for k in ('competitions','participants','submissions'):
        if path.startswith('/api/'+k+'/'):
            if 'download_many_scoring_results' in path:return 'score_links'
            return k
    return 'api'

def http_reason(e):
    code=e.code
    hint={401:'CHECK_TOKEN',403:'CHECK_PERMISSION_OR_ACCESS',404:'CHECK_ID_OR_PATH',
          407:'PROXY_AUTH_REQUIRED',429:'RATE_LIMITED'}.get(code,'')
    if code==400:
        hint='BAD_REQUEST'
        try:
            error=json.loads(e.read(4096))
            if isinstance(error,dict):
                keys=[k for k in ('phase','competition','page','page_size','show_is_soft_deleted','pks','non_field_errors','detail') if k in error]
                if keys:hint+=' fields='+','.join(keys)
        except Exception:pass
    if 300<=code<400:hint='REDIRECT_BLOCKED'
    return ('HTTP '+str(code)+' '+hint).strip()

from ranking import require

class NoRedirect(http.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

class Client:
    def __init__(self,token):
        token=token.strip()
        if not token or not token.isascii() or not token.isprintable() or any(c.isspace() for c in token) or any(c in token for c in ('"', "'", "{", "}")):
            raise Diagnostic('TOKEN_FORMAT: paste only the token value without quotes or prefix')
        self.token=token
        self.opener=http.build_opener(NoRedirect)

    def request(self,url,auth=False,body=None):
        require(urlsplit(url).scheme=='https' and urlsplit(url).hostname,'HTTPS required')
        headers={}
        if auth:
            require(url.startswith('https://www.codabench.org/api/'),'Unexpected API origin')
            headers={'Authorization':'Token '+self.token,'Accept':'application/json'}
        data=None
        if body is not None:
            headers['Content-Type']='application/json'
            data=json.dumps(body).encode()
        stage=endpoint(url,auth)
        try:
            with self.opener.open(http.Request(url,data=data,headers=headers),timeout=90) as r:
                raw=r.read(64*1024*1024+1)
        except HTTPError as e:
            raise Diagnostic(stage+' '+http_reason(e)) from None
        except (OSError,protocol.HTTPException) as e:
            raise Diagnostic(stage+' '+network_reason(e)) from None
        if len(raw)>64*1024*1024:raise Diagnostic(stage+' RESPONSE_TOO_LARGE')
        if not auth:return raw
        try:return json.loads(raw)
        except (ValueError,UnicodeError):raise Diagnostic(stage+' NON_JSON_RESPONSE') from None

    def api(self,path,body=None):
        return self.request('https://www.codabench.org/api/'+path,True,body)

    def pages(self,path,**params):
        rows=[]; count=None
        for page in range(1,10001):
            data=self.api(path+'/?'+urlencode(dict(params,page_size=100,page=page)))
            require(isinstance(data,dict) and isinstance(data.get('results'),list),'Unexpected page format')
            if count is None: count=data['count']
            require(data['count']==count,'Data changed during paging; retry')
            rows.extend(data['results'])
            if not data.get('next'):
                require(len(rows)==count==len({r['id'] for r in rows}),'Incomplete or duplicate page')
                return rows
        raise ValueError('Page limit reached')

    def discover(self,track,options):
        cid=int(options['competition_id'])
        comp=self.api(f'competitions/{cid}/')
        require(comp['id']==cid and 'collaborators' in comp,'Organizer permissions required')
        if track=='test' and options.get('require_public') and comp.get('published') is not True:
            raise ValueError('Test visibility must be confirmed before automated publication')
        phases=comp['phases']
        if options.get('phase_id'):
            phases=[p for p in phases if p['id']==int(options['phase_id'])]
        require(len(phases)==1,'Choose phase_id for this competition')
        phase=phases[0]
        require(len(phase['tasks'])==28,'Expected 28 tasks')
        people=self.pages('participants',competition=cid)
        teams={p['username']:p.get('organizations') for p in people}
        rows=self.pages('submissions',phase=phase['id'],show_is_soft_deleted='true')
        require(all(int(r['phase'])==phase['id'] for r in rows),'Phase mismatch')
        return comp['created_by'],phase,teams,rows

    def reports(self,ids):
        links=self.api('submissions/download_many_scoring_results/',{'pks':ids})
        urls={}
        for item in links:
            m=re.match(r'^sco_res_(\d+)_',item['name'])
            require(m and int(m[1]) not in urls,'Malformed result links')
            urls[int(m[1])]=item['url']
        require(set(urls)==set(ids),'Missing scoring archive')
        for child in ids:
            yield child,extract(self.request(urls[child]))

def extract(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        def read(name):
            entries=[f for f in archive.infolist() if f.filename.split('/')[-1]==name]
            require(len(entries)==1 and entries[0].file_size<=4*1024*1024,'Invalid scoring archive')
            return json.loads(archive.read(entries[0]))
        report=read('task_report.json')
        require(read('scores.json')==report['scores'],'Inconsistent scoring archive')
        return report
