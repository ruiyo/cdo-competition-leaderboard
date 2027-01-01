"""Browser smoke checks use synthetic standings only."""
import os
import shutil,subprocess,tempfile,unittest
from pathlib import Path
from design import render
from ranking import rank,LABELS

# Cron and external dispatches refresh data using the previously tested code.
EVENT = os.getenv('GITHUB_EVENT_NAME', '')
RUN_BROWSER = EVENT in ('push', 'pull_request') or (not EVENT and bool(shutil.which('google-chrome')))
if EVENT:
    print('Chrome layout checks:', 'enabled' if RUN_BROWSER else 'skipped for data refresh', EVENT)


def dump_page(path, width):
    chrome = shutil.which('google-chrome')
    if not chrome:
        raise RuntimeError('Google Chrome required for layout checks on code changes')
    for attempt in range(2):
        with tempfile.TemporaryDirectory(prefix='layout-profile-') as profile:
            command = [chrome, '--headless', '--disable-gpu', '--no-sandbox', '--no-first-run',
                       '--disable-background-networking', '--user-data-dir=' + profile,
                       f'--window-size={width},900', '--dump-dom', path.as_uri()]
            try:
                return subprocess.run(command, timeout=60, capture_output=True, check=True)
            except subprocess.TimeoutExpired:
                if attempt:
                    raise
                print(f'Chrome timed out at {width}px for {path.name}, retrying once', flush=True)


CHECKS="""
<script>
let ok=document.documentElement.scrollWidth<=window.innerWidth+1;
document.querySelector('#rules').click();
ok=ok&&modal.open;
modal.close();
if(search){
 buttons[2].click();
 search.value='Delta';search.oninput();
 ok=ok&&!panels[2].hidden&&panels[2].querySelectorAll('tbody tr:not([hidden])').length===1;
 buttons[3].click();
 ok=ok&&!panels[3].hidden&&panels[3].querySelectorAll("tbody tr:not([hidden])").length===28;
}
if(search){buttons[4].click();ok=ok&&!panels[4].hidden&&panels[4].querySelectorAll("tbody tr:not([hidden])").length===28;}
if(ok)document.body.setAttribute('data-layout-pass','yes');
</script>"""

class Layout(unittest.TestCase):
    def test_render(self):
        data=dict(rows=[],updated='2026-12-18T12:00:00Z',provisional=True,phase='validation',pending_count=0)
        result=render(data,False,['validation','test'])
        self.assertIn('../test/index.html',result)
        self.assertIn('Awaiting verified results',result)
        self.assertIn('href="leaderboard.csv"',result)

    @unittest.skipUnless(RUN_BROWSER,'Chrome required for responsive checks')
    def test_chrome(self):
        rows=rank([dict(team_name=name,team_id=name,submission_id=name,
              reports={f:dict(function_eligible=True,valid_fitness=i) for f in LABELS})
              for i,name in enumerate(['Delta','LongTeamNameWithoutSpaces'*3])])
        with tempfile.TemporaryDirectory() as folder:
            for width,entries in [(390,[]),(390,rows),(1360,rows),(1360,[])]:
                data=dict(rows=entries,updated='2026-12-18T12:00:00Z',provisional=True,phase='validation',pending_count=0)
                path=Path(folder)/'example.html'
                path.write_text(render(data,False,['validation','test']).replace('</body>',CHECKS+'</body>'))
                proc=dump_page(path, width)
                self.assertTrue(b'data-layout-pass="yes"' in proc.stdout,'Layout failed at width '+str(width))

    @unittest.skipUnless(RUN_BROWSER,'Chrome required for portal checks')
    def test_portal_chrome(self):
        from portal import pages,assets
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            assets(root)
            for path,markup in pages(root):
                path.parent.mkdir(exist_ok=True)
                path.write_text(markup.replace('</body>',"""<script>
const fits=document.documentElement.scrollWidth<=window.innerWidth+1;
const menu=document.querySelector('.toggle');
if(menu.offsetWidth)menu.click();
if(fits&&document.querySelector('.links').offsetWidth&&document.querySelectorAll('.menu-boards a').length===2)
 document.body.setAttribute('data-ok','yes');
</script></body>"""))
                for width in [390,1360] if path.parent==root else [390]:
                    p=dump_page(path, width)
                    self.assertTrue(b'data-ok="yes"' in p.stdout,str(path))
