import { Article } from "./types";

function normalizeUrl(url: string): string {
  try {
    const u = new URL(url);
    return (u.hostname + u.pathname).toLowerCase().replace(/\/+$/, "");
  } catch {
    return url.toLowerCase().trim();
  }
}

function normalizeTitle(title: string): string {
  return title
    .toLowerCase()
    .replace(/[^a-z0-9\s]/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

function jaccardSimilarity(a: string, b: string): number {
  const wordsA = a.split(" ");
  const wordsB = b.split(" ");
  const setA = new Set(wordsA);
  const setB = new Set(wordsB);
  let intersectionCount = 0;
  Array.from(setA).forEach((x) => {
    if (setB.has(x)) intersectionCount++;
  });
  const unionSet = new Set(wordsA.concat(wordsB));
  if (unionSet.size === 0) return 0;
  return intersectionCount / unionSet.size;
}

export function deduplicateArticles(articles: Article[]): Article[] {
  const seen = new Map<string, Article>();
  const titleIndex: { normalized: string; article: Article }[] = [];

  for (const article of articles) {
    const normUrl = normalizeUrl(article.url);

    if (seen.has(normUrl)) continue;

    const normTitle = normalizeTitle(article.title);
    let isDuplicate = false;

    for (const existing of titleIndex) {
      if (jaccardSimilarity(normTitle, existing.normalized) > 0.75) {
        isDuplicate = true;
        break;
      }
    }

    if (!isDuplicate) {
      seen.set(normUrl, article);
      titleIndex.push({ normalized: normTitle, article });
    }
  }

  const result: Article[] = [];
  seen.forEach((article) => result.push(article));
  return result;
}
