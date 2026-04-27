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
  telegramChatId: string;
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
  telegramApiId: "25417419",
  telegramApiHash: "7c38efd5c89d0654327bf219247d4c94",
};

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
