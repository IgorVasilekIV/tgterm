from src import utils, terminal, systemd, docker
from src.init import logger, bot, router

import asyncio
from aiogram import types, Router, F, exceptions
from aiogram.filters import Command, CommandObject
from aiogram.types import Message, CallbackQuery, LinkPreviewOptions, InlineQuery, InlineQueryResultArticle

@router.message(Command("start"))
async def start_cmd(message: Message):
    repo_url, commit_url, commit_hex = utils.get_commit()
    
    await message.answer(
        "Bot work properly\n\n"
        f"Version: <a href='{commit_url}'>{utils.get_version()}#{commit_hex}</a>\n"
        f"Uptime: {utils.get_uptime()}\n\n"
        "Use /help to get help information",
        parse_mode="HTML",
        reply_markup=utils.inline_kb,
        link_preview_options=LinkPreviewOptions(is_disabled=True)
    )
    
@router.message(Command("help"))
async def help_cmd(message: Message):
    await message.answer(
        "Available commands:\n"
        "/start - Check bot status\n"
        "/help - Get help information\n"
        "/terminal - Access the terminal\n\n"
        "Use the buttons below to access system information.",
        parse_mode="HTML",
        reply_markup=utils.inline_kb,
        link_preview_options=LinkPreviewOptions(is_disabled=True)
    )
    
@router.message(Command("terminal"))
async def terminal_cmd(message: Message, command: CommandObject):
    args = command.args
    if not args:
        await message.answer("Please provide a command to execute. Usage: /terminal <command>")
        return
    
    await terminal.execute(message, args)



@router.message(Command("systemd"))
async def systemd_cmd(message: Message, command: CommandObject):
    args = command.args
    if not args:
        await utils._send_systemd_table(message)
        return
    args = args.split()
    flags = set(args) & {"--add", "--rm"}
    name = " ".join(w for w in args if not w.startswith("--"))
    
    if "--add" in flags:
        if name and await systemd.add_service(name):
            await message.answer("Successfully added")
        else:
            await message.answer("Error. Try to use another name")
    elif "--rm" in flags:
        if name and await systemd.remove_service(name):
            await message.answer("Successfully removed")
        else:
            await message.answer("Error. Try to use another name")
    else:
        await message.answer("Use <code>--add</code> to add service, or <code>--rm</code> to remove", parse_mode="HTML")


@router.callback_query(F.data == "inl_systemd")
async def inline_systemd_callback(callback: CallbackQuery):
    await utils._send_systemd_table(callback)
    
@router.callback_query(F.data == "inl_docker")
async def inline_docker_callback(callback: CallbackQuery):
    await utils._send_docker_table(callback)
    
    
@router.inline_query()
async def inline_terminal(query: InlineQuery):
    command = query.query.strip()
    if not command:
        return
    
    result = InlineQueryResultArticle(
        id="terminal_exec",
        title="Execute Command",
        input_message_content=types.InputTextMessageContent(
            message_text=f"Executing command: <code>{command}</code>",
            parse_mode="HTML"
        ),
        description=f"Execute the command: {command}",
        reply_markup=terminal.terminal_keyboard(command),
    )
    await query.answer(results=[result], cache_time=0)
    
@router.chosen_inline_result(F.result_id == "terminal_exec")
async def inline_terminal_exec(chosen: types.ChosenInlineResult):
    command = chosen.query.strip()
    if not command:
        return
    
    await terminal.execute(chosen, command)