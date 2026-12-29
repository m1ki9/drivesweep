"""Identify possible leftovers and directories worth inspecting, using scan metadata only.

Dates are evidence of changes, never proof that a directory is unused.
Folder candidates require a fresh validation before deletion.
"""
from __future__ import annotations

import os
import time

from cleaner.delete import USER_FOLDERS, protected_reason
from cleaner.scan import DriveScan, nc, under

DAY = 86400
MB = 1024**2
GB = 1024**3
# In Program Files / ProgramData, folders from these vendors are shared runtimes, SDKs and drivers.
SYSTEM_VENDORS = ("microsoft", "windows", "common files", "dotnet", "reference assemblies", "msbuild", "iis",
                  "internet explorer", "uninstall information", "modifiablewindowsapps", "package cache", "intel",
                  "nvidia", "amd", "realtek", "dell", "hp", "lenovo", "asus", "installshield", "java")



def steam_leftovers(drive: str, steam: dict) -> list[dict]:
    """Game folders, downloads, shader caches and workshop items Steam itself no longer uses."""
    out = []
    for lib, apps in steam["libraries"].items():
        apps_dir = os.path.join(lib, "steamapps")
        if nc(lib)[:2] != nc(drive)[:2] or not os.path.isdir(apps_dir):
            continue
        installed = {a["installdir"].lower() for a in apps.values()}
        for name in _listdir(os.path.join(apps_dir, "common")):
            if name.lower() not in installed:
                out.append((os.path.join(apps_dir, "common", name), f"Files left behind by a game you uninstalled in Steam."))
        for sub, what in (("shadercache", "Shader cache"), (r"workshop\content", "Workshop items"), ("compatdata", "Proton data")):
            for name in _listdir(os.path.join(apps_dir, sub)):
                if name.isdigit() and name not in apps:
                    out.append((os.path.join(apps_dir, sub, name), f"{what} for a game that's no longer installed."))
        for sub in ("downloading", "temp"):
            for name in _listdir(os.path.join(apps_dir, sub)):
                appid = name.split("_")[1] if name.startswith("state_") else name
                app = apps.get(appid)
                if not app or app["state"] == "4":  # 4 = fully installed, nothing pending
                    out.append((os.path.join(apps_dir, sub, name), "Unfinished Steam download or update that's no longer needed."))
    return [{"path": p, "detail": d} for p, d in out]


def _listdir(path: str) -> list[str]:
    try:
        return os.listdir(path)
    except OSError:
        return []


def find(drive: str, scan: DriveScan, evidence: dict, known_names: list[str], skip: list[str], used_by) -> list[dict]:
    """Walks the drive from the top and returns candidates as dicts: group, path, size, title, detail, last."""
    now = time.time()
    hard, soft = evidence["hard"], evidence["soft"]
    launched = evidence["launched"]
    since = evidence["remembers_since"]
    # Only use negative launch evidence when the available record spans several months.
    records = bool(launched) and since is not None and now - since > 90 * DAY
    program_areas = [nc(p) for p in (os.environ.get("ProgramFiles", ""), os.environ.get("ProgramFiles(x86)", ""),
                                     os.environ.get("ProgramData", "")) if p]
    out: list[dict] = []

    # Compare ancestors once rather than testing every installed path for every directory.
    blocked = set(skip) | set(hard)
    contains_blocked = set()
    if any(under(nc(drive), b) for b in blocked):
        return []
    for item in blocked:
        parent = os.path.dirname(item)
        while parent != item and parent not in contains_blocked:
            contains_blocked.add(parent)
            item, parent = parent, os.path.dirname(parent)
    profile = nc(os.environ["USERPROFILE"]) if os.environ.get("USERPROFILE") else None

    users = nc(os.path.join(drive, "Users"))
    program_areas.extend(nc(os.path.join(drive, p)) for p in ("Program Files", "Program Files (x86)", "ProgramData"))

    def review(k: str, group: str, reason: str) -> dict:
        return {"group": group, "action": "checked_delete", "last": scan.newest[k], "last_kind": "changed",
                "count": scan.count[k], "detail": reason}

    def dependency(k: str) -> str | None:
        parent = scan.markers.get(os.path.dirname(k), set())
        name = os.path.basename(k)
        if name == "node_modules" and "package.json" in parent and parent & {"package-lock.json", "npm-shrinkwrap.json"}:
            return "Node dependencies. Check for local edits and verify npm ci works before removing."
        if name in (".venv", "venv") and "pyvenv.cfg" in scan.markers.get(k, ()) and "requirements.txt" in parent:
            return "Python environment. Check for local files and unlisted packages before rebuilding."
        return None

    def judge(path: str, k: str) -> dict | None | bool:
        """A candidate dict, False = don't look inside, None = look inside."""
        size = scan.size.get(k, 0)
        changed_at = scan.newest_big.get(k) or scan.newest.get(k) or now
        touched_at = scan.newest.get(k) or now
        changed, touched = now - changed_at, now - touched_at
        ran = launched.get(k)
        pointed = any(under(s, k) or under(k, s) for s in soft)
        area = next((a for a in program_areas if under(k, a)), None)
        in_program_area = area is not None
        if area:  # e.g. Program Files\Microsoft SQL Server\150: every folder on the way counts
            parts = k[len(area):].strip("\\").split("\\")
            if any(p.startswith(SYSTEM_VENDORS) or (len(_key(p)) >= 4 and any(_key(p) in n for n in known_names)) for p in parts):
                return False
        if used_by(path) or (ran and now - ran < 180 * DAY):
            return False if dependency(k) else None
        if k in scan.incomplete:
            return None
        dep = dependency(k)
        if dep:
            if not pointed and not in_program_area and touched >= 30 * DAY:
                return review(k, "dependencies", dep)
            return False
        if k in scan.markers or k in scan.containers:
            return None  # descend into project containers, keeping source trees out of cleanup

        personal = scan.personal.get(k, 0)
        installer = scan.installer.get(k, 0) / max(size, 1)
        if personal or k in scan.valuable or (installer and not scan.has_exe.get(k)):
            # A single save, database, source file or photo can matter more than GBs of data.
            if not in_program_area and not pointed and touched >= 60 * DAY:
                if personal:
                    return review(k, "personal", "Contains documents or media. Verify your backup first.")
                if k in scan.valuable and (not installer or scan.has_exe.get(k)):
                    return review(k, "data", "May contain source code, saves, backups or databases. Check carefully.")
                return review(k, "archives", "Contains compressed archives or disk images. Check for unique files.")
            return None
        if installer >= 0.6 and size >= 200 * MB and touched > 30 * DAY and not pointed:
            return {"group": "installers", "last": touched_at, "last_kind": "changed",
                    "detail": f"Setup files and archives account for {round(installer * 100)}%. Verify installation first."}
        if scan.has_exe.get(k):
            if size < 200 * MB:
                return None
            if records:
                if changed < 60 * DAY:
                    return None
                if ran:
                    last, kind, why = ran, "opened", "Last recorded launch was at least 180 days ago."
                else:
                    last, kind, why = changed_at, "changed", "Windows has no record of it being opened."
            else:
                if pointed or changed < 365 * DAY:
                    return None
                last, kind, why = changed_at, "changed", "No matching shortcut found. Large files have not changed in a year."
            return {"group": "games", "detail": why, "last": last, "last_kind": kind}
        if touched >= 30 * DAY and not pointed and not in_program_area:
            return review(k, "old", "No known program references. Check what is inside.")
        return None

    stack = [drive]
    while stack:
        parent = stack.pop()
        pk = nc(parent)
        for kid in scan.kids.get(pk, []):
            k = nc(kid)
            size = scan.size.get(k, 0)
            name = os.path.basename(k)
            if size < 25 * MB or k in blocked or k in scan.estimated:
                continue
            if name.startswith(("onedrive", "dropbox", "google drive", "icloud")) or name in {
                "appdata", ".git", ".svn", ".ssh", ".aws", ".gnupg", "windowsapps", "system volume information"
            }:
                continue
            if name in {"node_modules", ".venv", "venv"}:
                if not dependency(k) or k in scan.incomplete or k in contains_blocked:
                    continue
            elif (pk in scan.markers and pk != profile) or (k in scan.hidden and k != profile) or name.startswith("."):
                continue
            # Windows protects both Users and the profile folder. Descend through these
            # containers to reach this user's Downloads/Desktop, never another profile.
            if pk == users and k != profile:
                continue
            if protected_reason(kid):
                if k == users or k == profile or not protected_reason(os.path.join(kid, "x")):
                    stack.append(kid)
                continue
            if name in USER_FOLDERS or k == profile or k in contains_blocked:
                stack.append(kid)
                continue
            verdict = judge(kid, k)
            if verdict:
                out.append(verdict | {"path": kid, "size": size, "title": os.path.basename(kid)})
            elif verdict is None:
                stack.append(kid)
    return out


def _key(text: str) -> str:
    return "".join(ch for ch in text.lower() if ch.isalnum())
