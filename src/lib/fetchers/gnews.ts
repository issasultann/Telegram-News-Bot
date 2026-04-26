import { Article } from "../types";
import { cache } from "../cache";
import { filterIranArticles } from "../iran-keywords";

const CACHE_KEY_PREFIX = "gnews";
const BASE_URL = "https://gnews.io/api/v4/search";

interface GNewsArticle {
  title: string;
  description: string;
  content: string;
  url: string;
  image: string | null;
  publishedAt: string;
  source: {
    name: string;
    url: string;
  };
}

interface GNewsResponse {
  totalArticles: number;
  articles: GNewsArticle[];
}

export async function fetchGNews(topic: string = "Iran"): Promise<Article[]> {
  const cacheKey = `${CACHE_KEY_PREFIX}:${topic.toLowerCase().slice(0, 40)}`;
  const cached = cache.get<Article[]>(cacheKey);
  if (cached) return cached;

  const apiKey = process.env.GNEWS_API_KEY;
  if (!apiKey) throw new Error("GNEWS_API_KEY not configured");

  const params = new URLSearchParams({
    q: topic,
    token: apiKey,
    lang: "en",
    max: "10",
  });

  const res = await fetch(`${BASE_URL}?${params}`, { next: { revalidate: 300 } });

  if (!res.ok) {
    const text = await res.text();
    throw new Error(`GNews ${res.status}: ${text}`);
  }

  const json: GNewsResponse = await res.json();

  const articles: Article[] = (json.articles || []).map((item, idx) => ({
    id: `gnews-${idx}-${Date.now()}`,
    title: item.title || "",
    description: item.description || "",
    url: item.url,
    imageUrl: item.image || null,
    source: item.source?.name || "Unknown",
    publishedAt: item.publishedAt,
    categories: [],
    apiSource: "gnews" as const,
  }));

  const filtered = filterIranArticles(articles);
  cache.set(cacheKey, filtered);
  return filtered;
}
