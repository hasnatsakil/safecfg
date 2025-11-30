```markdown
# configkeep

A small, fast, production-oriented JSON-driven backup utility for configuration files and small snapshots.

Features
- Read a JSON config describing files to backup and a backup folder name.
- Expand `~` and environment variables, preserve absolute-path structure.
- Copy files while preserving metadata (mtime, permissions).
- Dry-run mode, recursive directory copy, optional creation of a compressed archive.
- Structured logging, sensible exit codes for automation.

Install
- Clone repository and install with pip:
  python3 -m pip install --user .

Quick start
1. Prepare a config (example provided in `config.json`):
   {
     "files_to_backup": [
       "/etc/hosts",
       "~/my_app/settings.conf",
       "/non/existent/file.log"
     ],
     "backup_directory_name": "system_backups"
   }

2. Dry run to see what would happen:
   python3 backup.py --config config.json --dry-run

3. Run the real backup:
   python3 backup.py --config config.json

4. Create an archive of the created backup (after a real run):
   python3 backup.py --config config.json --archive

CLI
- --config / -c   Path to JSON config (default: config.json)
- --dest-root / -d Base directory for backups (default: current working directory)
- --log / -l      Path to log file (default: backup_log.txt)
- --dry-run       Show actions without copying
- --archive       Create a .tar.gz archive of the backup (runs after copying)
- --recursive     Copy directories recursively

Config file
- files_to_backup: array of strings. Paths may use `~` or environment variables.
- backup_directory_name: single folder name (no slashes).

Exit codes
- 0: success (no copy failures)
- 2: configuration / validation error
- 3: one or more file copy failures

Security & notes
- The tool copies files as the user who runs it; root-only files require running with elevated privileges (use with care).
- Backups preserve metadata (mtime, perms). Ownership may be preserved only with appropriate privileges.
- Be careful not to commit config files containing secrets into version control.

Contributing
- Open an issue or a PR; include a clear description and a small test case.
- Tests and CI are included as a starting point.

License
- MIT
```