import logging
from pyrogram import Client, filters, enums
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery, Message, InlineQuery, InlineQueryResultArticle, InputTextMessageContent
from database import get_connection, init_db
from utils import parse_post_content, format_post_link, paginate_results, get_media_type, safe_json_dumps, safe_json_loads
from config import API_ID, API_HASH, BOT_TOKEN, ADMIN_ID, SEARCH_RESULTS_PER_PAGE, SESSION_STRING
from indexer import start_indexing
import asyncio

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize Pyrogram Client
app = Client(
    "games_search_bot",
    api_id=API_ID,
    api_hash=API_HASH,
    bot_token=BOT_TOKEN,
    session_string=SESSION_STRING
)

# Global context dictionaries for state management (Simple FSM)
user_search_context = {}
admin_context = {}

# --- Helper Functions for UI ---

def get_main_menu_keyboard():
    """Generate the main menu inline keyboard."""
    buttons = [
        [InlineKeyboardButton("🔍 ابدأ البحث", callback_data="start_search")],
        [InlineKeyboardButton("📁 تصفح حسب التصنيف", callback_data="browse_categories")],
        [InlineKeyboardButton("📢 قناتنا الرئيسية", callback_data="channel_info")]
    ]
    return InlineKeyboardMarkup(buttons)

def get_search_scope_keyboard():
    """Generate search scope selection (PC vs PS)."""
    buttons = [
        [InlineKeyboardButton("تعريبات PC", callback_data="scope_pc"),
         InlineKeyboardButton("تعريبات PS", callback_data="scope_ps")],
        [InlineKeyboardButton("🔙 رجوع", callback_data="main_menu")]
    ]
    return InlineKeyboardMarkup(buttons)

def get_pagination_keyboard(current_page, total_pages, query_data_prefix, search_query=None):
    """Generate pagination buttons."""
    kb = []
    nav_row = []
    
    if current_page > 1:
        prev_data = f"{query_data_prefix}|{current_page - 1}"
        if search_query: prev_data += f"|{search_query}"
        nav_row.append(InlineKeyboardButton("⬅️ Previous", callback_data=prev_data))
    
    nav_row.append(InlineKeyboardButton(f"{current_page}/{total_pages}", callback_data="ignore"))
    
    if current_page < total_pages:
        next_data = f"{query_data_prefix}|{current_page + 1}"
        if search_query: next_data += f"|{search_query}"
        nav_row.append(InlineKeyboardButton("Next ➡️", callback_data=next_data))
    
    kb.append(nav_row)
    kb.append([InlineKeyboardButton("🔙 القائمة الرئيسية", callback_data="main_menu")])
    
    return InlineKeyboardMarkup(kb)

# --- Command Handlers ---

@app.on_message(filters.command("start") & filters.private)
async def start_command(client: Client, message: Message):
    """Handle /start command."""
    await message.reply_text(
        "مرحباً بك في بوت بحث التعريبات والألعاب! 🎮\n"
        "يمكنك البحث عن أحدث التعريبات أو تصفحها حسب التصنيف.",
        reply_markup=get_main_menu_keyboard()
    )

@app.on_message(filters.command("admin") & filters.user(ADMIN_ID))
async def admin_panel(client: Client, message: Message):
    """Handle /admin command for authorized admins only."""
    text = (
        "🛠 **لوحة تحكم المسؤول**\n\n"
        "اختر العملية التي تريد تنفيذها:\n"
        "- إضافة/تعديل قنوات PC\n"
        "- إضافة/تعديل قنوات PS\n"
        "- تعديل نص لمحة القناة\n"
        "- إعادة فهرسة القنوات (Indexing)"
    )
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("إعداد قنوات PC", callback_data="admin_set_pc")],
        [InlineKeyboardButton("إعداد قنوات PS", callback_data="admin_set_ps")],
        [InlineKeyboardButton("تعديل لمحة القناة", callback_data="admin_set_info")],
        [InlineKeyboardButton("🔄 إعادة الفهرسة", callback_data="admin_reindex")]
    ])
    await message.reply_text(text, reply_markup=kb)

# --- Callback Query Handlers ---

@app.on_callback_query(filters.regex("^main_menu$"))
async def cb_main_menu(client: Client, query: CallbackQuery):
    await query.edit_message_text(
        "القائمة الرئيسية:",
        reply_markup=get_main_menu_keyboard()
    )

@app.on_callback_query(filters.regex("^start_search$"))
async def cb_start_search(client: Client, query: CallbackQuery):
    await query.edit_message_text(
        "حدد نوع التعريبات التي تريد البحث فيها:",
        reply_markup=get_search_scope_keyboard()
    )

@app.on_callback_query(filters.regex("^scope_(pc|ps)$"))
async def cb_scope_select(client: Client, query: CallbackQuery):
    scope = query.matches[0].group(1).upper()
    await query.edit_message_text(
        f"أنت الآن تبحث في قسم: **{scope}**\n"
        "اكتب كلمة البحث في المحادثة الخاصة بالبوت مباشرة.\n"
        "(سيتم تفعيل وضع البحث للرسالة القادمة)",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 إلغاء", callback_data="main_menu")]])
    )
    user_search_context[query.from_user.id] = {'scope': scope, 'step': 'waiting_for_query'}

@app.on_callback_query(filters.regex("^browse_categories$"))
async def cb_browse_categories(client: Client, query: CallbackQuery):
    conn = get_connection()
    cursor = conn.cursor()
    
    # Fetch last 200 messages to extract popular hashtags
    cursor.execute("SELECT hashtags FROM messages ORDER BY created_at DESC LIMIT 200")
    rows = cursor.fetchall()
    conn.close()
    
    all_tags = {}
    for row in rows:
        tags = safe_json_loads(row[0])
        for tag in tags:
            all_tags[tag] = all_tags.get(tag, 0) + 1
    
    sorted_tags = sorted(all_tags.items(), key=lambda x: x[1], reverse=True)[:20]
    
    if not sorted_tags:
        await query.answer("لا توجد تصنيفات متاحة حالياً.", show_alert=True)
        return

    buttons = []
    row = []
    for tag, count in sorted_tags:
        row.append(InlineKeyboardButton(f"{tag} ({count})", callback_data=f"tag_{tag}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
        
    buttons.append([InlineKeyboardButton("🔙 رجوع", callback_data="main_menu")])
    
    await query.edit_message_text(
        "📁 اختر تصنيفاً لعرض المنشورات المرتبطة به:",
        reply_markup=InlineKeyboardMarkup(buttons)
    )

@app.on_callback_query(filters.regex(r"^tag_(.+)"))
async def cb_tag_search(client: Client, query: CallbackQuery):
    tag = query.matches[0].group(1)
    conn = get_connection()
    cursor = conn.cursor()
    
    # Search using LIKE for reliability with JSON formatted hashtags
    cursor.execute("""
        SELECT message_id, parsed_title, post_link, category 
        FROM messages 
        WHERE hashtags LIKE ?
        ORDER BY created_at DESC
    """, (f'%"{tag}"%',))
    
    results = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    await display_search_results(query, results, 1, f"tag|{tag}")

@app.on_callback_query(filters.regex("^channel_info$"))
async def cb_channel_info(client: Client, query: CallbackQuery):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT value FROM admin_settings WHERE key = 'channel_info'")
    res = cursor.fetchone()
    info_text = res[0] if res else "لا توجد معلومات متاحة."
    conn.close()
    
    await query.edit_message_text(
        info_text,
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="main_menu")]])
    )

# --- Search Logic Handler (Text Message) ---

@app.on_message(filters.private & filters.text)
async def handle_search_text(client: Client, message: Message):
    uid = message.from_user.id
    
    # Check Admin Context First
    if uid in admin_context:
        await handle_admin_input(client, message)
        return

    # Check User Search Context
    if uid in user_search_context and user_search_context[uid].get('step') == 'waiting_for_query':
        scope = user_search_context[uid]['scope']
        query_text = message.text
        
        await message.reply_text(f"جاري البحث عن '{query_text}' في قسم {scope}...")
        
        conn = get_connection()
        cursor = conn.cursor()
        
        # FTS5 Search
        fts_query = query_text.replace('"', '""')
        
        sql = """
            SELECT m.message_id, m.parsed_title, m.post_link, m.category 
            FROM messages_fts fts
            JOIN messages m ON fts.rowid = m.message_id
            WHERE fts MATCH ? AND m.category = ?
            ORDER BY rank
        """
        cursor.execute(sql, (fts_query, scope))
        
        results = [dict(row) for row in cursor.fetchall()]
        conn.close()
        
        await display_search_results(message, results, 1, f"text_search|{scope}|{query_text}")
        
        del user_search_context[uid]
    else:
        await message.reply_text(
            "مرحباً! استخدم الأزرار في الأسفل للتنقل أو البحث.",
            reply_markup=get_main_menu_keyboard()
        )

async def display_search_results(target, results, page, query_data_prefix):
    """Helper to display paginated results."""
    per_page = SEARCH_RESULTS_PER_PAGE
    paginated_results, total_pages, total_count = paginate_results(results, page, per_page)
    
    if total_count == 0:
        text = "❌ لم يتم العثور على أي نتائج."
        kb = InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="main_menu")]])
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
    
    buttons = []
    for res in paginated_results:
        title = res['parsed_title']
        if len(title) > 50:
            title = title[:47] + "..."
        buttons.append([InlineKeyboardButton(f"📖 {title}", url=res['post_link'])])
    
    page_kb = get_pagination_keyboard(page, total_pages, query_data_prefix, display_query if display_query != "الاستعلام" else None)
    
    for row in page_kb.inline_keyboard:
        buttons.append(row)
        
    final_kb = InlineKeyboardMarkup(buttons)
    
    if isinstance(target, CallbackQuery):
        await target.edit_message_text(text, reply_markup=final_kb)
    else:
        await target.reply_text(text, reply_markup=final_kb)

# --- Inline Query Mode ---

@app.on_inline_query()
async def inline_query_handler(client: Client, query: InlineQuery):
    if not query.query:
        return
        
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT m.message_id, m.parsed_title, m.text_content, m.post_link, m.media_type
        FROM messages_fts fts
        JOIN messages m ON fts.rowid = m.message_id
        WHERE fts MATCH ?
        ORDER BY rank
        LIMIT 50
    """, (query.query,))
    
    results = cursor.fetchall()
    conn.close()
    
    articles = []
    for row in results:
        title = row['parsed_title']
        desc = row['text_content'][:100] + "..." if row['text_content'] else "اضغط للمزيد"
        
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

# --- Admin Logic Helpers ---

async def handle_admin_input(client: Client, message: Message):
    uid = message.from_user.id
    action = admin_context[uid]['action']
    text = message.text
    
    conn = get_connection()
    cursor = conn.cursor()
    
    try:
        if action == 'set_pc_channels':
            ids = [int(x.strip()) for x in text.split(',') if x.strip().lstrip('-').isdigit()]
            cursor.execute("UPDATE admin_settings SET value = ? WHERE key = 'pc_channels'", (safe_json_dumps(ids),))
            await message.reply_text(f"✅ تم تحديث قنوات PC: {ids}")
            
        elif action == 'set_ps_channels':
            ids = [int(x.strip()) for x in text.split(',') if x.strip().lstrip('-').isdigit()]
            cursor.execute("UPDATE admin_settings SET value = ? WHERE key = 'ps_channels'", (safe_json_dumps(ids),))
            await message.reply_text(f"✅ تم تحديث قنوات PS: {ids}")
            
        elif action == 'set_info':
            cursor.execute("UPDATE admin_settings SET value = ? WHERE key = 'channel_info'", (text,))
            await message.reply_text("✅ تم تحديث نص لمحة القناة.")
            
        conn.commit()
        del admin_context[uid]
    except Exception as e:
        await message.reply_text(f"❌ خطأ: {e}")
    finally:
        conn.close()

@app.on_callback_query(filters.regex("^admin_set_(pc|ps)$"))
async def cb_admin_set_channels(client: Client, query: CallbackQuery):
    cat = query.matches[0].group(1).upper()
    await query.edit_message_text(
        f"إعداد قنوات {cat}:\n"
        "أرسل معرفات القنوات (Channel IDs) مفصولة بفاصلة.\n"
        "مثال: -100123456789, -100987654321"
    )
    admin_context[query.from_user.id] = {'action': f'set_{cat.lower()}_channels'}

@app.on_callback_query(filters.regex("^admin_set_info$"))
async def cb_admin_set_info(client: Client, query: CallbackQuery):
    await query.edit_message_text(
        "تعديل لمحة القناة:\n"
        "أرسل النص الجديد الذي سيظهر عند ضغط المستخدمين على زر 'قناتنا الرئيسية'."
    )
    admin_context[query.from_user.id] = {'action': 'set_info'}

@app.on_callback_query(filters.regex("^admin_reindex$"))
async def cb_admin_reindex(client: Client, query: CallbackQuery):
    await query.edit_message_text("🔄 جاري بدء عملية الفهرسة... قد تستغرق وقتاً طويلاً.")
    asyncio.create_task(start_indexing(app))

# --- Real-time Listener (on_message for channels) ---

@app.on_message(filters.channel)
async def channel_message_listener(client: Client, message: Message):
    """Listen to new messages in channels where the bot is present."""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT value FROM admin_settings WHERE key = 'pc_channels'")
    pc_res = cursor.fetchone()
    pc_channels = safe_json_loads(pc_res[0]) if pc_res else []
    
    cursor.execute("SELECT value FROM admin_settings WHERE key = 'ps_channels'")
    ps_res = cursor.fetchone()
    ps_channels = safe_json_loads(ps_res[0]) if ps_res else []
    
    category = None
    if message.chat.id in pc_channels:
        category = "PC"
    elif message.chat.id in ps_channels:
        category = "PS"
        
    if category:
        text = message.text or message.caption or ""
        parsed_title, hashtags = parse_post_content(text)
        media_type = get_media_type(message)
        post_link = format_post_link(message.chat.id, message.id)
        
        try:
            cursor.execute("""
                INSERT OR REPLACE INTO messages (message_id, channel_id, category, parsed_title, text_content, media_type, post_link, hashtags)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (message.id, message.chat.id, category, parsed_title, text, media_type, post_link, safe_json_dumps(hashtags)))
            conn.commit()
            logger.info(f"Indexed new message {message.id} from {message.chat.id}")
        except Exception as e:
            logger.error(f"Error indexing new message: {e}")
    conn.close()

# --- Main Entry Point ---

if __name__ == "__main__":
    init_db()
    logger.info("Starting Bot...")
    app.run()
