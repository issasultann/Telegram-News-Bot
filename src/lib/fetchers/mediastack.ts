import { Article } from "../types";
import { cache } from "../cache";
import { filterIranArticles } from "../iran-keywords";

const CACHE_KEY_PREFIX = "mediastack";
const BASE_URL = "http://api.mediastack.com/v1/news";

interface MediastackArticle {
  author: string | null;
  title: string;
  description: string;
  url: string;
  image: string | null;
  source: string;
  category: string;
  language: string;
  country: string;
  published_at: string;
}

interface MediastackResponse {
  pagination: { limit: number; offset: number; count: number; total: number };
  data: MediastackArticle[];
}

export async function fetchMediastack(topic: string = "Iran"): Promise<Article[]> {
  const cacheKey = `${CACHE_KEY_PREFIX}:${topic.toLowerCase().slice(0, 40)}`;
  const cached = cache.get<Article[]>(cacheKey);
  if (cached) return cached;

  const apiKey = process.env.MEDIASTACK_API_KEY;
  if (!apiKey) throw new Error("MEDIASTACK_API_KEY not configured");

  const params = new URLSearchParams({
    access_key: apiKey,
    keywords: topic,
    languages: "en",
    limit: "50",
    sort: "published_desc",
  });

  const res = await fetch(`${BASE_URL}?${params}`, { next: { revalidate: 300 } });

  if (!res.ok) {
    const text = await res.text();
    throw new Error(`Mediastack ${res.status}: ${text}`);
  }

  const json: MediastackResponse = await res.json();

  const articles: Article[] = (json.data || []).map((item, idx) => ({
    id: `mediastack-${idx}-${Date.now()}`,
    title: item.title || "",
    description: item.description || "",
    url: item.url,
    imageUrl: item.image || null,
    source: item.source || "Unknown",
    publishedAt: item.published_at,
    categories: item.category ? [item.category] : [],
    apiSource: "mediastack" as const,
  }));

  const filtered = filterIranArticles(articles);
  cache.set(cacheKey, filtered);
  return filtered;
}
