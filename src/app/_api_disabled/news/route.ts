import { NextResponse } from "next/server";
import { fetchTheNewsApi } from "@/lib/fetchers/the-news-api";
import { fetchNewsData } from "@/lib/fetchers/newsdata";
import { fetchCurrents } from "@/lib/fetchers/currents";
import { fetchGNews } from "@/lib/fetchers/gnews";
import { fetchMediastack } from "@/lib/fetchers/mediastack";
import { fetchRssFeeds } from "@/lib/fetchers/rss-feeds";
import { deduplicateArticles } from "@/lib/deduplicate";
import { sanitizeArticles } from "@/lib/sanitize";
import { Article, ApiSource, AggregatedResponse } from "@/lib/types";

export const dynamic = "force-dynamic";
export const revalidate = 0;

export async function GET(request: Request) {
  const { searchParams } = new URL(request.url);
  const topic = searchParams.get("topic") || "Iran";
  const keywords = searchParams.get("keywords") || "";

  const fetchers: { source: ApiSource; fn: () => Promise<Article[]> }[] = [
    { source: "thenewsapi", fn: () => fetchTheNewsApi(topic) },
    { source: "newsdata", fn: () => fetchNewsData(topic) },
    { source: "currents", fn: () => fetchCurrents(topic) },
    { source: "gnews", fn: () => fetchGNews(topic) },
    { source: "mediastack", fn: () => fetchMediastack(topic) },
    { source: "rss", fn: () => fetchRssFeeds(topic, keywords) },
  ];

  const results = await Promise.allSettled(fetchers.map((f) => f.fn()));

  const allArticles: Article[] = [];
  const errors: { source: ApiSource; message: string }[] = [];
  const sourceBreakdown: Record<string, number> = {};

  results.forEach((result, idx) => {
    const source = fetchers[idx].source;
    if (result.status === "fulfilled") {
      const articles = result.value;
      sourceBreakdown[source] = articles.length;
      allArticles.push(...articles);
    } else {
      errors.push({ source, message: result.reason?.message || "Unknown error" });
      sourceBreakdown[source] = 0;
    }
  });

  const sanitized = sanitizeArticles(allArticles);
  const deduplicated = deduplicateArticles(sanitized);

  deduplicated.sort((a, b) => {
    const dateA = new Date(a.publishedAt).getTime();
    const dateB = new Date(b.publishedAt).getTime();
    if (isNaN(dateA) && isNaN(dateB)) return 0;
    if (isNaN(dateA)) return 1;
    if (isNaN(dateB)) return -1;
    return dateB - dateA;
  });

  const response: AggregatedResponse = {
    articles: deduplicated,
    meta: {
      total: deduplicated.length,
      sourceBreakdown: sourceBreakdown as Record<ApiSource, number>,
      errors,
      fetchedAt: new Date().toISOString(),
    },
  };

  return NextResponse.json(response, {
    headers: {
      "Cache-Control": "public, s-maxage=300, stale-while-revalidate=600",
    },
  });
}
