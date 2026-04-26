export const IRAN_KEYWORDS = [
  "iran",
  "iranian",
  "tehran",
  "isfahan",
  "irgc",
  "khamenei",
  "raisi",
  "pezeshkian",
  "persian gulf",
  "strait of hormuz",
  "natanz",
  "fordow",
  "jcpoa",
  "rouhani",
  "hezbollah iran",
  "iranian regime",
  "islamic republic",
  "ayatollah",
  "zarif",
  "tabriz",
  "mashhad",
  "shiraz",
  "qom",
  "ahmadinejad",
  "nuclear iran",
  "iran nuclear",
  "iran sanctions",
  "iranian military",
  "quds force",
  "soleimani",
];

const keywordRegex = new RegExp(
  IRAN_KEYWORDS.map((k) => k.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|"),
  "i"
);

export function matchesIran(text: string): boolean {
  if (!text) return false;
  return keywordRegex.test(text);
}

export function filterIranArticles<T extends { title: string; description: string }>(
  articles: T[]
): T[] {
  return articles.filter(
    (a) => matchesIran(a.title) || matchesIran(a.description)
  );
}

export function filterByKeywords<T extends { title: string; description: string }>(
  articles: T[],
  keywords: string,
  topic: string
): T[] {
  const topicLower = topic.toLowerCase().trim();
  if (topicLower === "iran" || topicLower === "iranian") {
    return filterIranArticles(articles);
  }
  const words = keywords
    .split(",")
    .map((k) => k.trim().toLowerCase())
    .filter(Boolean);
  if (words.length === 0) {
    const topicWords = topic.toLowerCase().split(/\s+/).filter(Boolean);
    return articles.filter((a) => {
      const text = `${a.title} ${a.description}`.toLowerCase();
      return topicWords.some((w) => text.includes(w));
    });
  }
  return articles.filter((a) => {
    const text = `${a.title} ${a.description}`.toLowerCase();
    return words.some((w) => text.includes(w));
  });
}
