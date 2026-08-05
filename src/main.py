from src import utils, terminal
from src.init import logger, bot, router

import asyncio
from aiogram import types, Router, F, exceptions
from aiogram.filters import Command, CommandObject
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, LinkPreviewOptions, InlineQuery, InlineQueryResultArticle


@router.message(Command("start"))
async def start_cmd(message: Message):
    repo_url, commit_url, commit_hex = utils.get_commit()
    inline_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Systemd", style="primary", icon_custom_emoji_id='6019462434178211398', callback_data="inl_systemd"),
            InlineKeyboardButton(text="Docker", style="primary", icon_custom_emoji_id='6024106569430472546', callback_data="inl_docker")],
        ]
    )
    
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
    inline_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Systemd", style="primary", icon_custom_emoji_id='6019462434178211398', callback_data="inl_systemd"),
            InlineKeyboardButton(text="Docker", style="primary", icon_custom_emoji_id='6024106569430472546', callback_data="inl_docker")],
        ]
    )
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
    
    
@router.callback_query(F.data == "inl_systemd")
async def inline_systemd_callback(callback: CallbackQuery):
    await asyncio.sleep(1)
    await callback.answer("Nah, just kidding :p", show_alert=True)
    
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