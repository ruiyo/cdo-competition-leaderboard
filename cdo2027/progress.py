"""Validation-only previews. No submission identifiers or raw reports leave the runner."""
import math
from ranking import LABELS,validate_batch

def state(item):
    v=str(item.get('status','')).lower()
    if v in ('failed','cancelled','canceled'):return 'Failed'
    if v=='finished':return 'Verifying'
    if v in ('running','scoring','preparing','processing'):return 'Running'
    return 'Pending'

def previews(api,active,selected,baselines):
    result=[]
    for team,name,attempt,creator,root,children in reversed(active):
        labels={}
        for child in children:
            task=child.get('task')
            f=task.get('name') if isinstance(task,dict) else None
            if f in LABELS:labels[child['id']]=f
        if len(set(labels.values()))!=len(labels) or any(c.get('is_soft_deleted') for c in children):
            continue
        details={f:{'status':'Pending'} for f in LABELS}
        for c in children:
            if c['id'] in labels:details[labels[c['id']]]['status']=state(c)
        ids=[c['id'] for c in children if state(c)=='Verifying']
        reports={}
        if ids:
            def collect(batch):
                for i,r in api.reports(batch):
                    f=r['display_label']
                    if i not in ids or f!=labels.get(i,f) or f in reports:raise ValueError()
                    validate_batch({f:r},'validation')
                    reports[f]=r
            try:
                collect(ids)
            except (ValueError,KeyError,TypeError):
                for i in ids:
                    if labels.get(i) in reports:continue
                    try:collect([i])
                    except Exception:continue
            except Exception:
                # Downloads may lag behind Finished. Retry on the next snapshot.
                print('Preview incomplete: waiting for verified reports')
            if len({r['source_tree_sha256'] for r in reports.values()})>1:
                reports={}
        ref=baselines.get(next(iter(reports.values()))['source_tree_sha256']) if creator and reports else None
        points=0
        for f,r in reports.items():
            seeds=r['seed_results']
            ok=r['function_eligible']
            value=r['valid_fitness']
            score=None if ref else 0
            if ok and not ref:
                # Hypothetically replace this team's official entry only.
                rivals=[s['reports'][f]['valid_fitness'] for s in selected
                        if s['team_id']!=team and s['reports'][f]['function_eligible']]
                score=1+sum(1 if x>value else .5 if x==value else 0 for x in rivals)
                points+=score
            d=details[f]=dict(status='Eligible' if ok else 'Ineligible',points=score)
            if all(s['run_status']=='complete' for s in seeds):
                d.update(fitness=math.fsum(s['fitness']/2 for s in seeds),
                         cost=max(s['communication_cost_per_node'] for s in seeds),
                         disagreement=max(s['total_disagreement'] for s in seeds))
        failed=sum(state(c)=='Failed' for c in children)
        review=failed or state(root)=='Failed' or len(reports)<len(ids) or (state(root)=='Verifying' and len(children)!=28)
        result.append(dict(team_name=ref or name,attempt=attempt,reference=bool(ref),finished=len(ids),verified=len(reports),
                           failed=failed,valid=sum(r['function_eligible'] for r in reports.values()),
                           points=None if ref or not reports else points,status='Review' if review else 'Running',
                           functions=details))
    return result
