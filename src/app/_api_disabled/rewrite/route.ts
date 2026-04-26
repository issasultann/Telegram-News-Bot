import { NextRequest, NextResponse } from "next/server";
import { BUILTIN_REWRITE_PROMPT } from "@/lib/settings";

export async function POST(req: NextRequest) {
  let body: {
    title: string;
    description: string;
    userPrompt: string;
    model: string;
  };

  try {
    body = await req.json();
  } catch {
    return NextResponse.json({ error: "Invalid JSON body" }, { status: 400 });
  }

  const { title, description, model } = body;
  const userPrompt = body.userPrompt?.trim() ||
    "Rewrite this news article in a clear, concise, and neutral tone. Keep the key facts but make it easier to read.";

  const apiKey = process.env.GROQ_API_KEY;
  if (!apiKey) {
    return NextResponse.json(
      { error: "GROQ_API_KEY is not set in .env.local. Get a free key at https://console.groq.com" },
      { status: 500 }
    );
  }

  const inputJson = JSON.stringify({ title: title || "", description: description || "" });

  const MAX_RETRIES = 3;
  let lastError = "";

  for (let attempt = 0; attempt < MAX_RETRIES; attempt++) {
    try {
      const response = await fetch("https://api.groq.com/openai/v1/chat/completions", {
        method: "POST",
        headers: {
          Authorization: `Bearer ${apiKey}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          model: model || "llama-3.1-8b-instant",
          messages: [
            { role: "system", content: BUILTIN_REWRITE_PROMPT },
            {
              role: "user",
              content: `User instructions: "${userPrompt}"\n\nApply these instructions to the following article:\n${inputJson}`,
            },
          ],
          max_tokens: 1500,
          temperature: 0.3,
        }),
      });

      if (response.status === 429) {
        const retryAfter = response.headers.get("retry-after");
        const waitMs = retryAfter ? parseInt(retryAfter) * 1000 : (attempt + 1) * 2000;
        await new Promise((r) => setTimeout(r, waitMs));
        lastError = "Rate limited by Groq API";
        continue;
      }

      if (!response.ok) {
        const errText = await response.text();
        if (response.status === 403) {
          return NextResponse.json({
            error: "Groq API is not accessible from your network. Try using a VPN or proxy to use AI Rewrite.",
          }, { status: 403 });
        }
        lastError = `Groq API (${response.status}): ${errText.slice(0, 300)}`;
        if (response.status >= 500) {
          await new Promise((r) => setTimeout(r, (attempt + 1) * 1000));
          continue;
        }
        return NextResponse.json({ error: lastError }, { status: 500 });
      }

      const data = await response.json();
      const rawContent: string = data.choices?.[0]?.message?.content || "{}";

      const jsonMatch = rawContent.match(/\{[\s\S]*\}/);
      const jsonStr = jsonMatch ? jsonMatch[0] : rawContent;
      const parsed = JSON.parse(jsonStr);

      return NextResponse.json({
        title: typeof parsed.title === "string" ? parsed.title : title,
        description: typeof parsed.description === "string" ? parsed.description : description,
      });
    } catch (err) {
      lastError = err instanceof Error ? err.message : "Unknown error";
      if (attempt < MAX_RETRIES - 1) {
        await new Promise((r) => setTimeout(r, (attempt + 1) * 1000));
        continue;
      }
    }
  }

  return NextResponse.json({ error: lastError || "AI rewrite failed after retries" }, { status: 500 });
}
