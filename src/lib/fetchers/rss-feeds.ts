import Parser from "rss-parser";
import { Article } from "../types";
import { cache } from "../cache";
import { filterByKeywords } from "../iran-keywords";
import { RSS_FEEDS } from "../constants";

const CACHE_KEY_PREFIX = "rss-feeds";
const parser = new Parser({
  timeout: 10000,
  headers: {
    "User-Agent": "IranNewsDashboard/1.0",
  },
});

function safeString(val: unknown): string {
  if (val === null || val === undefined) return "";
  if (typeof val === "string") return val;
  if (typeof val === "object" && val !== null) {
    const obj = val as Record<string, unknown>;
    if (typeof obj._ === "string") return obj._;
    if (typeof obj.$ === "string") return obj.$;
    try { return JSON.stringify(val); } catch { return ""; }
  }
  return String(val);
}

function safeCategories(cats: unknown): string[] {
  if (!cats || !Array.isArray(cats)) return [];
  return cats.map((c) => safeString(c)).filter(Boolean);
}

export async function fetchRssFeeds(topic: string = "Iran", keywords: string = ""): Promise<Article[]> {
  const cacheKey = `${CACHE_KEY_PREFIX}:${topic.toLowerCase().slice(0, 40)}`;
  const cached = cache.get<Article[]>(cacheKey);
  if (cached) return cached;

  const feedPromises = RSS_FEEDS.map(async (feed) => {
    try {
      const parsed = await parser.parseURL(feed.url);
      return (parsed.items || []).map((item, idx) => ({
        id: `rss-${feed.name.replace(/\s+/g, "-").toLowerCase()}-${idx}`,
        title: safeString(item.title),
        description: safeString(item.contentSnippet || item.content || item.summary),
        url: safeString(item.link),
        imageUrl: null,
        source: feed.name,
        publishedAt: safeString(item.pubDate || item.isoDate) || new Date().toISOString(),
        categories: safeCategories(item.categories),
        apiSource: "rss" as const,
      }));
    } catch {
      return [];
    }
  });

  const results = await Promise.allSettled(feedPromises);
  const allArticles: Article[] = [];

  for (const result of results) {
    if (result.status === "fulfilled") {
      allArticles.push(...result.value);
    }
  }

  const filtered = filterByKeywords(allArticles, keywords || topic, topic);
  cache.set(cacheKey, filtered);
  return filtered;
}
