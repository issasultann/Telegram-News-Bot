"""English UI strings for the Telegram bot."""

STRINGS: dict[str, str] = {
    # ── First run ──────────────────────────────────────────────────────────────
    "first_admin": "👑 You are the first user and have been registered as admin.",

    # ── Main Menu ──────────────────────────────────────────────────────────────
    "welcome": "Hello <b>{name}</b>! 👋\nWelcome to the News Bot.\nChoose an option from the main menu:",
    "btn_review": "📋 Review",
    "btn_channels": "📢 Channels",
    "btn_statistics": "📊 Statistics",
    "btn_settings": "⚙️ Settings",
    "btn_sources": "🌐 Sources",
    "btn_back": "🔙 Back",
    "btn_cancel": "❌ Cancel",
    "btn_skip": "⏭ Skip",

    # ── Review flow ────────────────────────────────────────────────────────────
    "select_source_type": "📂 Select source type:",
    "btn_all_sources": "🔀 All Sources",
    "btn_twitter": "🐦 Twitter / X",
    "btn_website": "🌐 Website",
    "btn_channel": "📡 Telegram Channel",

    "select_topic": "🏷 Select topic:",
    "btn_all_topics": "📰 All Topics",

    "no_items": "✅ No new items to review.\n\nCheck back later.",
    "btn_check_again": "🔄 Check Again",

    "review_header": "📰 <b>New Item</b>",
    "review_source": "Source: <b>{source}</b>",
    "review_time": "🕐 {time}",

    # ── Review action buttons ──────────────────────────────────────────────────
    "btn_approve": "✅ Approve",
    "btn_approve_category": "📂 Approve to Category",
    "btn_publish_no_media": "📝 Publish Without Media",
    "btn_reject": "❌ Reject",
    "btn_rewrite": "✏️ AI Rewrite",
    "btn_source_link": "🔗 Source Link",
    "btn_ignore_source": "🚫 Ignore Source",
    "btn_custom_text": "💬 Custom Text",
    "btn_screenshot": "📸 Send with Screenshot",

    # ── AI Rewrite ─────────────────────────────────────────────────────────────
    "select_rewrite_type": "✏️ Select rewrite type:",
    "btn_rewrite_oneliner": "⚡ One-liner (no media)",
    "btn_rewrite_formal": "📰 Formal",
    "btn_rewrite_custom": "✍️ Custom Prompt",
    "btn_translate_persian": "🌐 Translate to Persian",
    "translating": "⏳ Translating to Persian...",
    "enter_rewrite_prompt": "Enter your rewrite instructions:",
    "rewriting": "⏳ Rewriting with AI...",
    "rewrite_error": "❌ Rewrite failed: {error}",

    # ── Channel picker ─────────────────────────────────────────────────────────
    "select_channel": "📢 Select destination channel:",
    "btn_publish_all": "🚀 Publish to ALL my channels",
    "no_channels_configured": "❌ No channels configured.\nAdd channels from the Channels section.",
    "published_link": "✅ Published: <a href=\"{link}\">{channel}</a>",
    "published_all": "✅ Published to {count} channels.",
    "publish_error": "❌ Publish error: {error}",
    "loading_next": "⏭ Loading next item...",

    # ── Category picker ────────────────────────────────────────────────────────
    "select_category": "📂 Select destination category:",
    "no_categories": "❌ No categories found.",

    # ── Custom text ────────────────────────────────────────────────────────────
    "enter_custom_text": "💬 Type your custom text (original media will be kept):",

    # ── Ignore source ──────────────────────────────────────────────────────────
    "source_ignored": "🚫 Twitter account «{handle}» has been blacklisted.",
    "source_link_url": "🔗 Source link:\n{url}",
    "screenshot_no_url":   "❌ No source URL on this item.",
    "screenshot_capturing": "📸 Capturing screenshot from <i>{url}</i>...\nThis can take 5–30 seconds.",
    "screenshot_failed":   "❌ Failed to capture a screenshot for this URL. Try again, or use «Approve» with the original media.",
    "screenshot_pick_channel": "📤 <b>Screenshot ready.</b>\nSelect a channel to publish to:",
    "screenshot_published": "✅ Published with screenshot:",
    "screenshot_pub_failed": "❌ Publishing the screenshot failed.",

    # ── Watermark ──────────────────────────────────────────────────────────────
    "wm_menu_title":  "� <b>Watermark</b> for <code>{name}</code>\n\nStatus: {status}\nPosition: {pos}",
    "wm_status_off":  "❌ Disabled",
    "wm_status_on":   "✅ Enabled",
    "wm_status_none": "— No watermark uploaded yet —",
    "wm_toggle":      "Use watermark",
    "wm_upload":      "📤 Upload PNG",
    "wm_replace":     "🔄 Replace PNG",
    "wm_remove":      "🗑 Remove watermark",
    "wm_pos_tl":      "↖️ Top-Left",
    "wm_pos_tr":      "↗️ Top-Right",
    "wm_pos_bl":      "↙️ Bottom-Left",
    "wm_pos_br":      "↘️ Bottom-Right",
    "wm_pos_c":       "🎯 Center",
    "wm_send_png":    "📤 Send the watermark as a PNG file or photo.\nTransparent PNG works best.",
    "wm_invalid":     "❌ That doesn't look like an image. Please send a PNG.",
    "wm_too_large":   "❌ Image is too large (max 1 MB). Send a smaller PNG.",
    "wm_saved":       "✅ Watermark saved. It will be applied to outgoing posts when enabled.",
    "wm_removed":     "🗑 Watermark removed.",
    "wm_pos_updated": "✅ Position updated to <b>{pos}</b>.",
    "wm_toggled_on":  "✅ Watermark enabled — will be applied to all photos posted to this channel.",
    "wm_toggled_off": "❌ Watermark disabled.",

    # ── Settings ───────────────────────────────────────────────────────────────
    "settings_menu": "⚙️ <b>Settings</b>\nChoose a section:",
    "btn_auto_translate_fa": "🌐 Auto-translate to Persian: {state}",
    "btn_master_prompt": "🧠 AI Memory (Master Prompt)",
    "btn_api_keys": "🔑 API Keys",
    "btn_users_perms": "👥 Users & Permissions",
    "btn_watermarks": "🖼 Watermarks",
    "btn_channels_cfg": "📢 Channels Config",
    "btn_sources_cfg": "🌐 Sources Config",
    "btn_dup_threshold": "🔄 Duplicate Threshold",
    "btn_topics_cfg": "🏷 Topics",
    "btn_language": "🌍 Language",
    "btn_log_channel": "📋 Log Channel",
    "btn_scheduler_interval": "⏱ Fetch Interval",

    # ── API Keys ───────────────────────────────────────────────────────────────
    "api_menu": "🔑 <b>API Keys</b>\n✅ = configured | ❌ = not set",
    "btn_set_bot_token": "🤖 Bot Token {status}",
    "btn_set_groq_key": "🧠 Groq/OpenAI Key {status}",
    "btn_set_twitter_key": "🐦 Twitter Bearer Token {status}",
    "btn_set_translation_model": "🌐 Translation Model: {model}",

    # ── Master Prompt (AI Memory) ───────────────────────────────────────────────
    "master_prompt_menu": "🧠 <b>AI Memory — Master Prompt</b>\n\nThis text is prepended to every AI call as global context.\nUse it to define current positions, roles, locations, and facts the AI should always know.\n\n<b>Current:</b>\n<code>{prompt}</code>",
    "master_prompt_empty": "(not set)",
    "btn_edit_master_prompt": "✏️ Edit Master Prompt",
    "btn_clear_master_prompt": "🗑 Clear",
    "enter_master_prompt": "Send the new master prompt text.\nThis is prepended to every AI translation/rewrite as background context.\n\nExample:\n<i>Donald Trump is the current US President (2025). Ali Khamenei is the Supreme Leader of Iran.</i>\n\nSend /skip to clear it:",
    "master_prompt_saved": "✅ Master prompt saved.",
    "master_prompt_cleared": "🗑 Master prompt cleared.",
    "enter_bot_token": "Enter your Telegram Bot Token\n(get it from @BotFather):",
    "enter_groq_key": "Enter your Groq API key:",
    "enter_twitter_key": "Enter your Twitter Bearer Token:",
    "key_saved": "✅ Key saved successfully.",

    # ── Translation model ──────────────────────────────────────────────────────
    "select_translation_model": "🌐 Select translation model:",

    # ── Users & Permissions ────────────────────────────────────────────────────
    "users_menu": "👥 <b>Users & Permissions</b>",
    "enter_chat_id": "Enter the user's Chat ID:\n\n(The user must have already sent /start to the bot)",
    "user_not_found": "❌ No user found with that ID.\nThe user must send /start to the bot first.",
    "user_perms_title": "👤 Permissions for <b>{user}</b>:\n\nClick to toggle each permission:",
    "btn_perm_review": "📋 Review {status}",
    "btn_perm_channels": "📢 Channels {status}",
    "btn_perm_statistics": "📊 Statistics {status}",
    "btn_perm_settings": "⚙️ Settings {status}",
    "btn_perm_sources": "🌐 Sources {status}",
    "btn_assign_channels": "📢 Assign Channels",
    "perm_updated": "✅ Permissions updated.",
    "perm_on": "✅",
    "perm_off": "❌",

    # ── Channels config ────────────────────────────────────────────────────────
    "channels_menu": "📢 <b>Channels</b>",
    "no_channels": "No channels have been added.",
    "btn_add_channel": "➕ Add Channel",
    "channel_add_name": "Enter channel name (e.g. Iran Economic):",
    "channel_add_tag": "Enter channel tag (e.g. @iran_eghtesadi):",
    "channel_add_signature": "Enter signature (e.g. @iran_eghtesadi 🇮🇷)\nor /skip to leave empty:",
    "channel_add_first_emoji": "Enter first emoji (e.g. 🔴)\nor /skip:",
    "channel_add_mid_emoji": "Enter middle emoji (used before each paragraph)\nor /skip:",
    "channel_add_end_emoji": "Enter end emoji\nor /skip:",
    "channel_add_prompt": "Enter a custom AI prompt for this channel (optional).\nContent will be rewritten by this prompt before publishing to this channel.\n\nExample: <i>Rewrite this news in formal Persian for a news channel</i>\n\nor /skip:",
    "channel_add_category": "Select channel category\nor skip:",
    "channel_bot_admin_ok": "✅ Bot is admin in {tag} — posting will work.",
    "channel_bot_not_admin": "⚠️ Bot is NOT admin in {tag}. Please add the bot as an admin so it can post. You can still save and fix this later.",
    "channel_bot_check_failed": "⚠️ Could not verify bot status in {tag}: {error}\nMake sure the channel exists and the bot is a member. You can continue anyway.",
    "channel_saved": "✅ Channel <b>{name}</b> saved.",
    "channel_deleted": "🗑 Channel deleted.",
    "btn_edit": "✏️ Edit",
    "btn_delete": "🗑 Delete",
    "confirm_delete": "⚠️ Are you sure you want to delete this?",
    "btn_yes_delete": "✅ Yes, Delete",
    "btn_no": "❌ No",

    # ── Channel edit ───────────────────────────────────────────────────────────
    "channel_edit_menu": "✏️ Edit <b>{name}</b>\n\nClick a field to change it:",
    "btn_edit_name": "✏️ Name",
    "btn_edit_tag": "📡 Tag",
    "btn_edit_sig": "📝 Signature",
    "btn_edit_emoji1": "1️⃣ First Emoji",
    "btn_edit_emoji2": "2️⃣ Mid Emoji",
    "btn_edit_emoji3": "3️⃣ End Emoji",
    "btn_edit_category": "🏷 Category",
    "channel_edit_field_name": "Enter new channel name:",
    "channel_edit_field_tag": "Enter new channel tag (e.g. @channel):",
    "channel_edit_field_sig": "Enter new signature or /skip to clear:",
    "channel_edit_field_emoji": "Enter new emoji or /skip to clear:",
    "channel_edit_select_category": "Select new category:",
    "channel_edit_saved": "✅ Channel updated.",

    # ── Sources config ─────────────────────────────────────────────────────────
    "sources_menu": "🌐 <b>Sources</b>",
    "no_sources": "No sources have been added.",
    "btn_add_source": "➕ Add Source",
    "source_add_type": "Select source type:",
    "btn_source_website": "🌐 Website (RSS/URL)",
    "btn_source_twitter": "🐦 Twitter (account/hashtag/list)",
    "btn_source_channel": "📡 Telegram Channel",
    "source_add_url": "Enter source URL or handle:",
    "source_add_language": "Enter source language (e.g. en or fa):",
    "source_add_filters": "Enter filter keywords (comma-separated, e.g. Iran,IRGC)\nor /skip:",
    "source_add_prompt": "Enter AI instruction for this source\nor /skip:",
    "source_add_category": "Select content category for this source\n(used for auto-classification):",
    "source_add_target_channels": "📡 Select output channels for auto-routing.\nItems from this source will be sent to selected channels automatically.\nTick channels then press Confirm:",
    "btn_confirm_target_channels": "✅ Confirm Selection",
    "no_channels_for_routing": "No channels configured yet — skipping routing step.",
    "source_channel_hint": "📡 <b>Telegram Channel Source</b>\n\n<b>Before continuing:</b>\n1. Open your Telegram channel\n2. Go to Administrators → Add Admin\n3. Add this bot as admin (at minimum \"Post Messages\")\n\nThen enter the channel username (e.g. @my_news_ch) or numeric ID (-100...):",
    "source_channel_bot_ok": "✅ Bot confirmed as admin in {tag} — channel source is ready.",
    "source_channel_bot_not_admin": "⚠️ Bot is NOT admin in {tag}.\nPosts from this channel won't be captured until you add the bot as admin.\nSaved anyway — fix admin status then resend any message in the channel.",
    "source_channel_bot_check_failed": "⚠️ Could not verify bot status in {tag}: {error}\nMake sure the bot is a member/admin. Saved anyway.",
    "source_saved": "✅ Source saved.",
    "source_deleted": "🗑 Source deleted.",

    # ── Auto-routing ───────────────────────────────────────────────────────────
    "routing_auto": "🎯 Auto-route → {channels}",

    # ── Routing Rules ──────────────────────────────────────────────────────────
    "btn_routing_rules": "🔀 Routing Rules",
    "routing_rules_menu": "🔀 <b>Routing Rules</b>\n\nDefine: <i>news category</i> → <i>channel category</i>\n\nWhen an item's topic matches a rule, it auto-posts to all channels in that category.\n\n{rules}",
    "routing_no_rules": "No rules defined yet.",
    "routing_rule_item": "• {src} → {dst}",
    "btn_add_routing_rule": "➕ Add Rule",
    "routing_pick_source_topic": "Step 1/2 — Pick the <b>source topic</b> (news category to match):",
    "routing_pick_target_category": "Step 2/2 — Pick the <b>target channel category</b> (channels in this category will receive the post):",
    "routing_rule_saved": "✅ Rule saved: {src} → {dst}",
    "routing_rule_deleted": "🗑 Routing rule deleted.",
    "routing_rule_exists": "⚠️ This rule already exists.",

    # ── Type-a-category ────────────────────────────────────────────────────────
    "btn_type_category": "✏️ Type category name",
    "type_category_prompt": "Type the category name (it will be created if new):",
    "category_created": "✅ Category '{name}' created.",

    # ── Topics ─────────────────────────────────────────────────────────────────
    "topics_menu": "🏷 <b>Topics</b>",
    "no_topics": "No topics defined.",
    "btn_add_topic": "➕ Add Topic",
    "topic_add_name_en": "Enter topic name in English (e.g. Political):",
    "topic_add_name_fa": "Enter topic name in Persian (e.g. سیاسی):",
    "topic_saved": "✅ Topic «{name}» saved.",
    "topic_deleted": "🗑 Topic deleted.",

    # ── Duplicate threshold ────────────────────────────────────────────────────
    "dup_threshold": "🔄 <b>Duplicate Detection Threshold</b>\n\nCurrent value: <b>{val}%</b>\n\nAdjust:",
    "btn_increase": "▲ Increase 5%",
    "btn_decrease": "▼ Decrease 5%",
    "threshold_updated": "✅ Threshold updated to {val}%.",

    # ── Log channel ────────────────────────────────────────────────────────────
    "log_channel_menu": "📋 <b>Log Channel</b>\n\nAll user actions are archived here.\n\nCurrent: {status}",
    "enter_log_channel_id": "Enter log channel ID\n(e.g. -100123456789 or @mychannel):",
    "log_channel_saved": "✅ Log channel saved.",
    "log_channel_not_set": "❌ Not configured",

    # ── Scheduler interval ─────────────────────────────────────────────────────
    "scheduler_interval": "⏱ <b>News Fetch Interval</b>\n\nCurrent: every <b>{val}</b> minutes\n\nChange:",
    "btn_interval_5": "5 minutes",
    "btn_interval_10": "10 minutes",
    "btn_interval_15": "15 minutes",
    "btn_interval_30": "30 minutes",
    "interval_updated": "✅ Interval updated to {val} minutes.",

    # ── Language ───────────────────────────────────────────────────────────────
    "select_language": "🌍 Select bot language:",
    "btn_lang_fa": "🇮🇷 فارسی",
    "btn_lang_en": "🇬🇧 English",
    "lang_changed_fa": "✅ Language changed to Persian.",

    # ── Statistics ─────────────────────────────────────────────────────────────
    "stats_title": "📊 <b>Bot Statistics — Today</b>\n",
    "stats_fetched": "📥 Fetched: <b>{n}</b>",
    "stats_reviewed": "👁 Reviewed: <b>{n}</b>",
    "stats_published": "📤 Published: <b>{n}</b>",
    "stats_rejected": "❌ Rejected: <b>{n}</b>",
    "stats_per_user": "\n👤 <b>User Activity:</b>",
    "stats_user_row": "• {user}: approved {approved} | rejected {rejected} | rewritten {rewritten}",
    "stats_per_channel": "\n📢 <b>Channel Publishes:</b>",
    "stats_channel_row": "• {channel}: {count} posts",
    "stats_per_source": "\n🌐 <b>Sources:</b>",
    "stats_source_row": "• {source}: {fetched} fetched | {dupes} dupes",
    "stats_no_data": "No data available yet.",

    # ── Errors / general ───────────────────────────────────────────────────────
    "no_permission": "⛔ You don't have access to this section.",
    "error_generic": "❌ Error: {error}",
    "cancelled": "❌ Cancelled.",
    "saved": "✅ Saved.",
    "unknown_command": "Unknown command. Use /start.",
}
