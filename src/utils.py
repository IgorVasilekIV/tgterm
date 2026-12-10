import git
import re
import time
from datetime import datetime
from html import escape
from src.init import START_TIME
from src import systemd, docker
from docker.errors import NotFound
from aiogram.types import Message, CallbackQuery, InputRichMessage, InlineKeyboardMarkup, InlineKeyboardButton

inline_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [InlineKeyboardButton(text="Systemd", style="primary", icon_custom_emoji_id='6019462434178211398', callback_data="inl_systemd"),
        InlineKeyboardButton(text="Docker", style="primary", icon_custom_emoji_id='6024106569430472546', callback_data="inl_docker")],
    ]
)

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

async def _send_systemd_table(target: Message | CallbackQuery):
    services = await systemd.get_services()
    if not services:
        text = "You don't have any services. Add them via /systemd <service>"
        if isinstance(target, CallbackQuery):
            await target.answer(text)
        else:
            await target.reply(text)
        return

    infos = []
    for service in services:
        name = service if isinstance(service, str) else service.get("name")
        if not name:
            continue
        info = await systemd.get_service_info(name)
        if info:
            infos.append(info)

    if not infos:
        text = "Could not get any service info"
        if isinstance(target, CallbackQuery):
            await target.answer(text)
        else:
            await target.reply(text)
        return

    table = build_table(infos)
    if isinstance(target, CallbackQuery):
        await target.message.edit_text(rich_message=InputRichMessage(html=table), reply_markup=inline_kb)
        await target.answer()
    else:
        await target.answer_rich(InputRichMessage(html=table), reply_markup=inline_kb)

def _fmt_docker_status(info: dict) -> str:
    state = info.get("state") or {}
    status = state.get("Status") or info.get("status") or "-"
    if state.get("OOMKilled"):
        status = "OOMKilled"
    elif state.get("Paused"):
        status = "paused"
    return escape(str(status))

def _fmt_docker_mem(mem: str) -> str:
    if not mem:
        return "-"
    try:
        usage, limit = mem.split(" / ")
        return f"{_fmt_bytes(int(usage))} / {_fmt_bytes(int(limit))}"
    except (ValueError, TypeError):
        return mem

def _fmt_docker_ports(ports) -> str:
    if not ports:
        return "-"
    out = []
    for binding, targets in ports.items():
        for t in targets or []:
            out.append(f"{binding}:{t.get('HostPort')}")
    return escape(", ".join(out) or "-")

def _fmt_docker_image(image) -> str:
    if not image:
        return "-"
    tags = image if isinstance(image, list) else [image]
    return escape(", ".join(str(t) for t in tags) or "-")

def build_docker_table(containers: list[dict]) -> str:
    """
    Build an HTML table of docker containers, one column per container
    """
    cells = [
        lambda c: c.get("id") or "-",
        _fmt_docker_status,
        lambda c: _fmt_docker_image(c.get("image")),
        lambda c: f"{c.get('cpu')}%" if c.get("cpu") is not None else "-",
        lambda c: _fmt_docker_mem(c.get("mem")),
        lambda c: _fmt_docker_ports(c.get("ports")),
        lambda c: c.get("RestartPolicy", {}).get("Name") or "-",
        lambda c: c.get("created", "")[:19] or "-",
        lambda c: " ".join(c.get("cmd") or []) or "-",
    ]
    names = ["ID", "Status", "Image", "CPU", "Memory", "Ports", "Restart", "Created", "Command"]

    header = "<tr><th>Property</th>" + "".join(f"<th>{escape(c.get('id') or '-')}</th>" for c in containers) + "</tr>"
    rows = []
    for name, get in zip(names, cells):
        rows.append(
            "<tr>"
            + f"<th>{escape(name)}</th>"
            + "".join(f"<td>{_cell(get(c))}</td>" for c in containers)
            + "</tr>"
        )

    return f"<table>{header}{''.join(rows)}</table>"

async def _send_docker_table(target: Message | CallbackQuery):
    containers = docker.list_containers()
    if not containers:
        text = "No containers found"
        if isinstance(target, CallbackQuery):
            await target.answer(text)
        else:
            await target.reply(text)
        return

    infos = []
    for name in containers:
        try:
            infos.append(docker.get_container(name))
        except NotFound:
            continue

    if not infos:
        text = "Could not get any container info"
        if isinstance(target, CallbackQuery):
            await target.answer(text)
        else:
            await target.reply(text)
        return

    table = build_docker_table(infos)
    if isinstance(target, CallbackQuery):
        await target.message.edit_text(rich_message=InputRichMessage(html=table), reply_markup=inline_kb)
        await target.answer()
    else:
        await target.answer_rich(InputRichMessage(html=table), reply_markup=inline_kb)
