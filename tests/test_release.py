import unittest, tempfile, json, sqlite3, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from phase9 import campaign, LAYOUT_ID, check
class ReleaseTests(unittest.TestCase):
    def test_no_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/'empty.db'
            self.assertIsNone(campaign(db)['meets_9_of_10'])
            self.assertFalse(db.exists())
    def test_latest_ten(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/'test.db'
            con=sqlite3.connect(db)
            con.execute('create table phase8_experiments(id,scenario,started,status,summary)')
            for i in range(15):
                status='interrupted' if i==9 else ('recording' if i==14 else 'complete')
                s={'layout_id':'old' if i==13 else LAYOUT_ID,'success':True,'ever_armed':i!=12}
                con.execute('insert into phase8_experiments values(?,?,?,?,?)',(str(i),'pick_place',i,status,json.dumps(s)))
            con.commit();con.close()
            result=campaign(db)
            self.assertEqual(result['successes'],9)
            self.assertTrue(result['meets_9_of_10'])
            self.assertEqual(result['trials'][0]['id'],'2')
    def test_damaged_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); robot=root/'apps/web/public/robot'
            robot.mkdir(parents=True);(root/'vendor').mkdir()
            (root/'vendor/menagerie.lock.json').write_text('{"commit":"abc"}')
            (robot/'manifest.json').write_text('{"commit":"wrong"}')
            with self.assertRaises(ValueError): check(root)
if __name__=='__main__': unittest.main()
