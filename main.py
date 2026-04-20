import logging
import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters
from telegram.constants import ParseMode
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
GROUP_ID = int(os.environ["TELEGRAM_GROUP_ID"])
TOPIC_ID = int(os.environ["TELEGRAM_TOPIC_ID"]) if os.environ.get("TELEGRAM_TOPIC_ID") else None
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=getattr(logging, LOG_LEVEL, logging.INFO)
)
logger = logging.getLogger(__name__)


class AnonymousGroupBot:
    def __init__(self):
        self.pending_messages = {}

    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        await update.message.reply_text(
            "✍️ Напишите сообщение или отправьте картинку, и мы отправим его анонимно в группу.\n\n"
            "Просто отправьте текст, фото, видео или документ."
        )

    async def handle_private_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if update.message and update.message.text and update.message.text.startswith('/'):
            return

        user_id = update.effective_user.id

        try:
            chat_member = await context.bot.get_chat_member(GROUP_ID, user_id)
            if chat_member.status not in ['member', 'administrator', 'creator']:
                await update.message.reply_text("❌ Вы не являетесь участником группы.")
                return
        except Exception as e:
            logger.error(f"Ошибка проверки участника: {e}")
            await update.message.reply_text("❌ Не удалось проверить ваш статус в группе.")
            return

        message_id = update.message.message_id
        self.pending_messages[message_id] = {
            'user_id': user_id,
            'message': update.message
        }

        keyboard = [[
            InlineKeyboardButton("✅ Опубликовать", callback_data=f"send_{message_id}"),
            InlineKeyboardButton("❌ Отменить", callback_data=f"cancel_{message_id}")
        ]]

        preview = ""
        if update.message.text:
            text = update.message.text[:150]
            if len(update.message.text) > 150:
                text += "..."
            preview = f"\n\n📋 Предпросмотр:\n{text}"

        await update.message.reply_text(
            f"Сообщение готово к публикации.{preview}\n\nПодтвердите отправку:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    async def send_to_group(self, context: ContextTypes.DEFAULT_TYPE, message):
        try:
            base_params = {
                'chat_id': GROUP_ID,
                'message_thread_id': TOPIC_ID,
                'parse_mode': ParseMode.HTML
            }

            if message.text:
                base_params['text'] = message.text
                await context.bot.send_message(**base_params)

            elif message.photo:
                photo_params = base_params.copy()
                photo_params['photo'] = message.photo[-1].file_id
                if message.caption:
                    photo_params['caption'] = message.caption
                await context.bot.send_photo(**photo_params)

            elif message.video:
                video_params = base_params.copy()
                video_params['video'] = message.video.file_id
                if message.caption:
                    video_params['caption'] = message.caption
                await context.bot.send_video(**video_params)

            elif message.document:
                doc_params = base_params.copy()
                doc_params['document'] = message.document.file_id
                if message.caption:
                    doc_params['caption'] = message.caption
                await context.bot.send_document(**doc_params)

            elif message.audio:
                audio_params = base_params.copy()
                audio_params['audio'] = message.audio.file_id
                if message.caption:
                    audio_params['caption'] = message.caption
                await context.bot.send_audio(**audio_params)

            else:
                return False, "❌ Этот тип сообщения не поддерживается"

            return True, "✅ Сообщение опубликовано!"

        except Exception as e:
            logger.error(f"Ошибка отправки: {e}")
            return False, "❌ Ошибка отправки"

    async def button_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()

        data = query.data
        action, msg_id = data.split('_')
        msg_id = int(msg_id)

        if msg_id not in self.pending_messages:
            await query.edit_message_text("⚠️ Сообщение устарело")
            return

        msg_data = self.pending_messages[msg_id]

        if action == 'send':
            await query.edit_message_text("🔄 Отправляем...")
            success, result = await self.send_to_group(context, msg_data['message'])
            await query.edit_message_text(result)

        elif action == 'cancel':
            await query.edit_message_text("❌ Отменено")

        if msg_id in self.pending_messages:
            del self.pending_messages[msg_id]


async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    logger.error(f"Ошибка: {context.error}")


def main():
    bot = AnonymousGroupBot()

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", bot.start_command))
    app.add_handler(MessageHandler(
        filters.ChatType.PRIVATE & ~filters.COMMAND,
        bot.handle_private_message
    ))
    app.add_handler(CallbackQueryHandler(bot.button_handler))
    app.add_error_handler(error_handler)

    print("=" * 50)
    print("🤖 Анонимный бот запущен!")
    print("=" * 50)

    app.run_polling()


if __name__ == '__main__':
    main()
