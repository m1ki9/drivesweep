<p align="center"><img src="cleaner/ui/logo.png" width="96" alt=""></p>

<h1 align="center">DriveSweep</h1>

<p align="center">A Windows app that finds what's filling your drives and actually frees the space.</p>

## Download

1. Go to [**Releases**](https://github.com/m1ki9/drivesweep/releases/latest) and download `DriveSweep.exe`.
2. Double-click it and allow the administrator prompt.
   Windows may first say *"Windows protected your PC"* because the app isn't code-signed:
   click **More info → Run anyway**.
3. That's it. The first run puts **DriveSweep** on your Desktop and in the Start menu, so you can
   delete the downloaded file. Downloading a newer version and running it once updates the app.

Needs Windows 10 or 11 (it uses the Edge WebView2 that comes with Windows).
To remove DriveSweep, delete its shortcuts and the folder `%LOCALAPPDATA%\Programs\DriveSweep`.

## What it does

When it opens, DriveSweep scans all your drives in the background, so by the time you pick one the
results are ready. For each drive you get four tabs:

- **Recommended**: select **Old folders** or **Project dependencies** to find folders worth checking, even
  without an installed app. See the size, file count, latest change and what triggered the suggestion.
  Local cleanup choices below it include caches, installers, possible program leftovers, duplicate
  copies and old files. Nothing in Recommended is checked by default.
- **Apps**: installed programs and Microsoft Store apps with their icon, size and when they were last opened.
  - **Delete** runs the app's own uninstaller, waits for it to really finish, then offers to delete the
    folders it left behind (AppData, ProgramData, Program Files).
  - **Move** puts an app on another drive: its program folder and data folders are copied to
    `X:\Moved apps\<app>`, checked, then removed here. A link is left in the old place, so the app,
    its shortcuts and its uninstaller keep working exactly as before.
- **Cache & temp**: Windows temp and update files, browser, Discord, Spotify, GPU and developer caches,
  and the Recycle Bin.
- **Explore folders**: a tree of the whole drive, biggest first. Click a folder to expand it; colored bars
  show how much of its parent folder each item takes.

Deleting is **permanent** (not the Recycle Bin), always after a confirmation that lists everything and its size.

## Folder recommendations

Select a folder or file in Recommended to include it in the total. The arrow opens its location in Explorer.
Deletion is permanent after confirmation. Scanned recommendations are rechecked for changes in size,
file count and latest modification, running apps, protected paths, links and cloud placeholders.
Folders start at 25 MB and 30 days unchanged, or 60 days for personal data and archives.

**What the dates mean.** The newest file modification time in a subtree is evidence of change,
not a record of use. Reading a file may leave this date unchanged. Folder sizes are logical sizes.
Compression, sparse files and hard links can make actual free space differ. See
[Windows file times](https://learn.microsoft.com/en-us/windows/win32/sysinfo/file-times) and
[NTFS disk space accounting](https://learn.microsoft.com/en-us/troubleshoot/windows-server/backup-and-storage/disk-space-problems-on-ntfs-volumes).

**What is included.** DriveSweep reports the outermost qualifying folder once. If recent activity
or a known app rules out a parent, older siblings can still qualify. Files such as personal media,
archives and databases trigger special warnings. Inside recognised projects the folder panel looks
for old node_modules with package.json and an npm lockfile, or a Python virtual environment with
pyvenv.cfg and a requirements.txt in its parent. Check for local changes and confirm you can
rebuild in a separate directory before cleanup. See [npm ci](https://docs.npmjs.com/cli/commands/npm-ci/)
and [Python environments](https://docs.python.org/3/library/venv.html).

**What is skipped.** The folder panel avoids protected Windows areas, other profiles under Users,
known installation paths, detected sync roots and folders with incomplete scans. It checks program,
launcher, process and shortcut references and considers Windows Prefetch launch dates when available.
These signals cannot detect every app, cloud account or backup. Rescan after installing software or
changing files. Recommendations are local and require no network service.

## License

DriveSweep is free and open source under the [MIT License](LICENSE).
