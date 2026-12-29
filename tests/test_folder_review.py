"""Folder recommendations use metadata only. Fixtures never scan the host drive."""
import os
import tempfile
import time
import unittest
from unittest.mock import patch

from cleaner import unused
from cleaner.scan import DriveScan, nc


class FolderReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.enterContext(patch.object(unused, "MB", 1024))  # KB fixtures
        self.evidence = {"hard": [], "soft": [], "launched": {}, "remembers_since": None}

    def put(self, path, kb=110, days=100):
        target = os.path.join(self.root, path)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "wb") as file:
            file.truncate(kb * 1024)
        t = time.time() - days * unused.DAY
        os.utime(target, (t, t))

    def scan(self):
        s = DriveScan(self.root)
        s.estimated.clear()
        s.run()
        return s

    def find(self, scan=None, skip=(), used_by=lambda path: []):
        found = unused.find(self.root, scan or self.scan(), self.evidence, [], list(skip), used_by)
        return {os.path.basename(i["path"]): i for i in found}

    def test_folder_is_checked_and_not_double_counted(self):
        self.put("Forgotten/assets/a.bin")
        self.put("Forgotten/b.dat", 40)
        found = self.find()
        self.assertEqual(list(found), ["Forgotten"])
        item = found["Forgotten"]
        self.assertEqual((item["action"], item["count"], item["size"]), ("checked_delete", 2, 150 * 1024))

    def test_recent_small_change_and_minimums(self):
        self.put("Recent/a.bin")
        self.put("Recent/new.txt", 1, 3)
        self.put("TooSmall/a.bin", 24)
        self.put("Older/a.bin", 25, 61)
        self.assertEqual(list(self.find()), ["Older"])

    def test_protected_profile_ancestors(self):
        self.root = "Z:\\"
        s = DriveScan(self.root)
        with patch.dict(os.environ, {"USERPROFILE": r"Z:\Users\Me"}):
            for user in ("Me", "Other"):
                parent = self.root
                for part in ["Users", user, "Downloads", "Collection"]:
                    child = os.path.join(parent, part)
                    if child not in s.kids.setdefault(nc(parent), []):
                        s.kids[nc(parent)].append(child)
                    s.size[nc(child)] = 200_000
                    s.newest[nc(child)] = time.time() - 150 * unused.DAY
                    s.count[nc(child)] = 1
                    parent = child
            result = unused.find(self.root, s, self.evidence, [], [], lambda p: [])
            self.assertEqual([r["path"] for r in result], [r"Z:\Users\Me\Downloads\Collection"])

    def test_data_outweighs_setup_files(self):
        self.put("Archive/photos.zip", 400, 500)
        self.put("Mixed/setup.exe", 400, 500)
        self.put("Mixed/only-copy.pdf", 1, 500)
        self.put("Important/database.sqlite", 400, 500)
        found = self.find()
        self.assertEqual({k: v["group"] for k, v in found.items()},
                         {"Archive": "archives", "Mixed": "personal", "Important": "data"})
        self.assertTrue(all(r["action"] == "checked_delete" for r in found.values()))

    def test_exclude_cloud_partial_referenced_recently_used_and_running(self):
        for folder in ("Sync", "OneDrive - Team", "Dropbox", "Incomplete", "Shortcut", "Running", "Launched",
                       "Container/Installed", "Container/Other", "Ignored"):
            self.put(folder + "/data.bin")
        path = lambda name: nc(os.path.join(self.root, name))
        self.evidence["soft"].append(path("Shortcut"))
        self.evidence["hard"].append(path("Container/Installed"))
        self.evidence["launched"][path("Launched")] = time.time()
        scan = self.scan()
        scan.incomplete.add(path("Incomplete"))
        scan.hidden.add(path("Ignored"))
        result = self.find(scan, [path("Sync")], lambda p: nc(p) == path("Running"))
        self.assertEqual(list(result), ["Other"])

    def test_project_dependencies_require_manifests(self):
        self.put("Code/demo/package.json", 1)
        self.put("Code/demo/package-lock.json", 1)
        self.put("Code/demo/node_modules/lib/index.js")
        self.put("Code/demo/src/data.bin")
        self.put("Code/incomplete/package.json", 1)
        self.put("Code/incomplete/node_modules/data.bin")
        self.put("Python/requirements.txt", 1)
        self.put("Python/.venv/pyvenv.cfg", 1)
        self.put("Python/.venv/python.exe")
        found = self.find()
        self.assertEqual(set(found), {"node_modules", ".venv"})
        self.assertTrue(all(r["group"] == "dependencies" and r["action"] == "checked_delete" for r in found.values()))

    def test_review_items_require_checks(self):
        from cleaner import junk
        self.put("Folder/file.bin", 1500)
        with patch.object(junk, "U", "Z:\\TestUser"), patch.object(junk, "caches", return_value=[]), patch.object(junk, "recycle_bin", return_value=(2**22, 1)), \
                patch.object(junk, "_hiberfil", return_value=0), patch.object(junk, "_known_app_names", return_value=[]):
            found = junk.suggestions(self.root, self.scan(), [], [])
        self.assertEqual({item["action"] for item in found}, {"checked_delete", "recycle"})
        self.assertTrue(all(item["risk"] == "review" for item in found))
