"""Bot de Telegram: voz o texto, refinado con Claude y creación de issue confirmada."""

from __future__ import annotations

import asyncio
import logging
import tempfile
from collections import defaultdict
from pathlib import Path

from aiogram import Bot, Dispatcher, F, Router
from aiogram.enums import ChatAction
from aiogram.exceptions import TelegramNetworkError
from aiogram.filters import Command
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from . import github, transcribe
from .claude_runner import ClaudeError, ask_claude
from .config import Config
from .replies import Draft, format_draft, truncate
from .store import Store

log = logging.getLogger("issue_bot")

HELP = (
    "Mándame una nota de voz o un texto con una idea, una funcionalidad o un arreglo. "
    "Te haré preguntas si hace falta y te enseñaré el borrador de la issue antes de crearla.\n\n"
    "/nueva  empieza una idea desde cero\n"
    "/cancelar  descarta la conversación actual"
)

DRAFT_KEYBOARD = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="Crear", callback_data="draft:create"),
            InlineKeyboardButton(text="Descartar", callback_data="draft:discard"),
        ]
    ]
)


def build_router(cfg: Config, store: Store) -> Router:
    router = Router()
    # Solo usuarios autorizados; el resto se ignora sin respuesta.
    router.message.filter(F.from_user.id.in_(cfg.allowed_user_ids))
    router.callback_query.filter(F.from_user.id.in_(cfg.allowed_user_ids))

    locks: defaultdict[int, asyncio.Lock] = defaultdict(asyncio.Lock)

    async def notify(message: Message, text: str) -> None:
        # Aviso de progreso: si Telegram falla, se registra y se sigue con la tarea.
        try:
            await message.answer(text)
        except TelegramNetworkError as exc:
            log.warning("no se pudo enviar el aviso: %s", exc)

    async def handle_idea(message: Message, text: str) -> None:
        chat_id = message.chat.id
        lock = locks[chat_id]
        if lock.locked():
            await message.answer("[INFO] Sigo con el mensaje anterior; espera a que responda.")
            return
        async with lock:
            session_id = store.get_session(chat_id)
            if session_id is None:
                try:
                    await github.update_repo(cfg)
                except github.GitHubError as exc:
                    log.warning("git pull falló: %s", exc)

            await notify(message, "[INFO] Analizando la idea; puede tardar unos minutos.")
            await message.bot.send_chat_action(chat_id, ChatAction.TYPING)
            try:
                result = await ask_claude(cfg, text, session_id)
            except ClaudeError as exc:
                log.error("claude: %s", exc)
                await message.answer(f"[ERROR] Claude falló: {truncate(str(exc), 500)}")
                return

            store.set_session(chat_id, result.session_id)
            reply = result.reply
            if isinstance(reply, Draft):
                store.set_draft(chat_id, reply)
                await message.answer(format_draft(reply), reply_markup=DRAFT_KEYBOARD)
                await message.answer(
                    "Pulsa Crear, o mándame correcciones (voz o texto) para rehacer el borrador."
                )
            else:
                await message.answer(truncate(reply.text))

    @router.message(Command("start", "help", "ayuda"))
    async def on_help(message: Message) -> None:
        await message.answer(HELP)

    @router.message(Command("nueva", "cancelar"))
    async def on_reset(message: Message) -> None:
        store.reset(message.chat.id)
        await message.answer("OK Conversación descartada. Cuéntame la siguiente idea.")

    @router.message(F.voice | F.audio)
    async def on_voice(message: Message) -> None:
        media = message.voice or message.audio
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "audio.ogg"
            await message.bot.download(media, destination=path)
            await notify(message, "[INFO] Transcribiendo el audio...")
            text = await transcribe.transcribe(path, cfg.whisper_model, cfg.whisper_language)
        if not text:
            await message.answer("[WARNING] No he entendido el audio. Prueba otra vez o escríbelo.")
            return
        await handle_idea(message, text)

    @router.message(F.text & ~F.text.startswith("/"))
    async def on_text(message: Message) -> None:
        await handle_idea(message, message.text)

    @router.callback_query(F.data == "draft:create")
    async def on_create(callback: CallbackQuery) -> None:
        chat_id = callback.message.chat.id
        draft = store.get_draft(chat_id)
        if draft is None:
            await callback.answer("No hay borrador pendiente.", show_alert=True)
            return
        await callback.answer("Creando...")
        await callback.message.edit_reply_markup(reply_markup=None)
        try:
            result = await github.publish(cfg, draft)
        except github.GitHubError as exc:
            await callback.message.answer(f"[ERROR] {truncate(str(exc), 500)}")
            return
        store.reset(chat_id)
        await callback.message.answer(result)

    @router.callback_query(F.data == "draft:discard")
    async def on_discard(callback: CallbackQuery) -> None:
        store.set_draft(callback.message.chat.id, None)
        await callback.answer("Descartado.")
        await callback.message.edit_reply_markup(reply_markup=None)
        await callback.message.answer(
            "OK Borrador descartado. Dime qué cambiar, o /nueva para otra idea."
        )

    return router


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(name)s: %(message)s")
    cfg = Config.from_env()
    store = Store(cfg.db_path)
    log.info("cargando modelo whisper '%s'", cfg.whisper_model)
    await asyncio.to_thread(transcribe.preload, cfg.whisper_model)

    bot = Bot(cfg.telegram_token)
    dp = Dispatcher()
    dp.include_router(build_router(cfg, store))
    log.info("bot listo para %s", cfg.repo_slug)
    await dp.start_polling(bot)


def run() -> None:
    asyncio.run(main())


if __name__ == "__main__":
    run()
