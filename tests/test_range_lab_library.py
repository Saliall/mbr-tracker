import tempfile,unittest,json
from pathlib import Path
from range_library import command
class LibraryTest(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory();self.db=Path(self.tmp.name)/'lib.sqlite'
 def tearDown(self):self.tmp.cleanup()
 def c(self,action,**kw):return command(self.db,dict(action=action,**kw))
 def test_migration_persistence_crud_export(self):
    source='AsKs:33.333333333333333,QQ:10.000000000000001'
    data=self.c('list',legacy={'old':source})
    self.assertEqual(len(data['ranges']),1)
    self.assertEqual(self.c('get',id=data['ranges'][0]['id'])['text'],source)
    self.assertEqual(len(self.c('list',legacy={'old':source})['ranges']),1)
    root=self.c('folder_create',parent='root',name='Cash')['created']
    child=self.c('folder_create',parent=root,name='BTN')['created']
    rid=self.c('range_save',folder=child,name='Open',text=source)['created']
    self.c('rename',kind='range',id=rid,name='Open 2')
    copy=self.c('copy',kind='range',id=rid)['created']
    self.c('delete',kind='range',id=copy)
    path=Path(self.tmp.name)/'export.json'
    self.c('export_file',path=str(path))
    self.c('import_file',path=str(path),parent='root')
    data=self.c('list')
    self.assertEqual(len(data['ranges']),4)
    self.assertTrue(all(self.c('get',id=x['id'])['text']==source for x in data['ranges']))
    self.c('delete',kind='folder',id=root)
    self.assertEqual(len(self.c('list')['ranges']),3)
 def test_invalid_import_rollback(self):
    path=Path(self.tmp.name)/'bad.json'
    path.write_text(json.dumps({'format':'mbr-range-library','version':1,'folders':[],'ranges':[{'id':'r','folder':'root','name':'good','text':'AA'},{'id':'r2','folder':'root','name':'bad','text':'bogus'}]}))
    with self.assertRaises(ValueError):self.c('import_file',path=str(path),parent='root')
    self.assertEqual(self.c('list')['ranges'],[])

 def test_folder_copy_move_and_single_export(self):
    root=self.c('folder_create',parent='root',name='MTT')['created']
    child=self.c('folder_create',parent=root,name='CO')['created']
    rid=self.c('range_save',folder=child,name='Open',text='AKs:42.123456789012345')['created']
    with self.assertRaises(ValueError):self.c('move',kind='folder',id=root,parent=child)
    clone=self.c('copy',kind='folder',id=root)['created']
    data=self.c('list');self.assertEqual(len(data['ranges']),2)
    self.c('move',kind='range',id=rid,parent=clone)
    self.assertEqual(self.c('get',id=rid)['folder'],clone)
    path=Path(self.tmp.name)/'single.json'
    self.c('export_file',path=str(path),id=rid)
    clone_id=self.c('import_file',path=str(path),parent='root')['created']
    self.assertEqual(self.c('get',id=clone_id)['text'],'AKs:42.123456789012345')
