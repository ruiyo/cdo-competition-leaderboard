"""Stateless Pages build. Never persist raw results outside the ephemeral runner."""
import os,json,sys,tempfile,shutil
from pathlib import Path
from client import Client,Diagnostic
from datetime import datetime, timezone
from sync import snapshot

def internal_window(now):
    # Fail closed at the originally scheduled competition start.
    return (os.getenv('CDO_RANKING_MODE','').strip().lower() in ('','internal')
            and now < datetime(2027,1,15,tzinfo=timezone.utc))

from web import publish

def build(api,tracks,overrides,out):
    if out.exists():
        raise ValueError('Expected fresh output directory')
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        for name,options in tracks.items():
            data=snapshot(api,name,options,overrides.get(name,{}),tmp/'private')
            if data['progress']:
                print('Progress entries:',len(data['progress']),'finished:',sum(p['finished'] for p in data['progress']),
                      'verified:',sum(p['verified'] for p in data['progress']),'failed:',sum(p['failed'] for p in data['progress']))
            if data.get('internal'):
                for row in data['rows']:
                    if row.get('internal_baseline'):
                        print('Internal baseline',row['team_name'],'rank',row['rank'],'valid',row['valid_functions'],'points',row['total_points'])
            publish(tmp/'site',data)
            print(name,'published rows prepared:',len(data['rows']),'pending or review:',data['pending_count'])
        allowed={'index.html'}|{name+'/'+file for name in tracks for file in ('index.html','leaderboard.json','leaderboard.csv')}
        site=tmp/'site'
        if {p.relative_to(site).as_posix() for p in site.rglob('*') if p.is_file()}!=allowed:
            raise ValueError('Unexpected output')
        shutil.copytree(site,out)

def main():
    token=os.environ.get('CODABENCH_API_TOKEN','').strip()
    if not token:sys.exit('Missing CODABENCH_API_TOKEN in Actions secrets')
    tracks={'validation':{'competition_id':18987,'phase_id':32132,'internal':internal_window(datetime.now(timezone.utc))}}
    if os.environ.get('TEST_ID','').strip() not in ('','0'):
        tracks['test']={'competition_id':int(os.environ['TEST_ID']),'phase_id':int(os.getenv('TEST_PHASE') or '0') or None}
    overrides=json.loads(os.getenv('CDO_OVERRIDES') or '{}')
    build(Client(token),tracks,overrides,Path(__file__).resolve().parent/'public')

if __name__=='__main__':
    try:main()
    except Diagnostic as exc:sys.exit(str(exc))
    except Exception as exc:sys.exit('Build stopped: '+type(exc).__name__+'. Review locally with the private organizer tool.')
