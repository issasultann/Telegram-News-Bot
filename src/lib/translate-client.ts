"use client";

const LANG_CODES: Record<string, string> = {
  "persian (farsi)": "fa",
  "persian/farsi": "fa",
  "persian": "fa",
  "farsi": "fa",
  "arabic": "ar",
  "english": "en",
  "french": "fr",
  "spanish": "es",
  "german": "de",
  "russian": "ru",
  "chinese": "zh",
  "turkish": "tr",
  "urdu": "ur",
  "hindi": "hi",
  "hebrew": "he",
  "japanese": "ja",
  "korean": "ko",
  "italian": "it",
  "portuguese": "pt",
};

export function getLangCode(name: string): string {
  return LANG_CODES[name.toLowerCase().trim()] ?? "fa";
}

// Public Lingva Translate instances — no rate limits, Google-quality, CORS-enabled
const LINGVA_INSTANCES = [
  "https://lingva.ml",
  "https://translate.plausibility.cloud",
  "https://lingva.tiekoetter.com",
  "https://lingva.pussthecat.org",
];

async function tryLingva(text: string, targetCode: string): Promise<string> {
  for (const instance of LINGVA_INSTANCES) {
    try {
      const url = `${instance}/api/v1/en/${targetCode}/${encodeURIComponent(text)}`;
      const res = await fetch(url, { signal: AbortSignal.timeout(8_000) });
      if (!res.ok) continue;
      const data = await res.json();
      if (data.translation && data.translation !== text) return data.translation;
    } catch { /* try next instance */ }
  }
  throw new Error("All Lingva instances failed");
}

async function tryMyMemory(text: string, targetCode: string): Promise<string> {
  const chunk = text.slice(0, 490);
  const url = `https://api.mymemory.translated.net/get?q=${encodeURIComponent(chunk)}&langpair=en|${targetCode}`;
  const res = await fetch(url, { signal: AbortSignal.timeout(8_000) });
  if (!res.ok) throw new Error(`MyMemory HTTP ${res.status}`);
  const data = await res.json();
  const status = Number(data.responseStatus);
  if (status !== 200) throw new Error(`MyMemory quota/error: ${data.responseDetails ?? status}`);
  const result: string = data.responseData?.translatedText ?? "";
  if (!result || (result === result.toUpperCase() && result.replace(/\s/g, "").length > 8))
    throw new Error("MyMemory quota exceeded");
  return result;
}

// Translate a single string — tries Lingva first (no limits), then MyMemory as backup
export async function translateText(text: string, targetCode: string): Promise<string> {
  if (!text?.trim() || targetCode === "en") return text;
  try {
    return await tryLingva(text, targetCode);
  } catch { /* fall through */ }
  try {
    return await tryMyMemory(text, targetCode);
  } catch { /* fall through */ }
  return text; // return original if all services fail
}

// Translate title + description together — the only function pages should call
export async function translateArticle(
  title: string,
  description: string,
  targetLanguage: string
): Promise<{ title: string; description: string }> {
  const targetCode = getLangCode(targetLanguage);
  if (targetCode === "en") return { title, description };
  const [t, d] = await Promise.all([
    title ? translateText(title, targetCode).catch(() => title) : Promise.resolve(""),
    description ? translateText(description, targetCode).catch(() => description) : Promise.resolve(""),
  ]);
  return { title: t || title, description: d || description };
}

// Kept for backward compatibility / Twitter page single-text translate
export { translateText as translateInBrowser };
