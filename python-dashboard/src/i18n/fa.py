"""Persian (Farsi) UI strings for the Telegram bot."""

STRINGS: dict[str, str] = {
    # ── First run ──────────────────────────────────────────────────────────────
    "first_admin": "👑 شما اولین کاربر هستید و به عنوان ادمین ثبت شدید.",

    # ── Main Menu ──────────────────────────────────────────────────────────────
    "welcome": "سلام <b>{name}</b>! 👋\nبه ربات خبری خوش آمدید.\nیک گزینه را از منوی اصلی انتخاب کنید:",
    "btn_review": "📋 مرور اخبار",
    "btn_channels": "📢 کانال‌ها",
    "btn_statistics": "📊 آمار",
    "btn_settings": "⚙️ تنظیمات",
    "btn_sources": "🌐 منابع",
    "btn_back": "🔙 بازگشت",
    "btn_cancel": "❌ لغو",
    "btn_skip": "⏭ رد شو",

    # ── Review flow ────────────────────────────────────────────────────────────
    "select_source_type": "📂 نوع منبع را انتخاب کنید:",
    "btn_all_sources": "🔀 همه منابع",
    "btn_twitter": "🐦 توییتر / X",
    "btn_website": "🌐 وب‌سایت",
    "btn_channel": "📡 کانال تلگرام",

    "select_topic": "🏷 موضوع را انتخاب کنید:",
    "btn_all_topics": "📰 همه موضوعات",

    "no_items": "✅ هیچ خبر جدیدی برای مرور وجود ندارد.\n\nبعداً دوباره بررسی کنید.",
    "btn_check_again": "🔄 بررسی مجدد",

    "review_header": "📰 <b>خبر جدید</b>",
    "review_source": "منبع: <b>{source}</b>",
    "review_time": "🕐 {time}",

    # ── Review action buttons ──────────────────────────────────────────────────
    "btn_approve": "✅ تأیید",
    "btn_approve_category": "📂 تأیید بر اساس دسته",
    "btn_publish_no_media": "📝 انتشار بدون رسانه",
    "btn_reject": "❌ رد کردن",
    "btn_rewrite": "✏️ بازنویسی هوش مصنوعی",
    "btn_source_link": "🔗 لینک منبع",
    "btn_ignore_source": "🚫 نادیده گرفتن منبع",
    "btn_custom_text": "💬 متن دلخواه",
    "btn_screenshot": "📸 ارسال با اسکرین‌شات",

    # ── AI Rewrite ─────────────────────────────────────────────────────────────
    "select_rewrite_type": "✏️ نوع بازنویسی را انتخاب کنید:",
    "btn_rewrite_oneliner": "⚡ یک‌خطی (بدون رسانه)",
    "btn_rewrite_formal": "📰 رسمی",
    "btn_rewrite_custom": "✍️ دستورالعمل دلخواه",
    "btn_translate_persian": "🌐 ترجمه به فارسی",
    "translating": "⏳ در حال ترجمه به فارسی...",
    "enter_rewrite_prompt": "دستورالعمل بازنویسی خود را بنویسید:",
    "rewriting": "⏳ در حال بازنویسی با هوش مصنوعی...",
    "rewrite_error": "❌ خطا در بازنویسی: {error}",

    # ── Channel picker ─────────────────────────────────────────────────────────
    "select_channel": "📢 کانال مقصد را انتخاب کنید:",
    "btn_publish_all": "🚀 انتشار در همه کانال‌های من",
    "no_channels_configured": "❌ هیچ کانالی تنظیم نشده است.\nاز بخش «کانال‌ها» کانال اضافه کنید.",
    "published_link": "✅ منتشر شد: <a href=\"{link}\">{channel}</a>",
    "published_all": "✅ منتشر شد در {count} کانال.",
    "publish_error": "❌ خطا در انتشار: {error}",
    "loading_next": "⏭ در حال بارگذاری خبر بعدی...",

    # ── Category picker ────────────────────────────────────────────────────────
    "select_category": "📂 دسته‌بندی مقصد را انتخاب کنید:",
    "no_categories": "❌ هیچ دسته‌بندی‌ای یافت نشد.",

    # ── Custom text ────────────────────────────────────────────────────────────
    "enter_custom_text": "💬 متن دلخواه خود را بنویسید (رسانه اصلی حفظ می‌شود):",

    # ── Ignore source ──────────────────────────────────────────────────────────
    "source_ignored": "🚫 حساب توییتر «{handle}» مسدود شد.",
    "source_link_url": "🔗 لینک منبع:\n{url}",
    "screenshot_no_url":   "❌ این خبر لینک منبع ندارد.",
    "screenshot_capturing": "📸 در حال گرفتن اسکرین‌شات از <i>{url}</i>...\nممکن است ۵ تا ۳۰ ثانیه طول بکشد.",
    "screenshot_failed":   "❌ گرفتن اسکرین‌شات از این لینک ناموفق بود. دوباره تلاش کنید یا از «تأیید» با رسانه اصلی استفاده کنید.",
    "screenshot_pick_channel": "📤 <b>اسکرین‌شات آماده است.</b>\nکانال مقصد را برای انتشار انتخاب کنید:",
    "screenshot_published": "✅ با اسکرین‌شات منتشر شد:",
    "screenshot_pub_failed": "❌ انتشار اسکرین‌شات ناموفق بود.",

    # ── Watermark ──────────────────────────────────────────────────────────────
    "wm_menu_title":  "🖼 <b>واترمارک</b> برای <code>{name}</code>\n\nوضعیت: {status}\nمحل: {pos}",
    "wm_status_off":  "❌ غیرفعال",
    "wm_status_on":   "✅ فعال",
    "wm_status_none": "— هنوز واترمارک آپلود نشده —",
    "wm_toggle":      "استفاده از واترمارک",
    "wm_upload":      "📤 آپلود PNG",
    "wm_replace":     "🔄 جایگزینی PNG",
    "wm_remove":      "🗑 حذف واترمارک",
    "wm_pos_tl":      "↖️ بالا-چپ",
    "wm_pos_tr":      "↗️ بالا-راست",
    "wm_pos_bl":      "↙️ پایین-چپ",
    "wm_pos_br":      "↘️ پایین-راست",
    "wm_pos_c":       "🎯 وسط",
    "wm_send_png":    "� فایل PNG واترمارک را به‌صورت عکس یا فایل ارسال کنید.\nPNG با پس‌زمینه شفاف بهترین نتیجه را می‌دهد.",
    "wm_invalid":     "❌ این فایل تصویر نیست. لطفاً یک PNG ارسال کنید.",
    "wm_too_large":   "❌ تصویر بسیار بزرگ است (حداکثر ۱ مگابایت). PNG کوچک‌تری ارسال کنید.",
    "wm_saved":       "✅ واترمارک ذخیره شد. در صورت فعال بودن، روی پست‌های ارسالی اعمال خواهد شد.",
    "wm_removed":     "🗑 واترمارک حذف شد.",
    "wm_pos_updated": "✅ محل واترمارک به <b>{pos}</b> تغییر یافت.",
    "wm_toggled_on":  "✅ واترمارک فعال شد — روی همه عکس‌های ارسالی به این کانال اعمال می‌شود.",
    "wm_toggled_off": "❌ واترمارک غیرفعال شد.",

    # ── Settings ───────────────────────────────────────────────────────────────
    "settings_menu": "⚙️ <b>تنظیمات</b>\nبخش مورد نظر را انتخاب کنید:",
    "btn_auto_translate_fa": "🌐 ترجمه خودکار به فارسی: {state}",
    "btn_master_prompt": "🧠 حافظه هوش مصنوعی (پرامپت اصلی)",
    "btn_api_keys": "🔑 کلیدهای API",
    "btn_users_perms": "👥 کاربران و دسترسی‌ها",
    "btn_watermarks": "🖼 واترمارک‌ها",
    "btn_channels_cfg": "📢 پیکربندی کانال‌ها",
    "btn_sources_cfg": "🌐 پیکربندی منابع",
    "btn_dup_threshold": "🔄 آستانه تشخیص تکراری",
    "btn_topics_cfg": "🏷 موضوعات",
    "btn_language": "🌍 زبان",
    "btn_log_channel": "📋 کانال لاگ",
    "btn_scheduler_interval": "⏱ بازه زمانی دریافت",

    # ── API Keys ───────────────────────────────────────────────────────────────
    "api_menu": "🔑 <b>کلیدهای API</b>\nمقدار فعلی: ✅ تنظیم شده | ❌ تنظیم نشده",
    "btn_set_bot_token": "🤖 توکن ربات تلگرام {status}",
    "btn_set_groq_key": "🧠 کلید Groq/OpenAI {status}",
    "btn_set_twitter_key": "🐦 کلید Twitter/X {status}",
    "btn_set_translation_model": "🌐 مدل ترجمه: {model}",

    # ── Master Prompt (AI Memory) ───────────────────────────────────────────────
    "master_prompt_menu": "🧠 <b>حافظه هوش مصنوعی — پرامپت اصلی</b>\n\nاین متن به ابتدای هر دستور هوش مصنوعی اضافه می‌شود.\nاز آن برای تعریف سمت‌ها، افراد و اطلاعات به‌روز استفاده کنید.\n\n<b>فعلی:</b>\n<code>{prompt}</code>",
    "master_prompt_empty": "(تنظیم نشده)",
    "btn_edit_master_prompt": "✏️ ویرایش پرامپت",
    "btn_clear_master_prompt": "🗑 پاک کردن",
    "enter_master_prompt": "متن پرامپت اصلی را بفرستید.\nاین متن به هر دستور ترجمه/بازنویسی اضافه می‌شود.\n\nمثال:\n<i>دونالد ترامپ رئیس‌جمهور فعلی آمریکا است (۲۰۲۵). علی خامنه‌ای رهبر عالی ایران است.</i>\n\nبرای پاک کردن /skip بفرستید:",
    "master_prompt_saved": "✅ پرامپت اصلی ذخیره شد.",
    "master_prompt_cleared": "🗑 پرامپت اصلی پاک شد.",
    "enter_bot_token": "توکن ربات تلگرام را وارد کنید\n(از @BotFather دریافت کنید):",
    "enter_groq_key": "کلید Groq API را وارد کنید:",
    "enter_twitter_key": "کلید Bearer Token توییتر را وارد کنید:",
    "key_saved": "✅ کلید با موفقیت ذخیره شد.",

    # ── Translation model ──────────────────────────────────────────────────────
    "select_translation_model": "🌐 مدل ترجمه را انتخاب کنید:",

    # ── Users & Permissions ────────────────────────────────────────────────────
    "users_menu": "👥 <b>کاربران و دسترسی‌ها</b>",
    "enter_chat_id": "شناسه چت (Chat ID) کاربر را وارد کنید:\n\n(کاربر باید ابتدا /start در ربات زده باشد)",
    "user_not_found": "❌ کاربری با این شناسه یافت نشد.\nکاربر باید ابتدا /start در ربات بزند.",
    "user_perms_title": "👤 دسترسی‌های کاربر <b>{user}</b>:\n\nروی هر دسترسی کلیک کنید تا فعال/غیرفعال شود:",
    "btn_perm_review": "📋 مرور اخبار {status}",
    "btn_perm_channels": "📢 کانال‌ها {status}",
    "btn_perm_statistics": "📊 آمار {status}",
    "btn_perm_settings": "⚙️ تنظیمات {status}",
    "btn_perm_sources": "🌐 منابع {status}",
    "btn_assign_channels": "📢 تخصیص کانال‌ها",
    "perm_updated": "✅ دسترسی‌ها به‌روزرسانی شد.",
    "perm_on": "✅",
    "perm_off": "❌",

    # ── Channels config ────────────────────────────────────────────────────────
    "channels_menu": "📢 <b>کانال‌ها</b>",
    "no_channels": "هیچ کانالی اضافه نشده است.",
    "btn_add_channel": "➕ افزودن کانال",
    "channel_add_name": "نام کانال را وارد کنید (مثال: Iran Economic):",
    "channel_add_tag": "تگ کانال را وارد کنید (مثال: @iran_eghtesadi):",
    "channel_add_signature": "امضا را وارد کنید (مثال: @iran_eghtesadi 🇮🇷)\nیا /skip برای خالی گذاشتن:",
    "channel_add_first_emoji": "ایموجی ابتدا را وارد کنید (مثال: 🔴)\nیا /skip:",
    "channel_add_mid_emoji": "ایموجی وسط (پاراگراف) را وارد کنید\nیا /skip:",
    "channel_add_end_emoji": "ایموجی انتها را وارد کنید\nیا /skip:",
    "channel_add_prompt": "پرامپت اختصاصی برای این کانال (اختیاری).\nمحتوا قبل انتشار در این کانال با این پرامپت بازنویسی می‌شود.\n\nمثال: <i>این خبر را به فارسی رسمی برای کانال خبری بازنویسی کن</i>\n\nیا /skip:",
    "channel_add_category": "دسته‌بندی کانال را انتخاب کنید:",
    "channel_bot_admin_ok": "✅ بات در {tag} ادمین است — ارسال پست امکان‌پذیر است.",
    "channel_bot_not_admin": "⚠️ بات در {tag} ادمین نیست. لطفاً بات را به عنوان ادمین اضافه کنید تا بتواند پست ارسال کند. می‌توانید ذخیره کنید و بعداً تصحیح نمایید.",
    "channel_bot_check_failed": "⚠️ بررسی وضعیت بات در {tag} ناموفق بود: {error}\nمطمئن شوید کانال وجود دارد و بات عضو است. می‌توانید ادامه دهید.",
    "channel_saved": "✅ کانال <b>{name}</b> ذخیره شد.",
    "channel_deleted": "🗑 کانال حذف شد.",
    "btn_edit": "✏️ ویرایش",
    "btn_delete": "🗑 حذف",
    "confirm_delete": "⚠️ آیا مطمئنید که می‌خواهید این کانال را حذف کنید؟",
    "btn_yes_delete": "✅ بله، حذف کن",
    "btn_no": "❌ خیر",

    # ── Channel edit ───────────────────────────────────────────────────────────
    "channel_edit_menu": "✏️ ویرایش <b>{name}</b>\n\nروی فیلد مورد نظر کلیک کنید:",
    "btn_edit_name": "✏️ نام",
    "btn_edit_tag": "📡 تگ",
    "btn_edit_sig": "📝 امضا",
    "btn_edit_emoji1": "1️⃣ ایموجی اول",
    "btn_edit_emoji2": "2️⃣ ایموجی وسط",
    "btn_edit_emoji3": "3️⃣ ایموجی آخر",
    "btn_edit_category": "🏷 دسته‌بندی",
    "channel_edit_field_name": "نام جدید کانال را وارد کنید:",
    "channel_edit_field_tag": "تگ جدید را وارد کنید (مثال: @channel):",
    "channel_edit_field_sig": "امضای جدید را وارد کنید یا /skip برای حذف:",
    "channel_edit_field_emoji": "ایموجی جدید را وارد کنید یا /skip برای حذف:",
    "channel_edit_select_category": "دسته‌بندی جدید را انتخاب کنید:",
    "channel_edit_saved": "✅ کانال به‌روزرسانی شد.",

    # ── Sources config ─────────────────────────────────────────────────────────
    "sources_menu": "🌐 <b>منابع</b>",
    "no_sources": "هیچ منبعی اضافه نشده است.",
    "btn_add_source": "➕ افزودن منبع",
    "source_add_type": "نوع منبع را انتخاب کنید:",
    "btn_source_website": "🌐 وب‌سایت (RSS/URL)",
    "btn_source_twitter": "🐦 توییتر (حساب/هشتگ/لیست)",
    "btn_source_channel": "📡 کانال تلگرام",
    "source_add_url": "آدرس/هندل منبع را وارد کنید:",
    "source_add_language": "زبان محتوای منبع را وارد کنید (مثال: en یا fa):",
    "source_add_filters": "کلمات فیلتر را وارد کنید (جداشده با ویرگول، مثال: Iran,IRGC)\nیا /skip:",
    "source_add_prompt": "دستورالعمل هوش مصنوعی برای این منبع را وارد کنید\nیا /skip:",
    "source_add_category": "دسته‌بندی محتوای این منبع را انتخاب کنید\n(برای دسته‌بندی خودکار استفاده می‌شود):",
    "source_add_target_channels": "📡 کانال‌های مقصد برای مسیریابی خودکار را انتخاب کنید.\nمحتوای این منبع به طور خودکار به کانال‌های انتخابی ارسال می‌شود.\nکانال‌ها را تیک بزنید سپس تأیید کنید:",
    "btn_confirm_target_channels": "✅ تأیید انتخاب",
    "no_channels_for_routing": "هنوز کانالی تنظیم نشده — مرحله مسیریابی رد شد.",
    "source_channel_hint": "📡 <b>منبع کانال تلگرام</b>\n\n<b>قبل از ادامه:</b>\n1. کانال تلگرام خود را باز کنید\n2. به بخش مدیریت ← اضافه کردن ادمین بروید\n3. این بات را به عنوان ادمین اضافه کنید (\"Post Messages\" لازم است)\n\nسپس نام کاربری کانال (مثال: @news_ch) یا شناسه عددی (-100...) را وارد کنید:",
    "source_channel_bot_ok": "✅ بات در {tag} ادمین است — منبع کانال آماده است.",
    "source_channel_bot_not_admin": "⚠️ بات در {tag} ادمین نیست.\nپیام‌های این کانال دریافت نمی‌شوند تا زمانی که بات را ادمین کنید.\nذخیره شد — پس از اضافه بات به عنوان ادمین، یک پیام در کانال ارسال کنید.",
    "source_channel_bot_check_failed": "⚠️ بررسی وضعیت بات در {tag} ناموفق بود: {error}\nمطمئن شوید بات عضو یا ادمین کانال است. ذخیره شد.",
    "source_saved": "✅ منبع ذخیره شد.",
    "source_deleted": "🗑 منبع حذف شد.",

    # ── Auto-routing ───────────────────────────────────────────────────────────
    "routing_auto": "🎯 مسیریابی خودکار → {channels}",

    # ── Routing Rules ──────────────────────────────────────────────────────────
    "btn_routing_rules": "🔀 قوانین مسیریابی",
    "routing_rules_menu": "🔀 <b>قوانین مسیریابی</b>\n\nتعریف کنید: <i>دسته‌بندی خبر</i> → <i>دسته‌بندی کانال</i>\n\nهنگامی که موضوع یک خبر با قانونی تطابق داشته باشد، به صورت خودکار در کانال‌های آن دسته منتشر می‌شود.\n\n{rules}",
    "routing_no_rules": "هنوز قانونی تعریف نشده.",
    "routing_rule_item": "• {src} → {dst}",
    "btn_add_routing_rule": "➕ افزودن قانون",
    "routing_pick_source_topic": "مرحله ۱/۲ — <b>موضوع منبع</b> را انتخاب کنید (دسته‌بندی خبر):",
    "routing_pick_target_category": "مرحله ۲/۲ — <b>دسته‌بندی کانال مقصد</b> را انتخاب کنید:",
    "routing_rule_saved": "✅ قانون ذخیره شد: {src} → {dst}",
    "routing_rule_deleted": "🗑 قانون مسیریابی حذف شد.",
    "routing_rule_exists": "⚠️ این قانون از قبل وجود دارد.",

    # ── Type-a-category ────────────────────────────────────────────────────────
    "btn_type_category": "✏️ تایپ نام دسته‌بندی",
    "type_category_prompt": "نام دسته‌بندی را تایپ کنید (در صورت جدید بودن، ایجاد می‌شود):",
    "category_created": "✅ دسته‌بندی '{name}' ایجاد شد.",

    # ── Topics ─────────────────────────────────────────────────────────────────
    "topics_menu": "🏷 <b>موضوعات</b>",
    "no_topics": "هیچ موضوعی تعریف نشده است.",
    "btn_add_topic": "➕ افزودن موضوع",
    "topic_add_name_en": "نام موضوع را به انگلیسی وارد کنید (مثال: Political):",
    "topic_add_name_fa": "نام موضوع را به فارسی وارد کنید (مثال: سیاسی):",
    "topic_saved": "✅ موضوع «{name}» ذخیره شد.",
    "topic_deleted": "🗑 موضوع حذف شد.",

    # ── Duplicate threshold ────────────────────────────────────────────────────
    "dup_threshold": "🔄 <b>آستانه تشخیص تکراری</b>\n\nمقدار فعلی: <b>{val}%</b>\n\nافزایش یا کاهش دهید:",
    "btn_increase": "▲ افزایش ۵٪",
    "btn_decrease": "▼ کاهش ۵٪",
    "threshold_updated": "✅ آستانه به {val}% تغییر یافت.",

    # ── Log channel ────────────────────────────────────────────────────────────
    "log_channel_menu": "📋 <b>کانال لاگ</b>\n\nتمام اقدامات کاربران در این کانال آرشیو می‌شوند.\n\nوضعیت فعلی: {status}",
    "enter_log_channel_id": "آیدی کانال لاگ را وارد کنید\n(مثال: -100123456789 یا @mychannel):",
    "log_channel_saved": "✅ کانال لاگ تنظیم شد.",
    "log_channel_not_set": "❌ تنظیم نشده",

    # ── Scheduler interval ─────────────────────────────────────────────────────
    "scheduler_interval": "⏱ <b>بازه زمانی دریافت خبر</b>\n\nمقدار فعلی: هر <b>{val}</b> دقیقه\n\nتغییر دهید:",
    "btn_interval_5": "۵ دقیقه",
    "btn_interval_10": "۱۰ دقیقه",
    "btn_interval_15": "۱۵ دقیقه",
    "btn_interval_30": "۳۰ دقیقه",
    "interval_updated": "✅ بازه به {val} دقیقه تغییر یافت.",

    # ── Language ───────────────────────────────────────────────────────────────
    "select_language": "🌍 زبان ربات را انتخاب کنید:",
    "btn_lang_fa": "🇮🇷 فارسی",
    "btn_lang_en": "🇬🇧 English",
    "lang_changed_fa": "✅ زبان به فارسی تغییر یافت.",

    # ── Statistics ─────────────────────────────────────────────────────────────
    "stats_title": "📊 <b>آمار ربات — امروز</b>\n",
    "stats_fetched": "📥 اخبار دریافتی: <b>{n}</b>",
    "stats_reviewed": "👁 مرور شده: <b>{n}</b>",
    "stats_published": "📤 منتشر شده: <b>{n}</b>",
    "stats_rejected": "❌ رد شده: <b>{n}</b>",
    "stats_per_user": "\n👤 <b>فعالیت کاربران:</b>",
    "stats_user_row": "• {user}: تأیید {approved} | رد {rejected} | بازنویسی {rewritten}",
    "stats_per_channel": "\n📢 <b>انتشار به کانال‌ها:</b>",
    "stats_channel_row": "• {channel}: {count} پست",
    "stats_per_source": "\n🌐 <b>منابع:</b>",
    "stats_source_row": "• {source}: {fetched} دریافتی | {dupes} تکراری",
    "stats_no_data": "هنوز داده‌ای برای نمایش وجود ندارد.",

    # ── Errors / general ───────────────────────────────────────────────────────
    "no_permission": "⛔ شما دسترسی به این بخش را ندارید.",
    "error_generic": "❌ خطا: {error}",
    "cancelled": "❌ لغو شد.",
    "saved": "✅ ذخیره شد.",
    "unknown_command": "دستور ناشناخته. از /start شروع کنید.",
}
