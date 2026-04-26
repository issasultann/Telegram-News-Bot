import { Article } from "../types";
import { cache } from "../cache";
import { filterIranArticles } from "../iran-keywords";

const CACHE_KEY_PREFIX = "currents";
const BASE_URL = "https://api.currentsapi.services/v1/search";

interface CurrentsArticle {
  id: string;
  title: string;
  description: string;
  url: string;
  image: string;
  author: string;
  language: string;
  category: string[];
  published: string;
}

interface CurrentsResponse {
  status: string;
  news: CurrentsArticle[];
}

export async function fetchCurrents(topic: string = "Iran"): Promise<Article[]> {
  const cacheKey = `${CACHE_KEY_PREFIX}:${topic.toLowerCase().slice(0, 40)}`;
  const cached = cache.get<Article[]>(cacheKey);
  if (cached) return cached;

  const apiKey = process.env.CURRENTS_API_KEY;
  if (!apiKey) throw new Error("CURRENTS_API_KEY not configured");

  const params = new URLSearchParams({
    apiKey: apiKey,
    keywords: topic,
    language: "en",
  });

  const res = await fetch(`${BASE_URL}?${params}`, { next: { revalidate: 300 } });

  if (!res.ok) {
    const text = await res.text();
    throw new Error(`Currents API ${res.status}: ${text}`);
  }

  const json: CurrentsResponse = await res.json();

  const articles: Article[] = (json.news || []).map((item) => ({
    id: `currents-${item.id}`,
    title: item.title || "",
    description: item.description || "",
    url: item.url,
    imageUrl: item.image && item.image !== "None" ? item.image : null,
    source: item.author || "Unknown",
    publishedAt: item.published,
    categories: item.category || [],
    apiSource: "currents" as const,
  }));

  const filtered = filterIranArticles(articles);
  cache.set(cacheKey, filtered);
  return filtered;
}
