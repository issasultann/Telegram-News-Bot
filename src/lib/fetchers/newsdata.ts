import { Article } from "../types";
import { cache } from "../cache";
import { filterIranArticles } from "../iran-keywords";

const CACHE_KEY_PREFIX = "newsdata";
const BASE_URL = "https://newsdata.io/api/1/latest";

interface NewsDataArticle {
  article_id: string;
  title: string;
  description: string | null;
  link: string;
  image_url: string | null;
  source_id: string;
  source_name: string;
  pubDate: string;
  category: string[];
  country: string[];
  language: string;
}

interface NewsDataResponse {
  status: string;
  totalResults: number;
  results: NewsDataArticle[];
}

export async function fetchNewsData(topic: string = "Iran"): Promise<Article[]> {
  const cacheKey = `${CACHE_KEY_PREFIX}:${topic.toLowerCase().slice(0, 40)}`;
  const cached = cache.get<Article[]>(cacheKey);
  if (cached) return cached;

  const apiKey = process.env.NEWSDATA_API_KEY;
  if (!apiKey) throw new Error("NEWSDATA_API_KEY not configured");

  const params = new URLSearchParams({
    apikey: apiKey,
    q: topic,
    language: "en",
  });

  const res = await fetch(`${BASE_URL}?${params}`, { next: { revalidate: 300 } });

  if (!res.ok) {
    const text = await res.text();
    throw new Error(`NewsData.io ${res.status}: ${text}`);
  }

  const json: NewsDataResponse = await res.json();

  const articles: Article[] = (json.results || []).map((item) => ({
    id: `newsdata-${item.article_id}`,
    title: item.title || "",
    description: item.description || "",
    url: item.link,
    imageUrl: item.image_url || null,
    source: item.source_name || item.source_id || "Unknown",
    publishedAt: item.pubDate,
    categories: item.category || [],
    apiSource: "newsdata" as const,
  }));

  const filtered = filterIranArticles(articles);
  cache.set(cacheKey, filtered);
  return filtered;
}
