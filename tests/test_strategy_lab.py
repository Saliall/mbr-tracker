import json,tempfile,unittest,sqlite3
from contextlib import closing
from pathlib import Path
from strategy_lab import model, parse_action, validate, command, UNIT, blank

class Backend(unittest.TestCase):
 def test_physical_model(self):
  m=model();self.assertEqual(sum(map(len,m.values())),1326)
  self.assertEqual(len(set(x for group in m.values() for x in group)),1326)
  self.assertEqual([len(m[c]) for c in ('AA','AKs','AKo')],[6,4,12])
 def test_exact_import(self):
  m=model();p=parse_action('AA:50,AKs:25,AsKs:33.123456','percent')
  self.assertEqual(p['KsAs'],33123456);self.assertEqual(sum(p[c] for c in m['AA']),3*UNIT)
  self.assertEqual(parse_action('AA:0.5,AKs:0.25123456','fraction')[m['AKs'][0]],25123456)
  for t,mode in [('AA:1.0000001','percent'),('AA:1.01','fraction'),('AsAs','percent'),('AA:nan','percent')]:
   with self.assertRaises(ValueError):parse_action(t,mode)
 def test_invalid_sum_and_draft(self):
  d=blank();c=model()['AKs'][0];d['combos'][c]={'fold':UNIT//4,'call':UNIT//2}
  self.assertEqual(validate(d),d)
  d['combos'][c]['raise']=UNIT
  with self.assertRaises(ValueError):validate(d)
 def test_archive_roundtrip_copy_atomic_rollback(self):
  with tempfile.TemporaryDirectory() as td:
   db=Path(td)/'strategy.sqlite3';archive=Path(td)/'backup.json';db2=Path(td)/'restored.sqlite3'
   def act(action,**kw):return command(db,dict(action=action,**kw))
   a=act('folder_create',parent='root',name='MBR')['created'];b=act('folder_create',parent=a,name='Rush')['created']
   d=blank();d['notes']='Заметки';d['context']={'stage':'Rush','hero':'BTN','stack':'15 BB'};d['combos'][model()['AKs'][0]]={'call':33333333,'raise':66666667}
   row=act('range_save',folder=b,name='BTN Open',text=json.dumps(d))['created']
   clone=act('copy',kind='range',id=row)['created'];d2=blank()
   act('range_save',folder=b,id=clone,name='Copy',text=json.dumps(d2))
   self.assertEqual(json.loads(act('get',id=row)['text']),d)
   foldclone=act('copy',kind='folder',id=a)['created']
   self.assertNotEqual(foldclone,a)
   with self.assertRaises(ValueError):act('move',kind='folder',id=a,parent=b)
   act('export_file',path=str(archive));restored=command(db2,{'action':'import_file','path':str(archive),'parent':'root'})
   self.assertEqual(len(restored['ranges']),4);self.assertTrue(any(f['name']=='Rush' for f in restored['folders']));self.assertFalse(any(f['name']=='Imported library' for f in restored['folders']))
   with closing(sqlite3.connect(db2)) as c:self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok');self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])
   self.assertTrue(any(json.loads(command(db2,dict(action='get',id=r['id']))['text'])==d for r in restored['ranges']))
   before=act('list');bad=json.loads(archive.read_text());bad['ranges'][0]['text']='{}';archive.write_text(json.dumps(bad))
   with self.assertRaises(ValueError):act('import_file',path=str(archive))
   self.assertEqual(before,act('list'))

 def test_depth_and_range_library_isolation(self):
  with tempfile.TemporaryDirectory() as td:
   db=Path(td)/'s.sqlite3';p='root'
   for i in range(64):p=command(db,{'action':'folder_create','parent':p,'name':str(i)})['created']
   with self.assertRaises(ValueError):command(db,{'action':'folder_create','parent':p,'name':'too deep'})
   from range_library import command as range_cmd
   old=Path(td)/'r.sqlite3';rid=range_cmd(old,{'action':'range_save','folder':'root','name':'Original','text':'AKs:50'})['created']
   self.assertEqual(range_cmd(old,{'action':'get','id':rid})['text'],'AKs:50')
   with self.assertRaises(ValueError):command(db,{'action':'import_data','data':range_cmd(old,{'action':'export_data'}),'parent':'root'})
   self.assertEqual(range_cmd(old,{'action':'get','id':rid})['text'],'AKs:50')
