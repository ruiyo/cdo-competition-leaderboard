"""Browser smoke checks use synthetic standings only."""
import shutil,subprocess,tempfile,unittest
from pathlib import Path
from design import render
from ranking import rank,LABELS

CHROME=shutil.which('google-chrome')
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

    @unittest.skipUnless(CHROME,'Chrome required for responsive checks')
    def test_chrome(self):
        rows=rank([dict(team_name=name,team_id=name,submission_id=name,
              reports={f:dict(function_eligible=True,valid_fitness=i) for f in LABELS})
              for i,name in enumerate(['Delta','LongTeamNameWithoutSpaces'*3])])
        with tempfile.TemporaryDirectory() as folder:
            for width,entries in [(390,[]),(390,rows),(1360,rows),(1360,[])]:
                data=dict(rows=entries,updated='2026-12-18T12:00:00Z',provisional=True,phase='validation',pending_count=0)
                path=Path(folder)/'example.html'
                path.write_text(render(data,False,['validation','test']).replace('</body>',CHECKS+'</body>'))
                proc=subprocess.run([CHROME,'--headless','--disable-gpu','--no-sandbox','--no-first-run',
                    '--user-data-dir='+folder+'/profile','--window-size='+str(width)+',900',
                    '--dump-dom',path.as_uri()],timeout=25,capture_output=True)
                self.assertTrue(b'data-layout-pass="yes"' in proc.stdout,'Layout failed at width '+str(width))

    @unittest.skipUnless(CHROME,'Chrome required for portal checks')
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
                    p=subprocess.run([CHROME,'--headless','--disable-gpu','--no-sandbox','--no-first-run',
                        '--user-data-dir='+folder+'/chrome','--window-size='+str(width)+',900',
                        '--dump-dom',path.as_uri()],capture_output=True,timeout=30)
                    self.assertTrue(b'data-ok="yes"' in p.stdout,str(path))
