from src import utils, terminal, systemd
from src.init import logger, bot, router

import asyncio
from aiogram import types, Router, F, exceptions
from aiogram.filters import Command, CommandObject
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, LinkPreviewOptions, InlineQuery, InlineQueryResultArticle, InputRichMessage


inline_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [InlineKeyboardButton(text="Systemd", style="primary", icon_custom_emoji_id='6019462434178211398', callback_data="inl_systemd"),
        InlineKeyboardButton(text="Docker", style="primary", icon_custom_emoji_id='6024106569430472546', callback_data="inl_docker")],
    ]
)

@router.message(Command("start"))
async def start_cmd(message: Message):
    repo_url, commit_url, commit_hex = utils.get_commit()
    
    await message.answer(
        "Bot work properly\n\n"
        f"Version: <a href='{commit_url}'>{utils.get_version()}#{commit_hex}</a>\n"
        f"Uptime: {utils.get_uptime()}\n\n"
        "Use /help to get help information",
        parse_mode="HTML",
        reply_markup=inline_kb,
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
        reply_markup=inline_kb,
        link_preview_options=LinkPreviewOptions(is_disabled=True)
    )
    
@router.message(Command("terminal"))
async def terminal_cmd(message: Message, command: CommandObject):
    args = command.args
    if not args:
        await message.answer("Please provide a command to execute. Usage: /terminal <command>")
        return
    
    await terminal.execute(message, args)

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

    table = utils.build_table(infos)
    if isinstance(target, CallbackQuery):
        await target.message.edit_text(rich_message=InputRichMessage(html=table), reply_markup=inline_kb)
        await target.answer()
    else:
        await target.answer_rich(InputRichMessage(html=table), reply_markup=inline_kb)


@router.message(Command("systemd"))
async def systemd_cmd(message: Message, command: CommandObject):
    args = command.args
    if not args:
        await _send_systemd_table(message)
        return
    args = args.split()
    flags = set(args) & {"--add", "--rm"}
    name = " ".join(w for w in args if not w.startswith("--"))
    
    if "--add" in flags:
        if name and await systemd.add_service(name):
            await message.answer("Succesfully added")
        else:
            await message.answer("Error. Try to use another name")
    elif "--rm" in flags:
        if name and await systemd.remove_service(name):
            await message.answer("Succesfully removed")
        else:
            await message.answer("Error. Try to use another name")
    else:
        await message.answer("Use <code>--add</code> to add service, or <code>--rm</code> to remove", parse_mode="HTML")


@router.callback_query(F.data == "inl_systemd")
async def inline_systemd_callback(callback: CallbackQuery):
    await _send_systemd_table(callback)
    
@router.callback_query(F.data == "inl_docker")
async def inline_docker_callback(callback: CallbackQuery):
    await asyncio.sleep(1)
    await callback.answer("Nah, just kidding :p", show_alert=True)
    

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