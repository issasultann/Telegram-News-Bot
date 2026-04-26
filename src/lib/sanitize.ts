import { Article } from "./types";

export function toSafeString(val: unknown): string {
  if (val === null || val === undefined) return "";
  if (typeof val === "string") return val;
  if (typeof val === "number" || typeof val === "boolean") return String(val);
  if (typeof val === "object" && val !== null) {
    const obj = val as Record<string, unknown>;
    // xml2js pattern: { _: "text content", $: { attr: "..." } }
    if (typeof obj._ === "string") return obj._;
    if (typeof obj._ !== "undefined") return toSafeString(obj._);
    // Sometimes just has text under $ or other keys
    const firstStringVal = Object.values(obj).find((v) => typeof v === "string");
    if (typeof firstStringVal === "string") return firstStringVal;
    try { return JSON.stringify(val); } catch { return ""; }
  }
  return "";
}

function toSafeStringArray(val: unknown): string[] {
  if (!val) return [];
  const arr = Array.isArray(val) ? val : [val];
  return arr.map(toSafeString).filter((s) => s.length > 0);
}

export function sanitizeArticle(article: Article): Article {
  return {
    ...article,
    title: toSafeString(article.title),
    description: toSafeString(article.description),
    url: toSafeString(article.url),
    imageUrl: article.imageUrl ? toSafeString(article.imageUrl) : null,
    source: toSafeString(article.source),
    publishedAt: toSafeString(article.publishedAt) || new Date().toISOString(),
    categories: toSafeStringArray(article.categories),
  };
}

export function sanitizeArticles(articles: Article[]): Article[] {
  return articles.map(sanitizeArticle);
}
