"""CDO 2027 background synchronization. Python 3.10+, standard library."""
import argparse, hashlib, json, os, sys, time, tempfile, threading
from pathlib import Path
from collections import defaultdict
from datetime import datetime,timezone
from client import Client, Diagnostic
from ranking import LABELS, rank, require, timestamp, validate_reports
from progress import previews
from review import review, check_field
from web import publish, serve

HOME=Path(__file__).resolve().parent
BASELINES={'a187213f07a908202735de4aa2be2b0eccae898ef1ad636f86d3814aaeb975a2':'CCSA-DES',
           'a76c0f94d29d0d6e99aabb1402cf797d09558b15560ca0a254b47b8ac7b9fecc':'MASOIE'}

def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def save(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile('w',dir=path.parent,delete=False,encoding='utf8') as f:
        json.dump(obj,f,ensure_ascii=False,allow_nan=False,indent=2)
    os.replace(f.name,path)

def detail(exc):
    if isinstance(exc,Diagnostic):return str(exc)
    if isinstance(exc,RuntimeError) and str(exc).startswith('HTTP '): return str(exc)
    if type(exc)==ValueError and len(str(exc))<105 and '://' not in str(exc):return str(exc)
    return type(exc).__name__

def get_reports(api,children,folder,track,refresh):
    reports={}; missing=[]; paths={}; labels={}
    for child in children:
        i=int(child['id'])
        task=child.get('task')
        labels[i]=task.get('name') if isinstance(task,dict) else None
        key=hashlib.sha256(json.dumps([child.get(k) for k in ('started_when','scores','task_id','created_when')],sort_keys=True).encode()).hexdigest()
        path=folder/f'{i}.json'
        paths[i]=(path,key)
        try:
            item=read(path) if not refresh else {}
        except (OSError,ValueError): item={}
        if item.get('key')==key: reports[i]=item['report']
        else: missing.append(i)
    if missing:
        for i,r in api.reports(missing):
            require(i in missing and i not in reports,'Unexpected child ID')
            reports[i]=r
    require(len(reports)==28,'Missing reports')
    by_label={}
    for i,r in reports.items():
        f=r['display_label']
        require(labels[i] in (None,'',f) and f not in by_label,'Child task mismatch')
        by_label[f]=r
    validate_reports(by_label,track)
    for i in missing:
        path,key=paths[i];save(path,dict(key=key,report=reports[i]))
    return by_label

def identity(owner,root,teams,override):
    if owner in override:
        name=override[owner]
        require(isinstance(name,str) and name.strip(),'Invalid team override')
        return 'org:'+name,name
    org=root.get('organization')
    if isinstance(org,dict):org=org.get('name')
    if isinstance(org,str) and org.strip():return 'org:'+org,org
    orgs=teams.get(owner)
    if not isinstance(orgs,list) or len(orgs)>1:return None
    if orgs: return 'org:'+orgs[0],orgs[0]
    return 'user:'+owner,owner

def internal_window(now,begin):
    return (begin is not None and now < begin and
            os.getenv('CDO_RANKING_MODE','').strip().lower() in ('','internal'))

def snapshot(api,track,options,ov,private,refresh=False,final=False):
    internal=track=='validation' and not final and options.get('internal') is True
    creator,phase,teams,items=api.discover(track,options)
    pid=phase['id']; work=private/track/str(pid)
    begin=timestamp(phase['start']) if phase.get('start') else None
    now=datetime.now(timezone.utc)
    if track=='test' and options.get('official_start'):
        require(begin is not None,'Missing Test start')
        # Organizer trial windows must not turn practice submissions into official entries.
        begin=max(begin,timestamp(options['official_start']))
        if now>=begin and options.get('auto_internal'):
            require(options.get('require_public') is True,'Repeat with publication check')
    upcoming=bool(begin and now<begin)
    if options.get('auto_internal'):
        internal=not final and (upcoming if track=='test' else internal_window(now,begin))
    end=timestamp(phase['end']) if phase.get('end') else None
    if final:require(begin and end and datetime.now(timezone.utc)>=end,'Phase has not ended')
    require(not begin or not end or begin<end,'Invalid phase dates')
    roots={str(r['id']):r for r in items if r.get('parent') is None}
    groups=defaultdict(list)
    for r in items:
        if r.get('parent') is not None:groups[str(r['parent'])].append(r)
    require(set(groups)<=set(roots),'Orphan children; retry')
    replacements=ov.get('replacements',{})
    require(len(set(replacements.values()))==len(replacements) and not set(replacements)&set(replacements.values()),'Invalid retry mapping')
    for orig,new in replacements.items():
        require(orig in roots and new in roots and roots[orig]['owner']==roots[new]['owner'],'Invalid retry owner or ID')
    refs=ov.get('references',{})
    if track=='test' and begin:
        refs={sid:name for sid,name in refs.items() if not upcoming and sid in roots
              and timestamp(roots[sid]['created_when'])>=begin}
    active=[]; audit=[]; needs=[]; by_team=defaultdict(list); baselines={}
    for sid,original in sorted(roots.items(),key=lambda kv:(timestamp(kv[1]['created_when']),int(kv[0]))):
        if sid in replacements.values() or sid in ov.get('ignore',[]) or original.get('is_specific_task_re_run'):
            audit.append(dict(root=sid,state='ignored_or_retry'));continue
        rid=replacements.get(sid,sid)
        root=roots[rid];owner=root['owner']; created=timestamp(original['created_when'])
        record=dict(root=sid,actual=rid,owner=owner,created=created.isoformat(),status=root['status'])
        audit.append(record)
        # Pre-opening organizer runs need verification before we know their
        # algorithm. Never admit them as competitors or pending previews.
        early=bool(begin and created<begin and sid not in refs)
        if track=='test' and upcoming and not early:
            record['state']='outside_phase';continue
        if early:
            if (owner!=creator or original.get('is_soft_deleted')
                    or root.get('is_soft_deleted') or sid in ov.get('rejected',[])):
                record['state']='outside_phase';continue
        if sid not in refs and end and created>=end:
            record['state']='outside_phase';continue
        who=identity(owner,original,teams,ov.get('teams',{}))
        # Reserve the original team's slot before fetching any Test artifacts.
        if track=='test' and not early and sid not in refs and who and len(by_team[who[0]])>=3:
            record.update(team=who[0],state='over_quota');continue
        if sid in ov.get('rejected',[]) or root.get('is_soft_deleted'):
            record['state']='rejected'
        else:
            children=groups[rid]
            states=[str(c['status']).lower() for c in [root]+children]
            record['children']=len(children)
            if any(v in ('failed','cancelled','canceled') for v in states):
                record['state']='review_failed_or_cancelled'
            elif len(children)!=28 or any(v!='finished' for v in states):
                record['state']='pending'
            elif set(map(int,root.get('children') or []))!={c['id'] for c in children} or any(c.get('is_soft_deleted') for c in children):
                record['state']='review_child_list'
            else:
                try:
                    reports=get_reports(api,children,work/'cache'/rid,track,refresh or final)
                except Exception as e:
                    record.update(state='unresolved_report',error=detail(e))
                else:
                    digest=reports['F1']['source_tree_sha256']
                    if rid!=sid:
                        # Prefer the original signed-in organizer's verified artifacts.
                        prior=groups[sid]
                        expected=ov.get('retry_digests',{}).get(sid)
                        finished=[c for c in prior if str(c['status']).lower()=='finished']
                        if finished:
                            try:
                                from ranking import validate_batch
                                seen=set()
                                for child_id,report in api.reports([c['id'] for c in finished]):
                                    validate_batch({report['display_label']:report},track)
                                    seen.add(child_id)
                                    require(report['source_tree_sha256']==digest,'Different retry source')
                                require(seen=={c['id'] for c in finished},'Incomplete retry proof')
                                require(expected in (None,digest),'Unexpected source')
                                expected=digest
                            except Exception:
                                expected=None
                        if expected!=digest:
                            record['state']='review_retry_source'
                    issue=review(reports, rid in ov.get('approved_activity',[]))
                    if record.get('state')=='review_retry_source':
                        issue='review_retry_source'
                    if track=='test' and any(r.get('evaluation_version')!='1.1' for r in reports.values()):
                        issue='review_test_version'
                    record['version']=reports['F1'].get('evaluation_version','1.0')
                    record['completed_runs']=sum(s['run_status']=='complete' for r in reports.values() for s in r['seed_results'])
                    name=refs.get(sid) or (BASELINES.get(digest) if owner==creator else None)
                    if early and not name:
                        record['state']='outside_phase';continue
                    if name and issue:
                        record['state']=issue;needs.append(sid);continue
                    if name:
                        record['state']='reference'
                        baselines[name]=dict(team_name=name,team_id='reference:'+name,submission_id=sid,is_baseline=True,reports=reports)
                        continue
                    answers=original.get('fact_sheet_answers') or {}
                    if isinstance(answers,str):
                        try:answers=json.loads(answers)
                        except ValueError:answers={}
                    desc=answers.get('algorithm_description') if isinstance(answers,dict) else None
                    record['state']=issue or ('missing_description' if track=='test' and not (isinstance(desc,str) and desc.strip()) else 'complete')
        if early and record['state']!='unresolved_report':
            record['state']='outside_phase';continue
        if record['state']=='unresolved_report':
            needs.append(sid);continue
        if sid in refs:
            if record['state']!='rejected':needs.append(sid)
            continue
        if who is None:
            record['previous_state']=record['state'];record['state']='review_team';needs.append(sid);continue
        team,name=who
        record['team']=team
        attempts=by_team[team]
        if track=='test' and len(attempts)>=3:
            record['state']='over_quota';continue
        if track=='validation' and not final:
            if record['state'] in ('pending','review_failed_or_cancelled'):
                active.append((team,name,len(attempts)+1,owner==creator,root,children))
        attempts.append(None)
        if record['state']=='complete':
            attempts[-1]=dict(team_id=team,team_name=name,submission_id=sid,reports=reports)
        elif record['state'] not in ('rejected','missing_description'):
            needs.append(sid)
    selected=[next(s for s in reversed(seq) if s) for seq in by_team.values() if any(seq)]
    if track=='test' and upcoming:
        require(not selected,'Unexpected participant before Test')
    testing_ids=set()
    if internal:
        for name in BASELINES.values():
            if name not in baselines:continue
            entry=baselines.pop(name)
            entry.update(team_id='internal:'+name,is_baseline=False)
            selected.append(entry)
            testing_ids.add(entry['team_id'])
    check_field(track,selected+list(baselines.values()))
    window=dict(start=begin.isoformat() if begin else None,end=end.isoformat() if end else None)
    save(work/'audit.json',dict(phase_id=pid,phase_window=window,records=audit,unresolved=needs,selected=[r['submission_id'] for r in selected]))
    if final:require(not needs,'Unresolved submissions; see audit.json')
    if any(a.get('state')=='unresolved_report' for a in audit):
        raise ValueError('Incomplete score download; previous page preserved; check audit.json')
    progress=previews(api,active,selected,BASELINES,internal)
    rows=rank(selected,list(baselines.values()))
    for row in rows:
        if row['team_id'] in testing_ids:row['internal_baseline']=True
        sid=row['submission_id']
        if row.get('internal_baseline') or row['is_baseline']:
            row['algorithm_name']=row['team_name']
        else:
            answers=roots[sid].get('fact_sheet_answers') or {}
            if isinstance(answers,str):
                try:answers=json.loads(answers)
                except ValueError:answers={}
            public=answers.get('public_algorithm_name') if isinstance(answers,dict) else None
            label=ov.get('algorithms',{}).get(sid,public)
            row['algorithm_name']=label.strip()[:80] if isinstance(label,str) and label.strip() else None
        del row['submission_id'],row['team_id']
    return dict(phase=track,phase_id=pid,closed=bool(end and now>=end),updated=datetime.now(timezone.utc).isoformat(timespec='seconds'),
                upcoming=upcoming,opens_at=window['start'],closes_at=window['end'],
                internal=internal,provisional=not final,pending_count=len(needs),rows=rows,progress=progress)

def main():
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['check','once','watch','final'])
    p.add_argument('--track',choices=['validation','test'])
    p.add_argument('--refresh',action='store_true')
    p.add_argument('--serve',action='store_true')
    a=p.parse_args()
    from portal import C
    cfg=read(HOME/'config.json') if (HOME/'config.json').exists() else dict(publish_dir='public',interval_seconds=900,tracks={t:C[t] for t in ('validation','test')})
    if os.getenv('TEST_ID','').strip() not in ('','0') and 'test' in cfg['tracks']:
        cfg['tracks']['test']['competition_id']=int(os.environ['TEST_ID'])
    if 'test' in cfg['tracks']:
        cfg['tracks']['test'].setdefault('official_start',C['test']['start'])
    if os.getenv('TEST_PHASE') and 'test' in cfg['tracks']:
        cfg['tracks']['test']['phase_id']=int(os.environ['TEST_PHASE'])
    dest=(HOME/cfg['publish_dir']).resolve()
    private=HOME/'private'
    require(not HOME.is_relative_to(dest) and not dest.is_relative_to(private.resolve()),'Separate the public directory')
    tracks={k:v for k,v in cfg['tracks'].items() if v.get('competition_id') and (not a.track or k==a.track)}
    require(tracks and set(tracks)<=set(('validation','test')),'Set competition_id in config.json')
    token=os.getenv('CODABENCH_API_TOKEN','').strip()
    if not token:
        import getpass
        token=getpass.getpass('Codabench token (hidden): ').strip()
    require(token,'Missing API token')
    api=Client(token)
    if a.serve:
        require(a.action=='watch','Use watch --serve')
        server=serve(dest,int(cfg['port']))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        print('Local preview http://127.0.0.1:'+str(server.server_port)+'/',flush=True)
    while True:
        failed=False
        for track,options in tracks.items():
            try:
                if a.action=='check':
                    _,ph,teams,items=api.discover(track,options)
                    print(track,'phase',ph['id'],'participants',len(teams),'roots',sum(r.get('parent') is None for r in items),'start',ph['start'],'end',ph['end']);continue
                ov=(read(HOME/'overrides.json') if (HOME/'overrides.json').exists() else json.loads(os.getenv('CDO_OVERRIDES') or '{}')).get(track,{})
                data=snapshot(api,track,options,ov,private,a.refresh,a.action=='final')
                publish(dest if a.action!='final' else dest/'final',data)
                print(data['updated'],track,'phase',data['phase_id'],'rows',len(data['rows']),'pending/review',data['pending_count'],flush=True)
            except Exception as e:
                print(track,'ERROR',detail(e),file=sys.stderr,flush=True);failed=True
        if a.action!='watch':return int(failed)
        time.sleep(max(30,int(cfg['interval_seconds'])))
if __name__=='__main__':
    try:sys.exit(main())
    except KeyboardInterrupt:pass
    except Exception as e:sys.exit(detail(e))
