/** A saved Telegram channel/group/chat the bot can post to. */
export interface TelegramChannel {
  /** Stable UUID for selection state */
  id: string;
  /** Either @username, numeric -100... id, or username (normalized) */
  chatId: string;
  /** Friendly label shown in pickers (defaults to chat title or chatId) */
  label: string;
  /** Cached chat title from /getChat (e.g. "News Daily") */
  title?: string;
  /** Cached chat type — channel, group, supergroup, private */
  chatType?: string;
  /** Cached member count */
  memberCount?: number;
  /** Last verified at (epoch ms). 0 = never verified */
  verifiedAt: number;
  /** Last verification status — true if /getChat succeeded */
  verified: boolean;
  /** When user added it */
  addedAt: number;
}

export interface DashboardSettings {
  dashboardName: string;
  searchTopic: string;
  filterKeywords: string;
  translationTargetLanguage: string;
  translationModel: string;
  aiCustomPrompt: string;
  twitterHashtags: string;
  twitterBearerToken: string;
  // Telegram publisher
  telegramBotToken: string;
  /** @deprecated — kept for backwards compat. New code should use telegramChannels + telegramDefaultChannelId. */
  telegramChatId: string;
  /** Multi-channel storage. Migrated from telegramChatId on load. */
  telegramChannels: TelegramChannel[];
  /** Id of the channel selected by default in single-click sends. */
  telegramDefaultChannelId: string;
  telegramApiId: string;
  telegramApiHash: string;
}

export const DEFAULT_SETTINGS: DashboardSettings = {
  dashboardName: "News Dashboard",
  searchTopic: "Iran",
  filterKeywords: "Iran, Iranian, Tehran, IRGC, Khamenei, Persian Gulf, nuclear",
  translationTargetLanguage: "Persian (Farsi)",
  translationModel: "llama-3.1-8b-instant",
  aiCustomPrompt: "Rewrite this news article in a clear, concise, and neutral tone. Keep the key facts but make it easier to read.",
  twitterHashtags: "Iran, Tehran, IRGC",
  twitterBearerToken: "",
  telegramBotToken: "",
  telegramChatId: "",
  telegramChannels: [],
  telegramDefaultChannelId: "",
  telegramApiId: "25417419",
  telegramApiHash: "7c38efd5c89d0654327bf219247d4c94",
};

/** Generate a small unique id for a saved channel. */
export function newChannelId(): string {
  return `ch_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`;
}

/** Returns the channel that single-click sends should target. Falls back to first verified, then first. */
export function getDefaultChannel(settings: DashboardSettings): TelegramChannel | undefined {
  const list = settings.telegramChannels || [];
  if (list.length === 0) return undefined;
  if (settings.telegramDefaultChannelId) {
    const match = list.find((c) => c.id === settings.telegramDefaultChannelId);
    if (match) return match;
  }
  return list.find((c) => c.verified) || list[0];
}

/** True if the user has at least one saved channel and a bot token. */
export function isTelegramConfigured(settings: DashboardSettings): boolean {
  return !!settings.telegramBotToken.trim() && (settings.telegramChannels?.length || 0) > 0;
}

// Built-in system prompts — not exposed to users
export const BUILTIN_TRANSLATION_PROMPT = `You are a professional news translator. You will receive a JSON object with "title" and "description" fields. Translate both fields to the target language. Return ONLY a valid JSON object with exactly the same keys. No explanation or extra text outside the JSON.`;

export const BUILTIN_REWRITE_PROMPT = `You are a professional news editor AI. You will receive a JSON object with "title" and "description" fields, along with user instructions. Apply the user's instructions to rewrite both fields. Return ONLY a valid JSON object with exactly the same keys ("title" and "description"). No explanation or extra text outside the JSON.`;

export const GROQ_MODELS = [
  { value: "llama-3.3-70b-versatile", label: "Llama 3.3 70B Versatile" },
  { value: "llama-3.1-8b-instant", label: "Llama 3.1 8B Instant (Faster)" },
  { value: "mixtral-8x7b-32768", label: "Mixtral 8x7B 32K" },
  { value: "gemma2-9b-it", label: "Gemma 2 9B IT" },
];

export const TRANSLATION_LANGUAGES = [
  "English",
  "Arabic",
  "Persian/Farsi",
  "French",
  "German",
  "Spanish",
  "Russian",
  "Turkish",
  "Chinese (Simplified)",
  "Urdu",
  "Hindi",
  "Portuguese",
  "Italian",
  "Japanese",
  "Korean",
];
