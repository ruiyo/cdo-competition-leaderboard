#!/usr/bin/env python3
"""CDO 2027 official points; input must come from trusted organizer exports."""
import argparse
import csv
import html
import json
import math
import re
import time
import zipfile
from collections import defaultdict
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path
from review import review, check_field
from eligibility_policy import expected_policy, evaluate_seed_eligibility, evaluate_function_eligibility

LABELS = ["F"+str(i) for i in range(1,29)]
FAILURES = {"timeout","compile","compile_timeout","agent_startup","agent_exit","missing_solution","fe_cap","evaluation_error"}
START = {"validation": "2027-01-15T00:00:00+00:00", "test": "2027-05-01T00:00:00+00:00"}
END = "2027-06-01T00:00:00+00:00"

def require(v, msg):
    if not v:
        raise ValueError(msg)

def timestamp(s):
    d = datetime.fromisoformat(s.replace("Z","+00:00"))
    require(d.tzinfo is not None, "Submission time must include timezone")
    return d.astimezone(timezone.utc)

def load_report(path):
    if path.suffix.lower()==".zip":
        with zipfile.ZipFile(path) as z:
            names=[n for n in z.namelist() if n.rsplit("/",1)[-1]=="task_report.json"]
            require(len(names)==1,"Expected exactly one task_report.json in scoring ZIP")
            return json.loads(z.read(names[0]))
    return json.loads(path.read_text(encoding="utf-8"))

def validate_reports(reports, phase):
    require(set(reports)==set(LABELS),"Exactly 28 distinct task reports required")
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

def select_roots(manifest, folder, final=False):
    phase=manifest["phase"]
    require(phase in START,"Invalid phase")
    window=manifest.get("phase_window")
    require(not final or window,"Copy the actual phase_window from the private sync audit before final scoring")
    window=window or dict(start=START[phase],end=END)
    start,end=timestamp(window["start"]),timestamp(window["end"])
    require(start<end,"Invalid phase_window")
    require(not final or datetime.now(timezone.utc)>=end,"Phase has not ended")
    def inspect(s):
        reports={}
        for filename in s["reports"]:
            r=load_report(folder/filename)
            label=r["display_label"]
            require(label not in reports,"Duplicate function report")
            reports[label]=r
        validate_reports(reports,phase)
        s["reports"]=reports
        issue=review(reports,s.get("approved_activity") is True)
        if phase=="test" and any(r.get("evaluation_version")!="1.1" for r in reports.values()):
            issue="review_test_version"
        if s.get("retry_of") and s.get("original_source_sha256") != reports["F1"]["source_tree_sha256"]:
            issue="review_retry_source"
        if issue:
            pending.append(s["submission_id"])
            skipped.append(dict(submission_id=s["submission_id"],reason=issue))
        return not issue
    by_team=defaultdict(list); baselines=[]; skipped=[]; pending=[]; seen=set()
    for item in manifest["submissions"]:
        s=dict(item)
        root=str(s["submission_id"]); team=str(s["team_id"])
        require(root not in seen and root and team,"Duplicate root or missing team")
        seen.add(root); s["submission_id"]=root; s["team_id"]=team
        s["_time"]=timestamp(s["submitted_at"])
        require(s["status"] in ("complete","rejected","pending","platform_error"),"Unknown root status")
        require(type(s.get("is_baseline",False)) is bool,"Bad baseline flag")
        if s.get("is_baseline"):
            if s["status"]=="complete" and inspect(s): baselines.append(s)
            else: skipped.append({"submission_id":root,"reason":"baseline_not_complete"})
            continue
        if not (start<=s["_time"]<end):
            skipped.append({"submission_id":root,"reason":"outside_submission_window"})
            continue
        by_team[team].append(s)
    selected=[]
    for team,items in sorted(by_team.items()):
        items.sort(key=lambda s:(s["_time"],int(s["submission_id"])))
        if phase=="test":
            skipped.extend({"submission_id":s["submission_id"],"reason":"over_three_attempts"} for s in items[3:])
            items=items[:3]
        # The organizer sets the status after reviewing completion/compliance.
        # An unresolved newer attempt cannot be silently frozen into final results.
        pending.extend(s["submission_id"] for s in items if s["status"] in ("pending","platform_error"))
        complete=[s for s in items if s["status"]=="complete" and
                  (phase!="test" or isinstance(s.get("algorithm_description"),str) and s["algorithm_description"].strip())]
        complete=[s for s in complete if inspect(s)]
        if complete:
            selected.append(complete[-1])
        skipped.extend({"submission_id":s["submission_id"],"reason":"not_latest_valid_root"}
                       for s in complete[:-1])
        skipped.extend({"submission_id":s["submission_id"],"reason":"rejected_or_missing_description"}
                       for s in items if s["status"]=="rejected" or
                       (s["status"]=="complete" and s not in complete and s["submission_id"] not in pending))
    require(not final or not pending,"Final ranking refused: unresolved submissions")
    check_field(phase,selected+baselines)
    return selected,baselines,skipped,pending

def rank(submissions, baselines=()):
    rows=[]
    for s in list(submissions)+list(baselines):
        is_baseline=bool(s.get("is_baseline",False))
        rows.append({"submission_id":s["submission_id"],"team_id":s["team_id"],
                     "team_name":str(s.get("team_name") or "Unnamed team"), "is_baseline":is_baseline,
                     "valid_functions":sum(r["function_eligible"] for r in s["reports"].values()),
                     "first_place_functions":0 if not is_baseline else None,
                     "total_points":Fraction(0) if not is_baseline else None, "rank":None,
                     "functions":{f:{"eligible":r["function_eligible"],"fitness":r["valid_fitness"],
                                     "points":None if is_baseline else 0,"rank":None}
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

def atomic(path,data):
    tmp=path.with_name(path.name+".tmp")
    tmp.write_text(data,encoding="utf-8")
    tmp.replace(path)

def produce(manifest_path, output, final):
    manifest=json.loads(manifest_path.read_text(encoding="utf-8"))
    selected,baselines,skipped,pending=select_roots(manifest,manifest_path.parent,final)
    phase=manifest["phase"]
    rows=rank(selected,baselines)
    for row in rows:
        row.pop("submission_id",None)
        row.pop("team_id",None)
        if phase=="test":
            for entry in row["functions"].values():
                entry.pop("fitness",None)
    output.mkdir(parents=True,exist_ok=True)
    # Audit data stays in a separate PRIVATE directory.
    audit=output/"private"; audit.mkdir(exist_ok=True)
    atomic(audit/"selection.json",json.dumps({"skipped":skipped,"pending":pending},indent=2))
    public=output/"public"; public.mkdir(exist_ok=True)
    payload={"schema":"cdo.2027.points.v1","phase":phase,"provisional":not final,
             "pending_count":len(pending),"rows":rows}
    atomic(public/"leaderboard.json",json.dumps(payload,indent=2,allow_nan=False))
    import io
    buf=io.StringIO()
    cols=["rank","team_name","total_points","valid_functions","first_place_functions","is_baseline"]+[f+"_points" for f in LABELS]
    writer=csv.DictWriter(buf,fieldnames=cols); writer.writeheader()
    for r in rows:
        row={k:r[k] for k in cols[:6]}
        # Spreadsheet formula injection protection for team names.
        if row["team_name"].lstrip().startswith(("=","+","-","@")): row["team_name"]="'"+row["team_name"]
        row.update({f+"_points":r["functions"][f]["points"] for f in LABELS}); writer.writerow(row)
    atomic(public/"leaderboard.csv",buf.getvalue())
    def cell(x): return "<td>"+html.escape("—" if x is None else str(x))+"</td>"
    header=["Rank","Team","Points","Valid functions","First places"]+LABELS
    body=[]
    for r in rows:
        values=[r["rank"],r["team_name"]+(" (reference)" if r["is_baseline"] else ""),r["total_points"],r["valid_functions"],r["first_place_functions"]]+[r["functions"][f]["points"] for f in LABELS]
        body.append("<tr>"+"".join(cell(v) for v in values)+"</tr>")
    atomic(public/"index.html",'<!doctype html><meta charset="utf-8"><title>CDO 2027 points</title><style>body{font:16px system-ui;margin:2rem;color:#222}table{border-collapse:collapse}th,td{padding:.6rem;border-bottom:1px solid #ddd;text-align:right;white-space:nowrap}th{background:#eee}h1{text-align:left}td:nth-child(2),th:nth-child(2){text-align:left}.scroll{overflow:auto}</style><h1>CDO 2027 '+phase.title()+' — '+("Provisional" if not final else "Final")+' points</h1><p>Both seeds must pass. Baselines are reference entries, excluded from m. Pending roots: '+str(len(pending))+'</p><div class="scroll"><table><thead><tr>'+''.join("<th>"+h+"</th>" for h in header)+'</tr></thead><tbody>'+''.join(body)+'</tbody></table></div>')
    print("CDO_RANK_OK phase={} teams={} references={} pending={}".format(phase,len(selected),len(baselines),len(pending)),flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest",type=Path)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--final",action="store_true")
    p.add_argument("--watch",type=int,default=0,help="Recompute every N seconds from organizer export")
    a=p.parse_args()
    require(a.watch>=0 and not (a.watch and a.final),"Invalid watch/final combination")
    while True:
        try: produce(a.manifest,a.output,a.final)
        except Exception as e:
            if not a.watch: raise
            print("CDO_RANK_RETRY "+str(e),flush=True)
        if not a.watch: break
        time.sleep(a.watch)
if __name__=="__main__": main()
