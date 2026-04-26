import { Article } from "../types";
import { cache } from "../cache";
import { filterIranArticles } from "../iran-keywords";

const CACHE_KEY_PREFIX = "thenewsapi";
const BASE_URL = "https://api.thenewsapi.com/v1/news/all";

interface TheNewsApiArticle {
  uuid: string;
  title: string;
  description: string;
  snippet: string;
  url: string;
  image_url: string | null;
  language: string;
  published_at: string;
  source: string;
  categories: string[];
}

interface TheNewsApiResponse {
  meta: { found: number; returned: number; limit: number; page: number };
  data: TheNewsApiArticle[];
}

export async function fetchTheNewsApi(topic: string = "Iran"): Promise<Article[]> {
  const cacheKey = `${CACHE_KEY_PREFIX}:${topic.toLowerCase().slice(0, 40)}`;
  const cached = cache.get<Article[]>(cacheKey);
  if (cached) return cached;

  const apiKey = process.env.THE_NEWS_API_KEY;
  if (!apiKey) throw new Error("THE_NEWS_API_KEY not configured");

  const params = new URLSearchParams({
    api_token: apiKey,
    search: topic,
    search_fields: "title,description,keywords",
    language: "en",
    limit: "50",
  });

  const res = await fetch(`${BASE_URL}?${params}`, { next: { revalidate: 300 } });

  if (!res.ok) {
    const text = await res.text();
    throw new Error(`TheNewsAPI ${res.status}: ${text}`);
  }

  const json: TheNewsApiResponse = await res.json();

  const articles: Article[] = (json.data || []).map((item) => ({
    id: `thenewsapi-${item.uuid}`,
    title: item.title || "",
    description: item.description || item.snippet || "",
    url: item.url,
    imageUrl: item.image_url || null,
    source: item.source || "Unknown",
    publishedAt: item.published_at,
    categories: item.categories || [],
    apiSource: "thenewsapi" as const,
  }));

  const filtered = filterIranArticles(articles);
  cache.set(cacheKey, filtered);
  return filtered;
}
