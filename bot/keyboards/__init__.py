"""
Inline keyboard builders for the bot.
"""

from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from typing import Optional, List


class KeyboardBuilder:
    """Helper class for building inline keyboards."""
    
    @staticmethod
    def get_main_menu() -> InlineKeyboardMarkup:
        """Generate the main menu inline keyboard."""
        buttons = [
            [InlineKeyboardButton("🔍 ابدأ البحث", callback_data="start_search")],
            [InlineKeyboardButton("📁 تصفح حسب التصنيف", callback_data="browse_categories")],
            [InlineKeyboardButton("📢 قناتنا الرئيسية", callback_data="channel_info")]
        ]
        return InlineKeyboardMarkup(buttons)
    
    @staticmethod
    def get_search_scope() -> InlineKeyboardMarkup:
        """Generate search scope selection (PC vs PS)."""
        buttons = [
            [InlineKeyboardButton("تعريبات PC", callback_data="scope_pc"),
             InlineKeyboardButton("تعريبات PS", callback_data="scope_ps")],
            [InlineKeyboardButton("🔙 رجوع", callback_data="main_menu")]
        ]
        return InlineKeyboardMarkup(buttons)
    
    @staticmethod
    def get_pagination(
        current_page: int, 
        total_pages: int, 
        query_data_prefix: str, 
        search_query: Optional[str] = None
    ) -> InlineKeyboardMarkup:
        """Generate pagination buttons."""
        kb = []
        nav_row = []
        
        if current_page > 1:
            prev_data = f"{query_data_prefix}|{current_page - 1}"
            if search_query:
                prev_data += f"|{search_query}"
            nav_row.append(InlineKeyboardButton("⬅️ Previous", callback_data=prev_data))
        
        nav_row.append(InlineKeyboardButton(f"{current_page}/{total_pages}", callback_data="ignore"))
        
        if current_page < total_pages:
            next_data = f"{query_data_prefix}|{current_page + 1}"
            if search_query:
                next_data += f"|{search_query}"
            nav_row.append(InlineKeyboardButton("Next ➡️", callback_data=next_data))
        
        kb.append(nav_row)
        kb.append([InlineKeyboardButton("🔙 القائمة الرئيسية", callback_data="main_menu")])
        
        return InlineKeyboardMarkup(kb)
    
    @staticmethod
    def get_tag_grid(tags: List[tuple]) -> InlineKeyboardMarkup:
        """
        Generate a grid of tag buttons.
        
        Args:
            tags: List of tuples (tag, count)
        """
        buttons = []
        row = []
        
        for tag, count in tags:
            row.append(InlineKeyboardButton(f"{tag} ({count})", callback_data=f"tag_{tag}"))
            if len(row) == 2:
                buttons.append(row)
                row = []
        
        if row:
            buttons.append(row)
        
        buttons.append([InlineKeyboardButton("🔙 رجوع", callback_data="main_menu")])
        
        return InlineKeyboardMarkup(buttons)
    
    @staticmethod
    def get_admin_panel() -> InlineKeyboardMarkup:
        """Generate admin panel keyboard."""
        buttons = [
            [InlineKeyboardButton("إعداد قنوات PC", callback_data="admin_set_pc")],
            [InlineKeyboardButton("إعداد قنوات PS", callback_data="admin_set_ps")],
            [InlineKeyboardButton("تعديل لمحة القناة", callback_data="admin_set_info")],
            [InlineKeyboardButton("🔄 إعادة الفهرسة", callback_data="admin_reindex")]
        ]
        return InlineKeyboardMarkup(buttons)
    
    @staticmethod
    def get_back_button(callback_data: str = "main_menu") -> InlineKeyboardMarkup:
        """Generate a simple back button."""
        return InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data=callback_data)]])
    
    @staticmethod
    def get_cancel_button() -> InlineKeyboardMarkup:
        """Generate a cancel button."""
        return InlineKeyboardMarkup([[InlineKeyboardButton("🔙 إلغاء", callback_data="main_menu")]])
    
    @staticmethod
    def get_result_buttons(results: List[dict]) -> InlineKeyboardMarkup:
        """
        Generate buttons for search results.
        
        Args:
            results: List of result dictionaries with 'parsed_title' and 'post_link'
        """
        buttons = []
        for res in results:
            title = res['parsed_title']
            if len(title) > 50:
                title = title[:47] + "..."
            buttons.append([InlineKeyboardButton(f"📖 {title}", url=res['post_link'])])
        return InlineKeyboardMarkup(buttons)
