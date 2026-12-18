#!/usr/bin/env python3
"""CDO 2027 official points; input must come from trusted organizer exports."""
import math
import re
from datetime import datetime, timezone
from fractions import Fraction
from eligibility_policy import expected_policy, evaluate_seed_eligibility, evaluate_function_eligibility

LABELS = ["F"+str(i) for i in range(1,29)]
FAILURES = {"timeout","compile","compile_timeout","agent_startup","agent_exit","missing_solution","fe_cap","evaluation_error"}
def require(v, msg):
    if not v:
        raise ValueError(msg)

def timestamp(s):
    d = datetime.fromisoformat(s.replace("Z","+00:00"))
    require(d.tzinfo is not None, "Submission time must include timezone")
    return d.astimezone(timezone.utc)

def validate_reports(reports, phase):
    require(set(reports)==set(LABELS),"Exactly 28 distinct task reports required")
    validate_batch(reports,phase)

def validate_batch(reports,phase):
    require(bool(reports) and set(reports)<=set(LABELS),"Unknown task")
    signatures=set()
    for label,r in reports.items():
        require(r["schema"]=="cdo.multitask-scoring.v3" and r["status"]=="pass" and
                r["independently_scored"] is True and r["phase"]==phase and r["display_label"]==label and
                r["ranking_eligibility_policy"]==expected_policy() and
                r["task_id"]=="t{:03d}".format(int(label[1:])) and
                r["budget_per_node"]==3_000_000 and r["task_timeout_seconds"]==43140,
                "Mismatched or obsolete scoring report: "+label)
        require(re.fullmatch(r"[0-9a-f]{64}",r["source_tree_sha256"]) is not None,"Invalid source digest")
        signatures.add(r["source_tree_sha256"])
        n=r["nodes"]; seeds=r["seed_results"]
        require(len(seeds)==2 and len(r["seeds"])==2,"Expected both seed reports")
        for i,s in enumerate(seeds,1):
            require(s["seed_index"]==i and s["seed"]==r["seeds"][i-1] and s["nodes"]==n,
                    "Seed identity mismatch")
            if s["run_status"]=="invalid":
                require(s["eligible_for_ranking"] is False and s["fitness"] is None and
                        len(s["ineligibility_reasons"])==1 and s["ineligibility_reasons"][0] in FAILURES,
                        "Invalid failure record")
            else:
                require(s["run_status"]=="complete" and math.isfinite(s["fitness"]),"Bad seed result")
                m,p,c=(s[k] for k in ("communication_events_total","communicated_population_total","communication_cost_total"))
                require(all(type(x) is int and x>=0 for x in (m,p,c)) and c==m+p,"Bad communication accounting")
                require(math.isclose(s["total_disagreement"],s["disagreement"]*n,rel_tol=1e-12,abs_tol=1e-15),"Disagreement mean/total mismatch")
                expected=evaluate_seed_eligibility(s["total_disagreement"],c,n)
                require(all(s.get(k)==v for k,v in expected.items()),"Seed eligibility mismatch")
        expected=evaluate_function_eligibility(seeds)
        require(all(r.get(k)==v for k,v in expected.items()),"Function eligibility mismatch")
    require(len(signatures)==1,"Mixed algorithm sources within a root")

METRICS=('disagreement','cost','system_cost')

def final_metrics(report):
    if report.get('phase')!='validation':return {}
    runs=[dict(disagreement=s['total_disagreement'],cost=s['communication_cost_per_node'],
               system_cost=s['communication_cost_total']) if s['run_status']=='complete' else {}
          for s in report['seed_results']]
    return dict(runs=runs,**{k:max(r[k] for r in runs) if all(runs) else None for k in METRICS})

def rank(submissions, baselines=()):
    rows=[]
    for s in list(submissions)+list(baselines):
        is_baseline=bool(s.get("is_baseline",False))
        rows.append({"submission_id":s["submission_id"],"team_id":s["team_id"],
                     "team_name":str(s.get("team_name",s["team_id"])), "is_baseline":is_baseline,
                     "valid_functions":sum(r["function_eligible"] for r in s["reports"].values()),
                     "first_place_functions":0 if not is_baseline else None,
                     "total_points":Fraction(0) if not is_baseline else None, "rank":None,
                     "functions":{f:{"eligible":r["function_eligible"],"fitness":r["valid_fitness"],
                                     "points":None if is_baseline else 0,"rank":None,**final_metrics(r)}
                                  for f,r in s["reports"].items()}})
    for f in LABELS:
        candidates=sorted((r["functions"][f]["fitness"],i) for i,r in enumerate(rows)
                          if not r["is_baseline"] and r["functions"][f]["eligible"])
        m=len(candidates); pos=0
        while pos<m:
            end=pos+1
            while end<m and candidates[end][0]==candidates[pos][0]: end+=1
            shared=Fraction(pos+1+end,2)
            points=m-shared+1
            for _,i in candidates[pos:end]:
                r=rows[i]; r["functions"][f].update(points=float(points),rank=float(shared))
                r["total_points"]+=points
                if pos==0: r["first_place_functions"]+=1
            pos=end
    competitors=[r for r in rows if not r["is_baseline"]]
    key=lambda r:(-r["total_points"],-r["valid_functions"],-r["first_place_functions"])
    competitors.sort(key=key); last=None
    for i,r in enumerate(competitors,1):
        k=key(r)
        if k!=last: place=i; last=k
        r["rank"]=place
    for r in competitors: r["total_points"]=float(r["total_points"])
    return competitors+[r for r in rows if r["is_baseline"]]
