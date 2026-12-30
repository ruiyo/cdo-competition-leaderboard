"""Public pages only. All links are relative to the Pages project directory."""
import json, os, zipfile, io, shutil
from pathlib import Path
from html import escape
from datetime import datetime,timezone
ROOT=Path(__file__).parent
C=json.loads((ROOT/'competition.json').read_text())
PAGES={'':'Overview','benchmark':'Benchmark','rules':'Rules','participate':'Participate','resources':'Resources','organizers':'Organizers'}
TRACKS=('validation','test')
TITLE='Competition on Black-box Consensus-based Distributed Optimization'
def competition(track):
    n=C[track]['competition_id']
    if track=='test' and os.getenv('TEST_ID','').strip() not in ('','0'):n=int(os.environ['TEST_ID'])
    return f'https://www.codabench.org/competitions/{n}/'
def instant(s):return datetime.fromisoformat(s.replace('Z','+00:00'))
def bounds(t,feeds):
    data=(feeds or {}).get(t,{})
    return tuple(instant(v).astimezone(timezone.utc) for v in (data.get('opens_at') or C[t]['start'],data.get('closes_at') or C['end']))
def stamp(dt):
    return dt.strftime('%d %b %Y, %H:%M UTC').lstrip('0')
def stage(t,now,feeds=None):
    start,end=bounds(t,feeds)
    return 'Upcoming' if now<start else 'Open' if now<end else 'Closed'
def mast(page):
    b='../' if page else './'
    def link(key,label):
        return f'<a class="{"current" if key==page else ""}" href="{b}{key+"/" if key else ""}index.html">{label}</a>'
    nav=''.join(link(k,v) for k,v in list(PAGES.items())[:4])
    nav+='<details class="menu-boards"><summary>Leaderboards</summary><div>'+link('validation','Validation Leaderboard')+link('test','Official Test Leaderboard')+'</div></details>'
    nav+=link('resources','Resources')+link('organizers','Organizers')
    return f"""<div class="topbar"><div class="mast"><a class="word" href="{b}index.html"><svg viewBox="0 0 40 40" aria-hidden="true"><path d="M5 11L20 4L35 11V29L20 36L5 29Z M5 11L20 20L35 11M20 20V36" stroke="#097b78" stroke-width="2" fill="none"/><g fill="#0a3657"><circle cx="5" cy="11" r="4"/><circle cx="35" cy="11" r="4"/><circle cx="20" cy="36" r="4"/></g><circle cx="20" cy="20" r="5" fill="#09a68e"/></svg><span>CDO 2027<small>IEEE CEC</small></span></a><div class="links" id="navigation">{nav}</div><a class="submit" href="{b}participate/#submit">Submit Algorithm</a><button class="toggle" aria-expanded="false" aria-controls="navigation" onclick="this.setAttribute('aria-expanded',document.getElementById('navigation').classList.toggle('expanded'))">Menu ☰</button></div></div>"""
def footer(b):
    return f'<div class="end"><div class="foot"><b>IEEE CEC 2027 · CDO Competition</b><div><a href="{b}#schedule">Schedule</a><a href="{b}rules/">Rules</a><a href="{b}resources/">Downloads</a><a href="{b}organizers/">Contact</a></div></div></div>'
def table(head,rows):
    def row(v,k):return '<tr>'+''.join(f'<{k}>{escape(str(a))}</{k}>' for a in v)+ '</tr>'
    return '<div class="gridtable" tabindex="0"><table><thead>'+row(head,'th')+'</thead><tbody>'+''.join(row(r,'td') for r in rows)+'</tbody></table></div>'
def cards(b,now,feeds=None):
    html='<div class="pair" id="submit">'
    for t in TRACKS:
        test=t=='test'
        title='Official Test' if test else 'Validation'
        name='Hidden Test Benchmark' if test else 'Public Validation Benchmark'
        desc='Compete on 28 independently generated instances. Only this phase determines the final ranking.' if test else 'Develop and compare your algorithm on the 28 public functions from IEEE CEC 2025.'
        limit='Three attempts per team · Description required' if test else 'Unlimited submissions · Detailed diagnostics'
        start,end=bounds(t,feeds)
        html+=f"""<div class="card"><span class="flag">{stage(t,now,feeds)}</span><span class="eyebrow">{name}</span><h3>{title} Phase</h3><p>{desc}</p><ul><li>Opens {stamp(start)}</li><li>{limit}</li><li>Closes {stamp(end)}</li></ul><div class="row"><a class="btn" href="{competition(t)}">{t.title()} on Codabench ↗</a><a href="{b}{t}/">View leaderboard →</a></div></div>"""
    return html+'</div><p>Sign in to Codabench and register for each phase. Access to Test may be restricted until it opens.</p>'
def timeline(now,feeds=None):
    windows=[bounds(t,feeds) for t in TRACKS]
    items=[(a.isoformat(),a.strftime('%d %b %Y').lstrip('0'),t.title()+' opens') for t,(a,b) in zip(TRACKS,windows)]
    ends=[b for a,b in windows]
    items.extend([(max(ends).isoformat(),max(ends).strftime('%d %b %Y').lstrip('0'),'Submissions close' if ends[0]==ends[1] else 'Last phase closes'),(C['notification'],'15 Jun 2027','Ranking notification'),(C['conference'],'25–28 Jul 2027','Results & awards')])
    out='<div class="timeline">'
    for i,(s,date,label) in enumerate(items):
        done=now>=instant(s)
        state=stage(TRACKS[i],now,feeds) if i<2 else 'In progress' if i==4 and done and now<instant(C['conference_end']) else 'Completed' if done else 'Upcoming'
        out+=f'<div class="{"passed" if done else ""}"><b>{date}</b><span>{label}</span><em>{state}</em></div>'
    out+='</div><p>Submit before the cutoff for each phase. Codabench times take precedence over the planned schedule.</p>'
    for t,(a,b) in zip(TRACKS,windows):
        note=' · Updated from Codabench' if (a,b)!=bounds(t,None) else ''
        out+=f"""<p><b>{t.title()}{note}</b><br>{stamp(a)} – {stamp(b)}<br><span id="local-{t}"></span></p><script>document.getElementById('local-{t}').textContent='Your local cutoff · '+new Date('{b.isoformat()}').toLocaleString(undefined,{{dateStyle:'medium',timeStyle:'long'}})</script>"""
    return out
def steps():
    return '<div class="steps">'+''.join(f'<div><span class="eyebrow">0{i}</span><h3>{a}</h3><p>{d}</p></div>' for i,(a,d) in enumerate([
        ('Get the kit','Download the SDK, examples and reference algorithms.'),('Write one agent','Implement local search and neighbor communication in Python or C++17.'),('Validate','Select all 28 tasks and upload one ZIP. Check both runs for every function.'),('Enter Test','Submit your source and algorithm description. Your last compliant entry counts.')],1))+'</div>'
def people():
    return """<div class="three"><div><span class="eyebrow">Organizer</span><h3>Wei-Neng Chen</h3><p>South China University of Technology<br>Guangzhou, China</p></div><div><span class="eyebrow">Organizer</span><h3>Tai-You Chen</h3><p>Jožef Stefan Institute<br>Ljubljana, Slovenia</p></div><div><span class="eyebrow">Organizing committee</span><h3>Feng-Feng Wei</h3><p>South China University of Technology<br>Guangzhou, China</p></div></div>"""
def baselines(b):
    return f"""<div class="pair"><div><h3>MASOIE · C++</h3><p>Multi-agent swarm optimization with adaptive internal and external learning.</p><a href="{b}downloads/CEC2027_CDO_MASOIE.zip">Source ZIP ↓</a> · <a href="https://doi.org/10.1109/TEVC.2024.3380436">IEEE TEVC paper ↗</a></div><div><h3>CCSA-DES · Python</h3><p>Multiagent evolution strategy with cooperative and cumulative step adaptation.</p><a href="{b}downloads/CEC2027_CDO_CCSA-DES.zip">Source ZIP ↓</a> · <a href="https://doi.org/10.1109/TEVC.2025.3525713">IEEE TEVC paper ↗</a></div></div><p>Organizer baselines are references and earn no official points. Pre-opening Validation scores are for internal testing only. <a href="{b}validation/">View baseline results →</a></p>"""
def scoring():
    return """<p class="lead">Each function is scored independently. Both runs must have system disagreement <b>D &lt; 0.001</b> and average communication cost <b>C / N ≤ 3,000,000</b>.</p><div class="equation">Points = m − r + 1 &nbsp; if eligible, &nbsp; 0 otherwise</div><p>Rank the <i>m</i> eligible teams by ascending mean fitness. Ties share the average rank <i>r</i>. The highest sum over 28 functions wins.</p>"""+table(['Algorithm','Mean fitness','Eligible','Rank','Points'],[['A',1,'Yes',1,4],['B',2,'Yes',2.5,2.5],['C',2,'Yes',2.5,2.5],['D',5,'Yes',4,1],['E',0.5,'No','—',0]])
def home(now,feeds=None):
    stats=[('28 + 28','Benchmark functions'),('100D','Search space'),('20 / 40 / 81','Network sizes'),('3M','FEs per node'),('12 h','Per function'),('2','Independent runs')]
    out=f"""<div class="intro"><div class="wrap opening"><div><span class="eyebrow">IEEE CEC 2027 · Edinburgh, UK · 25–28 July</span><h1>Competition on<br>Black-box Consensus-based Distributed Optimization</h1><p>Find a common solution across a network of agents using only local function evaluations and communication with immediate neighbors.</p><div class="row"><a class="btn" href="{competition('validation')}">Validation on Codabench ↗</a><a class="btn second" href="{competition('test')}">Test on Codabench ↗</a></div><div class="row subrow"><a href="#phases">View leaderboards →</a><a href="downloads/starting-kit.zip">Download Starting Kit ↓</a></div></div><img src="network.svg" alt="A network of neighboring agents over an objective landscape"></div></div><div class="wrap numbers">"""+''.join(f'<div><strong>{v}</strong><span>{k}</span></div>' for v,k in stats)+'</div>'
    sections=[
    ('overview','Competition overview','One solution, many local objectives',"""<p class="lead">At the IEEE Congress on Evolutionary Computation, the second CDO competition invites evolutionary and other zero-order methods to minimize the sum of private objectives while reaching agreement. It continues the problem introduced at IEEE CEC 2025.</p><div class="three"><div><h3>Online evaluation</h3><p>Codabench runs one isolated process per node under common budgets and fixed seeds.</p></div><div><h3>Hidden instances</h3><p>Independent rotations, shifts and network settings test how well a method generalizes.</p></div><div><h3>Constraint-based ranking</h3><p>Only feasible entries compete on fitness. Both consensus and communication matter.</p></div></div><a href="benchmark/">Explore the benchmark →</a>"""),
    ('schedule','2027 season · UTC','Important dates',timeline(now,feeds)),
    ('phases','Competition phases','Submit and view leaderboards',cards('',now,feeds)),
    ('start','How to participate','From local search to official evaluation',steps()+'<a class="btn" href="participate/">Submission guide →</a>'),
    ('scoring','Evaluation and ranking','How points are awarded',scoring()+'<a href="rules/">Read the full rules →</a>'),
    ('baselines','Reference implementations','Baseline algorithms',baselines('')),
    ('committee','People','Organizers',people()+'<a href="organizers/">Organizers and contact →</a>')]
    return out+''.join(f'<section id="{k}" class="band {"pale" if i%2==0 else ""}"><div class="wrap"><span class="eyebrow">{l}</span><h2>{h}</h2>{body}</div></section>' for i,(k,l,h,body) in enumerate(sections))
def content(page,now,feeds=None):
    if page=='benchmark':
        rows=[[v.strip() for v in l.strip('|').split('|')] for l in (ROOT/'assets/benchmark.md').read_text().splitlines() if l.startswith('| F') and not l.startswith('| Function')]
        assert len(rows)==28
        return """<h2>Problem formulation</h2><p>Node i holds a private objective fᵢ. Agents connected by an edge must agree on a common decision. Each node queries only its own black box.</p>
<div class="equation">min &nbsp; ∑ᵢ fᵢ(xᵢ) &nbsp; subject to &nbsp; xᵢ = xⱼ &nbsp; for every edge (i, j) ∈ E<br>xᵢ ∈ [−100, 100]¹⁰⁰, &nbsp; i = 1, …, N</div>
<h2>Public Validation benchmark</h2><p>IEEE CEC 2025 functions with fixed shifts, rotations and node-specific perturbations. F1–F24 use one base function per instance. F25–F28 use different functions across groups.</p>"""+table(['Function','Type','Nodes','Weight','Base functions'],rows)+"""<h2>Hidden Test benchmark</h2><p>The hidden instances are independently generated. The same label does not imply a matching instance across phases.</p>"""+table(['Category','Instances','Construction'],[['Single',12,'Six base functions across network sizes and perturbation settings'],['Hybrid',8,'Two independently shifted and rotated components'],['Heterogeneous',8,'Node groups with different functions and local optima']])+f'<a href="{C["benchmark"]}">Public benchmark repository ↗</a>'
    if page=='rules':
        return """<h2>Distributed execution</h2><p>Submit one Python or C++17 agent. Codabench runs the same code at each node with a local index and seed. Use the SDK to evaluate local points, exchange vectors or scalars with immediate neighbors, check consensus and return the final candidate.</p><p>No global topology, other objectives, out-of-band communication, external network access, hidden files, forged counters or precomputed answers are permitted.</p><h2>Evaluation budget</h2>"""+table(['Setting','Both phases'],[['Tasks','28 functions · 100 dimensions · [−100, 100]'],['Runs','Two fixed seeds per function'],['Time','12 hours per function including both runs, setup and packaging'],['Evaluations','3,000,000 per node per run, plus up to 3,000 to finish the last iteration'],['Early stop','D < 10⁻⁸ on three consecutive complete checks']])+"""<p>Each point in a batch counts as one FE. A batch exceeding 3,003,000 is rejected in full. Communication beyond the threshold makes a run ineligible without stopping execution.</p>
<h2>Performance measures</h2><div class="equation">x̄ = (1/N) ∑ᵢ xᵢ &nbsp; · &nbsp; Fitness = ∑ᵢ fᵢ(x̄)<br>D = ∑ᵢ ‖xᵢ − x̄‖₂ &nbsp; · &nbsp; C = M + P</div>
<p>Evaluate all objectives at the average final solution. D sums distances to this average. M counts successful messages per recipient. P counts candidate vectors sent. One message carrying five candidates costs six units. A scalar costs one. The system limit is N × 3,000,000.</p>
<h2>Eligibility and points</h2>"""+scoring()+"""<p>Neither averaging violations between runs nor combining different submissions is allowed. Overall ties favor more eligible functions, then more first places including shared wins. Remaining ties share a rank.</p>
<h2>Submission policy</h2><p>Validation has no attempt limit. Test allows three attempts per team and requires an algorithm description. The last complete compliant submission counts, even if an earlier one scored higher. A verified failed function earns zero. A root without any completed run is held for review. The previous compliant entry stays visible.</p>
<h2>Verification and disqualification</h2><p>Confirmed platform failures may be rerun under the original attempt with the same source. Team-caused failures count toward the limit. Zero communication with at most three evaluations per node on average in every completed run triggers review. Organizers verify top-ranked source code and may exclude noncompliant entries before announcing results.</p>"""
    if page=='participate':
        return cards('../',now,feeds)+steps()+"""<h2>Prepare your submission</h2><ol><li><a href="../downloads/starting-kit.zip">Download the Starting Kit</a> and choose a Python or C++ example. Keep the submission manifest at the archive root.</li><li>Replace the example’s search logic. Use stderr for diagnostics and reserve stdout for the SDK.</li><li>Upload one algorithm ZIP, not the entire kit. Select all 28 tasks. Omit selection.json.</li><li>For Test, provide a short description. Use the optional public algorithm name only for text you wish to publish.</li></ol><div class="equation">Python &nbsp; submission.json + agent.py<br>C++17 &nbsp; submission.json + agent.cpp + local headers</div><p>Check the run diagnostics on Codabench and the cross-team points on this site. Validation previews never affect official Test scores.</p><a class="btn" href="../downloads/participant-guide.pdf">Participant Guide ↓</a>"""
    if page=='resources':
        files=[('Starting Kit','SDKs, licenses, four submission examples and participant guide','starting-kit.zip'),('Participant Guide','English · PDF','participant-guide.pdf'),('Python SDK','Python agent interface','python-sdk.zip'),('C++ SDK','C++17 headers and dependencies','cpp-sdk.zip'),('Python example','Minimal interface check','CEC2027_CDO_Python_Example.zip'),('C++ example','Minimal interface check','CEC2027_CDO_CPP_Example.zip')]
        return '<h2>Participant downloads</h2>'+''.join(f'<div class="downloadrow"><div><b>{a}</b><small>{d}</small></div><a class="btn" href="../downloads/{f}" download>{f.split(".")[-1].upper()} ↓</a></div>' for a,d,f in files)+f'<p><a href="{C["benchmark"]}">Benchmark code and documentation ↗</a> · <a href="../benchmark/">Function index</a></p><h2>Baseline code and papers</h2>'+baselines('../')+'<h2>Frequently asked questions</h2>'+''.join(f'<details><summary>{q}</summary><p>{a}</p></details>' for q,a in [
        ('Why did a function earn zero?','Both runs must finish and satisfy both constraints independently. Check consensus and total communication in Validation.'),
        ('Why is my submission not ranked yet?','The leaderboard refreshes periodically. All 28 reports must be verified before the entry can replace an earlier result.'),
        ('Does each run get 12 hours?','No. Both sequential runs share the function budget.'),
        ('How are Test attempts counted?','The first three team attempts count, including team-caused failures. Approved platform retries retain the original slot.'),
        ('Can I upload the Starting Kit?','Upload only a single agent ZIP. The kit includes the SDK, examples and documentation for development.')])
    return people()+f"""<h2>Contact the organizers</h2><p>Use the <a href="{competition('validation')}">Validation competition forum</a> for general questions. For private submission issues, include the phase, submission number, function and approximate UTC time. Never post access tokens, source archives or hidden evaluation data publicly.</p><p>Wei-Neng Chen · <a href="mailto:cschenwn@scut.edu.cn">cschenwn@scut.edu.cn</a></p><p>Tai-You Chen · <a href="mailto:575583114@qq.com">575583114@qq.com</a></p>"""
def pages(dest):
    feeds={}
    for t in TRACKS:
        path=dest/t/'leaderboard.json'
        if path.exists():feeds[t]=json.loads(path.read_text(encoding='utf8'))
    now=datetime.now(timezone.utc)
    for key,label in PAGES.items():
        b='../' if key else './'
        body=(f'<div class="intro compact"><div class="wrap opening"><div><span class="eyebrow">IEEE CEC 2027 · CDO Competition</span><h1>{label}</h1></div></div></div><div class="article">{content(key,now,feeds)}</div>') if key else home(now,feeds)
        yield dest/key/'index.html',f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{label} · {TITLE} | IEEE CEC 2027</title><link rel="stylesheet" href="{b}portal.css"></head><body>{mast(key)}<main>{body}</main>{footer(b)}</body></html>'
def assets(dest):
    folder=dest/'downloads';folder.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(ROOT/'portal.css',dest/'portal.css')
    shutil.copyfile(ROOT/'assets/network.svg',dest/'network.svg')
    kit=ROOT/'assets/starting-kit.zip'
    shutil.copyfile(kit,folder/kit.name)
    with zipfile.ZipFile(kit) as a:
        for name in ('Python_Example','CPP_Example','MASOIE','CCSA-DES'):
            fn=f'CEC2027_CDO_{name}.zip'
            (folder/fn).write_bytes(a.read(fn))
        (folder/'participant-guide.pdf').write_bytes(a.read('README.pdf'))
        for lang in ['cpp','python']:
            with zipfile.ZipFile(folder/(lang+'-sdk.zip'),'w',zipfile.ZIP_DEFLATED) as z:
                for n in a.namelist():
                    if n.startswith(('sdk/'+lang+'/','licenses/')):z.writestr(n,a.read(n))
