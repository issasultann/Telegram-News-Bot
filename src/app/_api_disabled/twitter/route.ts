import { NextRequest, NextResponse } from "next/server";
import { Scraper, SearchMode } from "@the-convocation/twitter-scraper";
import type { Tweet as ScraperTweet } from "@the-convocation/twitter-scraper";
import { Cookie } from "tough-cookie";
import { Tweet, TweetSearchResponse } from "@/lib/types";

// Cache the authenticated scraper across requests in the same server process
let cachedScraper: Scraper | null = null;
let scraperInitialized = false;

async function getAuthenticatedScraper(): Promise<Scraper | null> {
  const ct0 = process.env.TWITTER_CT0;
  const authToken = process.env.TWITTER_AUTH_TOKEN;

  if (!ct0 || !authToken) return null;

  // Re-use cached scraper if session is still valid
  if (scraperInitialized && cachedScraper) {
    const loggedIn = await cachedScraper.isLoggedIn().catch(() => false);
    if (loggedIn) return cachedScraper;
    // Session expired — reset and re-init
    scraperInitialized = false;
    cachedScraper = null;
  }

  try {
    const scraper = new Scraper();

    const cookies = [
      Cookie.parse(`ct0=${ct0}; Domain=.x.com; Path=/`),
      Cookie.parse(`auth_token=${authToken}; Domain=.x.com; Path=/`),
    ].filter((c): c is Cookie => c != null);

    await scraper.setCookies(cookies);

    const loggedIn = await scraper.isLoggedIn();
    if (!loggedIn) {
      console.error("[twitter] Cookies provided but not authenticated. Check TWITTER_CT0 and TWITTER_AUTH_TOKEN.");
      return null;
    }

    cachedScraper = scraper;
    scraperInitialized = true;
    console.log("[twitter] Scraper authenticated successfully.");
    return scraper;
  } catch (err) {
    console.error("[twitter] Failed to init scraper:", err);
    return null;
  }
}

function mapTweet(t: ScraperTweet): Tweet {
  const ts = t.timeParsed
    ? t.timeParsed.toISOString()
    : t.timestamp
    ? new Date(t.timestamp * 1000).toISOString()
    : new Date().toISOString();

  return {
    id: t.id ?? `tw-${Date.now()}-${Math.random()}`,
    text: t.text ?? "",
    createdAt: ts,
    url: t.permanentUrl ?? `https://x.com/i/status/${t.id}`,
    author: {
      name: t.name ?? "Unknown",
      username: t.username ?? "unknown",
    },
    metrics: {
      likes: t.likes ?? 0,
      retweets: t.retweets ?? 0,
      replies: t.replies ?? 0,
    },
    mediaUrl: t.photos?.[0]?.url ?? undefined,
  };
}

async function fetchHashtagTweets(
  scraper: Scraper,
  hashtag: string,
  max = 25
): Promise<Tweet[]> {
  const tag = hashtag.replace(/^#/, "").trim();
  const query = `#${tag} -is:retweet`;
  const results: Tweet[] = [];

  try {
    for await (const tweet of scraper.searchTweets(query, max, SearchMode.Latest)) {
      results.push(mapTweet(tweet));
      if (results.length >= max) break;
    }
  } catch (err) {
    console.error(`[twitter] searchTweets error for #${tag}:`, err);
  }

  return results;
}

export async function GET(req: NextRequest) {
  const { searchParams } = new URL(req.url);
  const rawHashtags = searchParams.get("q") || "";

  if (!rawHashtags.trim()) {
    return NextResponse.json({ error: "No hashtags provided" }, { status: 400 });
  }

  // Check if credentials are configured
  const ct0 = process.env.TWITTER_CT0;
  const authToken = process.env.TWITTER_AUTH_TOKEN;
  if (!ct0 || !authToken) {
    return NextResponse.json(
      {
        error: "not_configured",
        message: "Twitter cookies not set. Add TWITTER_CT0 and TWITTER_AUTH_TOKEN to .env.local.",
      },
      { status: 401 }
    );
  }

  const scraper = await getAuthenticatedScraper();
  if (!scraper) {
    return NextResponse.json(
      {
        error: "auth_failed",
        message: "Twitter authentication failed. Your cookies may have expired — re-export them from your browser.",
      },
      { status: 401 }
    );
  }

  const hashtags = rawHashtags
    .split(",")
    .map((h) => h.trim())
    .filter(Boolean)
    .slice(0, 5);

  const allResults = await Promise.allSettled(
    hashtags.map((h) => fetchHashtagTweets(scraper, h))
  );

  const tweetsPerHashtag: TweetSearchResponse[] = hashtags.map((h, i) => ({
    hashtag: h.replace(/^#/, ""),
    tweets: allResults[i].status === "fulfilled" ? allResults[i].value : [],
    source: "twitter" as const,
  }));

  return NextResponse.json({ results: tweetsPerHashtag, useOfficialAPI: true });
}
