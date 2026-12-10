import asyncio
import html
import time
from pathlib import Path
import os
import signal

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import ChosenInlineResult, InlineKeyboardButton, InlineKeyboardMarkup
from src.init import bot, logger

MAX_LINES = 2000
MAX_MSG_LEN = 4096

active_processes = {}

def kill_process(key, force=False):
    proc = active_processes.get(key)
    if proc is None or proc.returncode is not None:
        return False
    
    sig = signal.SIGKILL if force else signal.SIGTERM
    try:
        os.killpg(proc.pid, sig)
    except ProcessLookupError:
        return False
    
    return True

def terminal_keyboard(command):
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=" ", style="primary", switch_inline_query_current_chat=command)
            ]
        ]
    )


def _clip(text, limit):
    if len(text) <= limit:
        return text

    tail = text[-limit:]
    first_newline = tail.find("\n")
    if first_newline != -1:
        tail = tail[first_newline + 1:]

    return tail


def _render(command, stdout_lines, stderr_lines, running=True, exit_code=None, elapsed_ms=None):
    header = f"<tg-emoji emoji-id='5345778951031658558'>✅</tg-emoji> <code>{html.escape(command)}</code>"

    if running:
        footer = "<tg-emoji emoji-id='5960751816084820359'>⏲️</tg-emoji> Running..."
    else:
        elapsed = f"{elapsed_ms:.0f}ms" if elapsed_ms is not None else "?"
        code = exit_code if exit_code is not None else "?"
        footer = f"<tg-emoji emoji-id='5960751816084820359'>⏲️</tg-emoji> {elapsed}  |  exit: {code}"

    sections = []
    for emoji, label, lines, limit in (
        ("6019094432790354513", "Stdout:", stdout_lines, 2048),
        ("6019155812167981039", "Stderr:", stderr_lines, 1024),
    ):
        body = html.escape("\n".join(lines)) if lines else "(empty)"
        body = _clip(body, limit)
        sections.append(
            f"<tg-emoji emoji-id='{emoji}'>💬</tg-emoji> {label}\n"
            f"<pre><code class='language-bash'>{body}</code></pre>"
        )

    return "\n\n".join([header, *sections, "\n" + footer])


async def _drain(stream, sink):
    while True:
        line = await stream.readline()
        if not line:
            break
        text = line.decode(errors="replace").rstrip()
        if text and len(sink) < MAX_LINES:
            sink.append(text)


async def _update_message(status, text):
    try:
        await status.edit_text(text, parse_mode="HTML")
    except TelegramBadRequest as e:
        if "not modified" not in e.message:
            await status.answer(text, parse_mode="HTML")


async def _update_inline(inline_message_id, text, command):
    try:
        await bot.edit_message_text(text, inline_message_id=inline_message_id, parse_mode="HTML", reply_markup=terminal_keyboard(command))
    except TelegramBadRequest as e:
        if "not modified" not in e.message:
            logger.warning("Could not update inline terminal message: %s", e.message)


async def execute(message, command):
    start = time.monotonic()

    inline_id = None
    status = None
    if isinstance(message, ChosenInlineResult):
        inline_id = message.inline_message_id
        key = ("inline", inline_id) if inline_id else ("inline-user", message.from_user.id, time.monotonic_ns())
        if not inline_id:
            status = await bot.send_message(
                message.from_user.id, _render(command, [], []), parse_mode="HTML"
            )
            key = f"{status.chat.id}:{status.message_id}"
    else:
        status = await message.answer(_render(command, [], []), parse_mode="HTML")
        key = f"{status.chat.id}:{status.message_id}"

    async def update(text):
        if inline_id:
            await _update_inline(inline_id, text, command)
        else:
            await _update_message(status, text)

    if inline_id:
        await update(_render(command, [], []))

    proc = await asyncio.create_subprocess_exec(
        "/bin/bash", "-c", command,
        cwd=str(Path.home()),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        start_new_session=True,
    )
    active_processes[key] = proc

    stdout_lines = []
    stderr_lines = []
    out_task = asyncio.create_task(_drain(proc.stdout, stdout_lines))
    err_task = asyncio.create_task(_drain(proc.stderr, stderr_lines))

    try:
        last_count = 0
        while True:
            count = len(stdout_lines) + len(stderr_lines)
            if count != last_count:
                last_count = count
                await update(_render(command, stdout_lines, stderr_lines))
            try:
                await asyncio.wait_for(proc.wait(), timeout=0.2)
                break
            except asyncio.TimeoutError:
                continue
    finally:
        await asyncio.gather(out_task, err_task)
        active_processes.pop(key, None)

    elapsed_ms = (time.monotonic() - start) * 1000
    await update(
        _render(command, stdout_lines, stderr_lines,
                running=False, exit_code=proc.returncode, elapsed_ms=elapsed_ms),
    )

    if inline_id:
        try:
            await bot.edit_message_reply_markup(
                inline_message_id=inline_id, reply_markup=terminal_keyboard(command)
            )
        except TelegramBadRequest as e:
            if "not modified" not in e.message:
                logger.warning("Could not update terminal keyboard: %s", e.message)
