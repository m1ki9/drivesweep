import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from cleaner import junk
from cleaner.scan import DriveScan


class CacheScanTests(unittest.TestCase):
    def test_open_never_rewalks_skipped_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            scan = DriveScan(Path(tmp).anchor)
            cache = [('test', 'Test', 'Test cache', [tmp])]
            with patch.object(junk, 'CACHES', cache), patch.object(junk, 'folder_bytes', return_value=2000000) as measure:
                junk.scan_cache_sizes(scan)
                junk.scan_cache_sizes(scan)
                for _ in range(2):
                    self.assertEqual(junk.caches(scan.root, scan)[0]['size'], 2000000)
                measure.assert_called_once_with(tmp)
