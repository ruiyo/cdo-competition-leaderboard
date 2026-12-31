"""Build the eight public pages in a fresh directory. Never copy private exports."""
import os,json,sys,tempfile,shutil
from pathlib import Path
from datetime import datetime, timezone
from client import Client, Diagnostic
from sync import snapshot
from web import publish, fingerprint
from portal import C, TRACKS, PAGES, instant, ROOT

def blank(track,now,error=False):
    start=C[track]['start']
    return dict(phase=track,updated=now.isoformat(),upcoming=now<instant(start),
                opens_at=start,closed=now>=instant(C['end']),provisional=True,
                unavailable=error,internal=False,rows=[],progress=[],pending_count=0)

def build(api,tracks,overrides,out):
    if out.exists():raise ValueError('Expected fresh output directory')
    now=datetime.now(timezone.utc)
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        failures=[];results={}
        for name,options in tracks.items():
            try:
                options=dict(options)
                if name=='test' and options.get('auto_internal'):
                    # Never expose a private participant feed. Before opening, only
                    # verified organizer baselines can pass the snapshot filter.
                    options['require_public']=now>=instant(options['official_start'])
                ov=overrides.get(name,{})
                approved=ov.get('approved_final_sha256') if name=='test' else None
                data=snapshot(api,name,options,ov,tmp/'private',final=bool(approved))
                if approved and fingerprint(data)!=approved:
                    raise ValueError('Approved standings changed; recheck before publication')
                if name=='test' and now<instant(C['test']['start']):
                    if not data.get('internal') or not data['upcoming']:
                        data=blank(name,now)
                    elif datetime.now(timezone.utc)>=instant(C['test']['start']):
                        raise ValueError('Rebuild at phase transition')
                    else:
                        print('Test internal sync OK: 28 tasks, organizer allowlist only; verified baselines:',len(data['rows']))
                if data.get('internal'):
                    for row in data['rows']:
                        if row.get('internal_baseline'):
                            print(name,'internal baseline',row['team_name'],'rank',row['rank'],'valid',row['valid_functions'],'points',row['total_points'])
                if name!='test' or not data['upcoming']:
                    print(name,'published rows prepared:',len(data['rows']),'pending or review:',data['pending_count'])
                results[name]=data
            except Exception as e:
                if overrides.get(name,{}).get('approved_final_sha256'):raise
                failures.append(name)
                print('::warning::'+name+' sync failed: '+type(e).__name__)
        if not results:raise ValueError('All active feeds failed; keep previous deployment')
        site=tmp/'site'
        for name in TRACKS:
            publish(site,results.get(name) or blank(name,now,name in failures or now>=instant(C[name]['start'])))
        allowed={str(Path(p)/'index.html') for p in PAGES}|{t+'/'+f for t in TRACKS for f in ('index.html','leaderboard.json','leaderboard.csv')}
        allowed.update({'network.svg','portal.css','ieee-cec-2027.webp'})
        allowed.update('downloads/'+n for n in ('starting-kit.zip','participant-guide.pdf','python-sdk.zip','cpp-sdk.zip','CEC2027_CDO_MASOIE.zip','CEC2027_CDO_CCSA-DES.zip','CEC2027_CDO_CPP_Example.zip','CEC2027_CDO_Python_Example.zip'))
        if {p.relative_to(site).as_posix() for p in site.rglob('*') if p.is_file()}!=allowed:raise ValueError('Unexpected output')
        shutil.copytree(site,out)

def main():
    token=os.environ.get('CODABENCH_API_TOKEN','').strip()
    if not token:sys.exit('Missing CODABENCH_API_TOKEN in Actions secrets')
    tracks={'validation':dict(C['validation'],auto_internal=True)}
    test_id=os.getenv('TEST_ID','').strip()
    if test_id!='0':
        tracks['test']=dict(auto_internal=True,official_start=C['test']['start'],
                            competition_id=int(test_id or C['test']['competition_id']),
                            phase_id=int(os.getenv('TEST_PHASE') or '0') or None)
    build(Client(token),tracks,json.loads(os.getenv('CDO_OVERRIDES') or '{}'),ROOT/'public')

if __name__=='__main__':
    try:main()
    except Diagnostic as exc:sys.exit(str(exc))
    except Exception as exc:sys.exit('Build stopped: '+type(exc).__name__+'. Review locally with the private organizer tool.')
