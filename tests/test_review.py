import os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from cleaner.api import Api, _Drive
from cleaner import review
from cleaner.scan import nc

class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)/'old'
        self.folder.mkdir()
        self.file = self.folder/'a.txt'
        self.file.write_text('test')
        self.api = Api()
        self.api._current = self.folder.anchor
        self.api._drives[self.folder.anchor] = _Drive(self.folder.anchor)
        self.api.check = lambda p: []
        self.path = str(self.folder)
        self.api._review_items[self.path] = dict(size=4,count=1,last_used=self.file.stat().st_mtime)

    def execute(self, path):
        with patch("cleaner.api.time.sleep"), patch("cleaner.api.running_programs",return_value=[]):
            return self.api.execute([dict(path=path,action="checked_delete",size=4,title="fixture")])

    def test_unknown_rejected(self):
        self.assertEqual(self.execute(str(self.file))["skipped_count"],1)
        self.assertTrue(self.file.exists())

    def test_changed_rejected(self):
        self.file.write_text("added data")
        self.assertEqual(self.execute(self.path)["skipped_count"],1)
        self.assertTrue(self.file.exists())

    def test_running_rejected(self):
        self.api.check=lambda paths: [dict(warnings=["running"])]
        self.assertEqual(self.execute(self.path)["skipped_count"],1)
        self.assertTrue(self.file.exists())

    def test_only_selected_folder_deleted(self):
        sibling=Path(self.tmp.name)/"keep.txt"
        sibling.write_text("keep")
        result=self.execute(self.path)
        self.assertEqual(result["counted"],4)
        self.assertFalse(self.folder.exists())
        self.assertTrue(sibling.exists())

    def test_hard_link_blocked(self):
        os.link(self.file,self.folder/'b.txt')
        self.assertEqual(self.execute(self.path)["skipped_count"],1)
        self.assertTrue(self.file.exists())

    def test_cache_clears_contents_only(self):
        keep = self.folder.parent / 'keep.txt'
        keep.write_text("keep")
        with patch('cleaner.api.junk.clear_cache_paths', return_value=[self.path]), patch('cleaner.api.running_programs', return_value=[]):
            result = self.api.execute([dict(action='clear', id='fake')])
        self.assertTrue(self.folder.is_dir())
        self.assertFalse(self.file.exists())
        self.assertEqual(keep.read_text(), 'keep')
        self.assertEqual(result['counted'], 4)

    def test_system_actions_simulated(self):
        self.api._apps = [dict(id='demo', name='Demo', kind='desktop')]
        with (patch('cleaner.api.junk.empty_recycle_bin') as empty,
              patch('cleaner.api.junk.disable_hibernation', return_value=False) as disable,
              patch('cleaner.api.apps_mod.uninstall') as uninstall,
              patch('cleaner.api.apps_mod.is_installed', return_value=True),
              patch('cleaner.api.running_programs', return_value=[])):
            result = self.api.execute([dict(action='recycle'), dict(action='hibernate'),
                                       dict(action='uninstall', id='demo')])
        empty.assert_called_once_with(self.folder.anchor)
        disable.assert_called_once()
        uninstall.assert_called_once()
        self.assertEqual(result['skipped_count'], 2)
        self.assertEqual(len(self.api._apps), 1)

    def test_source_history_blocks_removal(self):
        (self.folder / '.git').mkdir()
        self.assertEqual(self.execute(self.path)['skipped_count'], 1)
        self.assertTrue(self.file.exists())

    def test_expired_selection_cannot_be_replayed(self):
        self.execute(self.path)
        self.folder.mkdir()
        self.file.write_text('new')
        self.assertEqual(self.execute(self.path)['skipped_count'], 1)
        self.assertEqual(self.file.read_text(), 'new')

    def test_reveal_selected_file(self):
        with patch('cleaner.api.subprocess.Popen') as launch:
            self.api.reveal(str(self.file))
            launch.assert_called_once_with(['explorer', '/select,', str(self.file)])
