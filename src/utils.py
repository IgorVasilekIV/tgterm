import git
import re
import time
from datetime import datetime
from html import escape
from src.init import START_TIME

def get_commit() -> tuple[str, str, str]:
    """
    Get the current git repository url, commit url, and short commit hash
    """
    repo = git.Repo(search_parent_directories=True)
    repo_url = repo.remotes.origin.url
    
    if repo_url.startswith("git@"):
        repo_url = repo_url.replace("git@", "https://").replace("com:", "com/")
    
    commit_hex = repo.head.commit.hexsha
    
    base_url = re.sub(f"\\.git$", "", repo_url)
    commit_url = f"{base_url}/commit/{commit_hex}"
    
    return repo_url, commit_url, commit_hex[:7]

def get_version() -> str:
    """
    Get the current version of the bot from the git repository
    """
    repo = git.Repo(search_parent_directories=True)
    tags = sorted(repo.tags, key=lambda t: t.commit.committed_datetime)
    
    if tags:
        return str(tags[-1])
    else:
        return "beta"
    
def get_uptime() -> str:
    """
    Get the uptime of bot in a human-readable format
    """
    uptime_seconds = time.time() - START_TIME
    
    days, remainder = divmod(uptime_seconds, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, seconds = divmod(remainder, 60)
    
    return f"{int(days)}d {int(hours)}h {int(minutes)}m {int(seconds)}s"

def _fmt_bytes(size) -> str:
    if not size:
        return "-"
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.1f} {unit}"
        size /= 1024

def _fmt_cpu(ns) -> str:
    if not ns:
        return "-"
    return f"{ns / 1e9:.1f} s"

def _fmt_ts(us) -> str:
    if not us:
        return "-"
    try:
        return datetime.fromtimestamp(us / 1e6).strftime("%Y-%m-%d %H:%M:%S")
    except (ValueError, OverflowError):
        return str(us)

def _fmt_status(info: dict) -> str:
    state = info.get("ActiveState") or "-"
    sub = info.get("SubState")
    if sub and sub not in ("running", "dead"):
        state = f"{state}/{sub}"
    return escape(str(state))

def _fmt_cmd(exec_start) -> str:
    if not exec_start:
        return "-"
    try:
        entry = exec_start[0]
        argv = entry[1] if isinstance(entry, (list, tuple)) and len(entry) > 1 else entry
        if isinstance(argv, (list, tuple)):
            argv = " ".join(str(a) for a in argv)
        return escape(str(argv))
    except Exception:
        return escape(str(exec_start))

def build_table(services: list[dict]) -> str:
    """
    Build an HTML table of systemd services, one column per service
    """
    cells = [
        lambda s: s.get("Name") or "-",
        _fmt_status,
        lambda s: s.get("PID") or "-",
        lambda s: _fmt_bytes(s.get("MemoryCurrent")),
        lambda s: _fmt_cpu(s.get("CPUUsageNSec")),
        lambda s: s.get("TasksCurrent") or "-",
        lambda s: _fmt_ts(s.get("ActiveEnterTimestamp")),
        lambda s: s.get("User") or "-",
        lambda s: _fmt_cmd(s.get("ExecStart")),
    ]
    names = ["Service", "Status", "PID", "Memory", "CPU", "Tasks", "Started", "User", "Command"]

    header = "<tr><th>Property</th>" + "".join(f"<th>{escape(s.get('Name') or '-')}</th>" for s in services) + "</tr>"
    rows = []
    for name, get in zip(names, cells):
        rows.append(
            "<tr>"
            + f"<th>{escape(name)}</th>"
            + "".join(f"<td>{_cell(get(s))}</td>" for s in services)
            + "</tr>"
        )

    return f"<table>{header}{''.join(rows)}</table>"

def _cell(value) -> str:
    return escape(str(value))