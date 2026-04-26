import { NextRequest, NextResponse } from "next/server";

// Map common language names to MyMemory/ISO-639-1 codes
const LANG_CODES: Record<string, string> = {
  "persian (farsi)": "fa",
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

function getLangCode(name: string): string {
  return LANG_CODES[name.toLowerCase().trim()] ?? name.toLowerCase().slice(0, 2);
}

async function tryTranslateText(text: string, targetCode: string): Promise<string> {
  if (!text.trim()) return text;
  // Try multiple free public translation endpoints
  const endpoints = [
    `https://api.mymemory.translated.net/get?q=${encodeURIComponent(text)}&langpair=en|${targetCode}`,
    `https://translate.argosopentech.com/translate`,
  ];

  // MyMemory (GET)
  try {
    const res = await fetch(endpoints[0], { signal: AbortSignal.timeout(8_000) });
    if (res.ok) {
      const data = await res.json();
      if (data.responseStatus === 200 || data.responseStatus === "200") {
        const translated: string = data.responseData?.translatedText ?? "";
        if (translated && !(translated === translated.toUpperCase() && translated.length > 10)) {
          return translated;
        }
      }
    }
  } catch { /* fall through */ }

  // LibreTranslate fallback (POST)
  try {
    const res = await fetch(endpoints[1], {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ q: text, source: "en", target: targetCode, format: "text" }),
      signal: AbortSignal.timeout(8_000),
    });
    if (res.ok) {
      const data = await res.json();
      if (data.translatedText) return data.translatedText;
    }
  } catch { /* fall through */ }

  throw new Error("All translation services are unreachable from the server. Use client-side mode.");
}

export async function POST(req: NextRequest) {
  let body: { title: string; description: string; targetLanguage: string; model?: string };
  try {
    body = await req.json();
  } catch {
    return NextResponse.json({ error: "Invalid JSON body" }, { status: 400 });
  }

  const { title = "", description = "", targetLanguage } = body;
  const targetCode = getLangCode(targetLanguage ?? "fa");

  // No-op: already English and target is English
  if (targetCode === "en") {
    return NextResponse.json({ title, description });
  }

  try {
    const [translatedTitle, translatedDesc] = await Promise.all([
      title ? tryTranslateText(title, targetCode) : Promise.resolve(""),
      description ? tryTranslateText(description, targetCode) : Promise.resolve(""),
    ]);
    return NextResponse.json({ title: translatedTitle || title, description: translatedDesc || description });
  } catch (err) {
    const msg = err instanceof Error ? err.message : "Translation failed";
    return NextResponse.json({ error: msg }, { status: 500 });
  }
}
