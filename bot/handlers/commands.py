"""
Command handlers for the bot.
"""

import logging
from pyrogram import Client, filters
from pyrogram.types import Message, CallbackQuery, InlineQuery
from typing import Dict, Any

from bot.config import ADMIN_ID, SEARCH_RESULTS_PER_PAGE
from bot.models.database import DatabaseManager
from bot.utils.helpers import parse_post_content, format_post_link, get_media_type, safe_json_dumps, paginate_results
from bot.keyboards import KeyboardBuilder

logger = logging.getLogger(__name__)


class UserContext:
    """Manages user search context."""
    
    def __init__(self):
        self._contexts: Dict[int, Dict[str, Any]] = {}
    
    def set(self, user_id: int, data: Dict[str, Any]):
        self._contexts[user_id] = data
    
    def get(self, user_id: int) -> Dict[str, Any]:
        return self._contexts.get(user_id, {})
    
    def delete(self, user_id: int):
        if user_id in self._contexts:
            del self._contexts[user_id]
    
    def has(self, user_id: int) -> bool:
        return user_id in self._contexts


class AdminContext:
    """Manages admin action context."""
    
    def __init__(self):
        self._contexts: Dict[int, Dict[str, Any]] = {}
    
    def set(self, user_id: int, action: str):
        self._contexts[user_id] = {'action': action}
    
    def get(self, user_id: int) -> Dict[str, Any]:
        return self._contexts.get(user_id, {})
    
    def delete(self, user_id: int):
        if user_id in self._contexts:
            del self._contexts[user_id]
    
    def has(self, user_id: int) -> bool:
        return user_id in self._contexts


# Context managers
user_context = UserContext()
admin_context = AdminContext()


async def handle_start(client: Client, message: Message):
    """Handle /start command."""
    await message.reply_text(
        "مرحباً بك في بوت بحث التعريبات والألعاب! 🎮\n"
        "يمكنك البحث عن أحدث التعريبات أو تصفحها حسب التصنيف.",
        reply_markup=KeyboardBuilder.get_main_menu()
    )


async def handle_admin(client: Client, message: Message):
    """Handle /admin command for authorized admins only."""
    if message.from_user.id != ADMIN_ID:
        return
    
    text = (
        "🛠 **لوحة تحكم المسؤول**\n\n"
        "اختر العملية التي تريد تنفيذها:\n"
        "- إضافة/تعديل قنوات PC\n"
        "- إضافة/تعديل قنوات PS\n"
        "- تعديل نص لمحة القناة\n"
        "- إعادة فهرسة القنوات (Indexing)"
    )
    await message.reply_text(text, reply_markup=KeyboardBuilder.get_admin_panel())


async def handle_callback(client: Client, query: CallbackQuery):
    """Handle all callback queries."""
    data = query.data
    
    if data == "main_menu":
        await query.edit_message_text("القائمة الرئيسية:", reply_markup=KeyboardBuilder.get_main_menu())
    
    elif data == "start_search":
        await query.edit_message_text(
            "حدد نوع التعريبات التي تريد البحث فيها:",
            reply_markup=KeyboardBuilder.get_search_scope()
        )
    
    elif data.startswith("scope_"):
        scope = data.split("_")[1].upper()
        await query.edit_message_text(
            f"أنت الآن تبحث في قسم: **{scope}**\n"
            "اكتب كلمة البحث في المحادثة الخاصة بالبوت مباشرة.\n"
            "(سيتم تفعيل وضع البحث للرسالة القادمة)",
            reply_markup=KeyboardBuilder.get_cancel_button()
        )
        user_context.set(query.from_user.id, {'scope': scope, 'step': 'waiting_for_query'})
    
    elif data == "browse_categories":
        tags = DatabaseManager.get_popular_tags(limit=20)
        
        if not tags:
            await query.answer("لا توجد تصنيفات متاحة حالياً.", show_alert=True)
            return
        
        await query.edit_message_text(
            "📁 اختر تصنيفاً لعرض المنشورات المرتبطة به:",
            reply_markup=KeyboardBuilder.get_tag_grid(tags)
        )
    
    elif data.startswith("tag_"):
        tag = data[4:]
        results = DatabaseManager.search_by_tag(tag)
        await display_results(query, results, 1, f"tag|{tag}")
    
    elif data == "channel_info":
        info_text = DatabaseManager.get_channel_info()
        await query.edit_message_text(
            info_text,
            reply_markup=KeyboardBuilder.get_back_button()
        )
    
    elif data.startswith("admin_set_"):
        await handle_admin_callback(client, query)
    
    elif "|" in data:
        # Pagination handler
        parts = data.split("|")
        action = parts[0]
        page = int(parts[1])
        
        if action == "text_search":
            scope = parts[2]
            query_text = parts[3] if len(parts) > 3 else ""
            # Re-execute search
            results = DatabaseManager.search_messages(query_text, scope)
            await display_results(query, results, page, data)
        
        elif action == "tag":
            tag = parts[1] if len(parts) > 1 else ""
            results = DatabaseManager.search_by_tag(tag)
            await display_results(query, results, page, data)


async def handle_admin_callback(client: Client, query: CallbackQuery):
    """Handle admin panel callbacks."""
    data = query.data
    
    if data == "admin_set_pc":
        await query.edit_message_text(
            "إعداد قنوات PC:\n"
            "أرسل معرفات القنوات (Channel IDs) مفصولة بفاصلة.\n"
            "مثال: -100123456789, -100987654321"
        )
        admin_context.set(query.from_user.id, 'set_pc_channels')
    
    elif data == "admin_set_ps":
        await query.edit_message_text(
            "إعداد قنوات PS:\n"
            "أرسل معرفات القنوات (Channel IDs) مفصولة بفاصلة.\n"
            "مثال: -100123456789, -100987654321"
        )
        admin_context.set(query.from_user.id, 'set_ps_channels')
    
    elif data == "admin_set_info":
        await query.edit_message_text(
            "تعديل لمحة القناة:\n"
            "أرسل النص الجديد الذي سيظهر عند ضغط المستخدمين على زر 'قناتنا الرئيسية'."
        )
        admin_context.set(query.from_user.id, 'set_info')
    
    elif data == "admin_reindex":
        from bot.services.indexer import IndexingService
        await query.edit_message_text("🔄 جاري بدء عملية الفهرسة... قد تستغرق وقتاً طويلاً.")
        indexing_service = IndexingService(client)
        await indexing_service.start_indexing()


async def handle_text_message(client: Client, message: Message):
    """Handle text messages for search and admin input."""
    uid = message.from_user.id
    
    # Check admin context first
    if admin_context.has(uid):
        await handle_admin_input(client, message)
        return
    
    # Check user search context
    ctx = user_context.get(uid)
    if ctx.get('step') == 'waiting_for_query':
        scope = ctx['scope']
        query_text = message.text
        
        await message.reply_text(f"جاري البحث عن '{query_text}' في قسم {scope}...")
        
        results = DatabaseManager.search_messages(query_text, scope)
        await display_results(message, results, 1, f"text_search|{scope}|{query_text}")
        
        user_context.delete(uid)
    else:
        await message.reply_text(
            "مرحباً! استخدم الأزرار في الأسفل للتنقل أو البحث.",
            reply_markup=KeyboardBuilder.get_main_menu()
        )


async def handle_admin_input(client: Client, message: Message):
    """Handle admin panel input."""
    uid = message.from_user.id
    ctx = admin_context.get(uid)
    action = ctx.get('action')
    text = message.text
    
    try:
        if action == 'set_pc_channels':
            ids = [int(x.strip()) for x in text.split(',') if x.strip().lstrip('-').isdigit()]
            DatabaseManager.update_channel_settings('pc', ids)
            await message.reply_text(f"✅ تم تحديث قنوات PC: {ids}")
        
        elif action == 'set_ps_channels':
            ids = [int(x.strip()) for x in text.split(',') if x.strip().lstrip('-').isdigit()]
            DatabaseManager.update_channel_settings('ps', ids)
            await message.reply_text(f"✅ تم تحديث قنوات PS: {ids}")
        
        elif action == 'set_info':
            DatabaseManager.update_channel_info(text)
            await message.reply_text("✅ تم تحديث نص لمحة القناة.")
        
        admin_context.delete(uid)
    except Exception as e:
        await message.reply_text(f"❌ خطأ: {e}")


async def handle_inline_query(client: Client, query: InlineQuery):
    """Handle inline query mode."""
    if not query.query:
        return
    
    from pyrogram.types import InlineQueryResultArticle, InputTextMessageContent
    
    results_data = DatabaseManager.search_messages(query.query, "PC", limit=50)
    results_data.extend(DatabaseManager.search_messages(query.query, "PS", limit=50))
    
    articles = []
    for row in results_data[:50]:
        title = row['parsed_title']
        desc = row.get('text_content', '')[:100] + "..." if row.get('text_content') else "اضغط للمزيد"
        
        articles.append(
            InlineQueryResultArticle(
                title=title.split('\n')[0],
                description=desc,
                input_message_content=InputTextMessageContent(
                    f"🔗 رابط المنشور:\n{row['post_link']}\n\n{title}"
                ),
                url=row['post_link'],
                hide_url=False
            )
        )
    
    await client.answer_inline_query(query.id, results=articles, cache_time=60)


async def display_results(target, results, page, query_data_prefix):
    """Helper to display paginated results."""
    paginated_results, total_pages, total_count = paginate_results(results, page, SEARCH_RESULTS_PER_PAGE)
    
    if total_count == 0:
        text = "❌ لم يتم العثور على أي نتائج."
        kb = KeyboardBuilder.get_back_button()
        if isinstance(target, CallbackQuery):
            await target.edit_message_text(text, reply_markup=kb)
        else:
            await target.reply_text(text, reply_markup=kb)
        return
    
    display_query = "الاستعلام"
    parts = query_data_prefix.split('|')
    if len(parts) >= 3 and parts[0] == 'text_search':
        display_query = parts[2]
    elif parts[0] == 'tag':
        display_query = parts[1]
    
    text = f"🔍 تم العثور على ({total_count}) نتائج لـ '{display_query}':\n\n"
    
    result_buttons = KeyboardBuilder.get_result_buttons(paginated_results)
    page_kb = KeyboardBuilder.get_pagination(page, total_pages, query_data_prefix, display_query if display_query != "الاستعلام" else None)
    
    buttons = result_buttons.inline_keyboard + page_kb.inline_keyboard
    final_kb = InlineKeyboardMarkup(buttons)
    
    if isinstance(target, CallbackQuery):
        await target.edit_message_text(text, reply_markup=final_kb)
    else:
        await target.reply_text(text, reply_markup=final_kb)
