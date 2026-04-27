"use client";

import { useState, useMemo, useCallback } from "react";
import { useSettings } from "@/hooks/use-settings";
import Link from "next/link";
import { useNews } from "@/hooks/use-news";
import { NewsModal } from "@/components/news-modal";
import { SettingsContext } from "@/contexts/settings-context";
import { SettingsPanel } from "@/components/settings-panel";
import { StatsBar, SourceBreakdown } from "@/components/stats-bar";
import { SearchBar } from "@/components/search-bar";
import { SourceFilter } from "@/components/source-filter";
import { DateFilter, DateRange } from "@/components/date-filter";
import { NewsGrid } from "@/components/news-grid";
import { ErrorList } from "@/components/error-list";
import { ThemeToggle } from "@/components/theme-toggle";
import { Button } from "@/components/ui/button";
import { ApiSource, Article } from "@/lib/types";
import { translateArticle } from "@/lib/translate-client";
import { sendBatchToTelegram } from "@/lib/telegram-client";
import { appendTelegramHistory } from "@/lib/telegram-history";
import { ChannelPicker } from "@/components/channel-picker";
import { RefreshCw, Globe, Settings2, Languages, Loader2, Sparkles, Send } from "lucide-react";

const XLogo = () => (
  <svg className="h-3.5 w-3.5" viewBox="0 0 24 24" fill="currentColor">
    <path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z" />
  </svg>
);

export interface TranslationEntry {
  title: string;
  description: string;
}

// Batch process articles with concurrency limit and delay to avoid rate limiting
async function batchProcess(
  articles: Article[],
  processFn: (article: Article) => Promise<TranslationEntry | null>,
  onProgress: (done: number, total: number) => void,
  onResult: (id: string, result: TranslationEntry) => void
) {
  const CONCURRENCY = 5; // llama-3.1-8b-instant is fast, higher concurrency is fine
  const DELAY_BETWEEN_BATCHES = 200; // ms delay between batches

  let completed = 0;

  for (let i = 0; i < articles.length; i += CONCURRENCY) {
    const batch = articles.slice(i, i + CONCURRENCY);
    const promises = batch.map(async (article) => {
      const result = await processFn(article);
      if (result) {
        onResult(article.id, result);
      }
      completed++;
      onProgress(completed, articles.length);
    });
    await Promise.all(promises);

    // Small delay between batches to avoid rate limiting
    if (i + CONCURRENCY < articles.length) {
      await new Promise((r) => setTimeout(r, DELAY_BETWEEN_BATCHES));
    }
  }
}

export default function Home() {
  const { settings, saveSettings, resetSettings, isLoaded } = useSettings();
  const [search, setSearch] = useState("");
  const [dateRange, setDateRange] = useState<DateRange>("all");
  const [activeSources, setActiveSources] = useState<Set<ApiSource>>(
    new Set<ApiSource>(["thenewsapi", "newsdata", "currents", "gnews", "mediastack", "rss"])
  );
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [expandedArticle, setExpandedArticle] = useState<Article | null>(null);

  // Translation state
  const [translations, setTranslations] = useState<Map<string, TranslationEntry>>(new Map());
  const [rewriteTranslations, setRewriteTranslations] = useState<Map<string, TranslationEntry>>(new Map());
  const [isTranslatingAll, setIsTranslatingAll] = useState(false);
  const [translateProgress, setTranslateProgress] = useState({ done: 0, total: 0 });
  const [showTranslated, setShowTranslated] = useState(false);

  // AI Rewrite state
  const [rewrites, setRewrites] = useState<Map<string, TranslationEntry>>(new Map());
  const [isRewritingAll, setIsRewritingAll] = useState(false);
  const [rewriteProgress, setRewriteProgress] = useState({ done: 0, total: 0 });
  const [showRewritten, setShowRewritten] = useState(false);

  // Telegram bulk publish state
  const [tgPublishState, setTgPublishState] = useState<"idle" | "publishing" | "done" | "error">("idle");
  const [tgPublishMsg, setTgPublishMsg] = useState<string | null>(null);

  // Use settings-driven topic & keywords — SWR automatically re-fetches when these change
  const topic = settings.searchTopic || "Iran";
  const keywords = settings.filterKeywords || "";

  // SWR-based data fetching: deduplicates, caches, and revalidates properly
  const { data, error, isLoading, refresh } = useNews(topic, keywords);

  const handleRefresh = async () => {
    setIsRefreshing(true);
    await refresh();
    setTimeout(() => setIsRefreshing(false), 1000);
  };

  const toggleSource = (source: ApiSource) => {
    setActiveSources((prev) => {
      const next = new Set(prev);
      if (next.has(source)) {
        next.delete(source);
      } else {
        next.add(source);
      }
      return next;
    });
  };

  const filteredArticles = useMemo(() => {
    if (!data?.articles) return [];

    let articles = data.articles;

    // Filter by active sources
    articles = articles.filter((a) => activeSources.has(a.apiSource));

    // Filter by search
    if (search.trim()) {
      const q = search.toLowerCase();
      articles = articles.filter(
        (a) =>
          a.title.toLowerCase().includes(q) ||
          a.description.toLowerCase().includes(q) ||
          a.source.toLowerCase().includes(q)
      );
    }

    // Filter by date range
    if (dateRange !== "all") {
      const now = Date.now();
      const ranges: Record<string, number> = {
        today: 0,
        "24h": 24 * 60 * 60 * 1000,
        "7d": 7 * 24 * 60 * 60 * 1000,
        "30d": 30 * 24 * 60 * 60 * 1000,
      };

      articles = articles.filter((a) => {
        const pubDate = new Date(a.publishedAt).getTime();
        if (isNaN(pubDate)) return false;

        if (dateRange === "today") {
          const todayStart = new Date();
          todayStart.setHours(0, 0, 0, 0);
          return pubDate >= todayStart.getTime();
        }

        return now - pubDate <= ranges[dateRange];
      });
    }

    return articles;
  }, [data, search, dateRange, activeSources]);

  // ── Translate All ──
  const handleTranslateAll = useCallback(async () => {
    if (isTranslatingAll || filteredArticles.length === 0) return;

    const activeMap = showRewritten ? rewriteTranslations : translations;
    const toTranslate = filteredArticles.filter((a) => !activeMap.has(a.id));
    if (toTranslate.length === 0) {
      setShowTranslated((v) => !v);
      return;
    }

    setIsTranslatingAll(true);
    setTranslateProgress({ done: 0, total: toTranslate.length });
    setShowTranslated(true);

    await batchProcess(
      toTranslate,
      async (article) => {
        try {
          const sourceTitle = showRewritten && rewrites.has(article.id) ? rewrites.get(article.id)!.title : article.title;
          const sourceDesc = showRewritten && rewrites.has(article.id) ? rewrites.get(article.id)!.description : article.description;
          return await translateArticle(sourceTitle, sourceDesc, settings.translationTargetLanguage);
        } catch {
          return null;
        }
      },
      (done, total) => setTranslateProgress({ done, total }),
      (id, result) => {
        if (showRewritten) {
          setRewriteTranslations((prev) => new Map(prev).set(id, result));
        } else {
          setTranslations((prev) => new Map(prev).set(id, result));
        }
      }
    );

    setIsTranslatingAll(false);
  }, [isTranslatingAll, filteredArticles, translations, rewriteTranslations, settings, showRewritten, rewrites]);

  // ── AI Rewrite All ──
  const handleRewriteAll = useCallback(async () => {
    if (isRewritingAll || filteredArticles.length === 0) return;

    const aiPrompt = settings.aiCustomPrompt?.trim() ||
      "Rewrite this news article in a clear, concise, and neutral tone. Keep the key facts but make it easier to read.";

    const toRewrite = filteredArticles.filter((a) => !rewrites.has(a.id));
    if (toRewrite.length === 0) {
      setShowRewritten((v) => !v);
      return;
    }

    setIsRewritingAll(true);
    setRewriteProgress({ done: 0, total: toRewrite.length });
    setShowRewritten(true);

    await batchProcess(
      toRewrite,
      async (article) => {
        try {
          const res = await fetch("/api/rewrite", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              title: article.title,
              description: article.description,
              userPrompt: aiPrompt,
              model: settings.translationModel,
            }),
          });
          const result = await res.json();
          if (!result.error) return result;
        } catch {
          // skip
        }
        return null;
      },
      (done, total) => setRewriteProgress({ done, total }),
      (id, result) => setRewrites((prev) => new Map(prev).set(id, result))
    );

    setIsRewritingAll(false);
  }, [isRewritingAll, filteredArticles, rewrites, settings]);

  const handleToggleTranslations = () => {
    const activeMap = showRewritten ? rewriteTranslations : translations;
    if (activeMap.size > 0) {
      setShowTranslated((v) => !v);
    } else {
      handleTranslateAll();
    }
  };

  const handleToggleRewrites = () => {
    if (rewrites.size > 0) {
      setShowRewritten((v) => !v);
    } else {
      handleRewriteAll();
    }
  };

  const handlePublishAllToTelegram = async (channelIds: string[]) => {
    if (tgPublishState === "publishing") return;

    if (!settings.telegramBotToken.trim()) {
      setTgPublishState("error");
      setTgPublishMsg("Bot token missing. Open the Telegram page to set it up.");
      setTimeout(() => { setTgPublishState("idle"); setTgPublishMsg(null); }, 4000);
      return;
    }
    const channels = (settings.telegramChannels || []).filter((c) => channelIds.includes(c.id));
    if (channels.length === 0) {
      setTgPublishState("error");
      setTgPublishMsg("Pick at least one channel to publish to.");
      setTimeout(() => { setTgPublishState("idle"); setTgPublishMsg(null); }, 4000);
      return;
    }
    if (filteredArticles.length === 0) {
      setTgPublishState("error");
      setTgPublishMsg("No articles to publish.");
      setTimeout(() => { setTgPublishState("idle"); setTgPublishMsg(null); }, 3000);
      return;
    }

    const count = Math.min(filteredArticles.length, 30);
    const totalMessages = count * channels.length;
    const estSeconds = Math.ceil(totalMessages * 1.3);
    if (!window.confirm(
      `Publish ${count} article${count !== 1 ? "s" : ""} to ${channels.length} channel${channels.length !== 1 ? "s" : ""}?\n` +
      `Total: ${totalMessages} messages, ~${estSeconds} seconds.`
    )) return;

    setTgPublishState("publishing");
    setTgPublishMsg(`Publishing ${count} articles to ${channels.length} channel${channels.length !== 1 ? "s" : ""}…`);

    // Apply currently-displayed translations/rewrites
    const activeMap = showTranslated
      ? (showRewritten ? rewriteTranslations : translations)
      : null;
    const articlesToSend = filteredArticles.slice(0, count).map((a) => {
      const t = activeMap?.get(a.id);
      const r = showRewritten ? rewrites.get(a.id) : null;
      const finalTitle = t?.title ?? r?.title ?? a.title;
      const finalDesc = t?.description ?? r?.description ?? a.description;
      return { ...a, title: finalTitle, description: finalDesc };
    });

    let totalSent = 0;
    let totalFailed = 0;
    for (const ch of channels) {
      try {
        const result = await sendBatchToTelegram(
          settings.telegramBotToken,
          ch.chatId,
          articlesToSend,
          "article"
        );
        if (result.ok) {
          const sent = result.sent ?? 0;
          const failed = result.failed ?? 0;
          totalSent += sent;
          totalFailed += failed;
          appendTelegramHistory({
            kind: "batch",
            status: failed === 0 ? "sent" : "failed",
            title: `${ch.label}: ${sent} sent, ${failed} failed`,
            source: "News",
            chatId: ch.chatId,
            detail: `${count} articles attempted`,
          });
        } else {
          totalFailed += count;
          appendTelegramHistory({
            kind: "batch",
            status: "failed",
            title: `${ch.label}: bulk publish failed`,
            source: "News",
            chatId: ch.chatId,
            detail: result.error || "Publish failed",
          });
        }
      } catch (e) {
        totalFailed += count;
        const msg = e instanceof Error ? e.message : "Publish failed";
        appendTelegramHistory({
          kind: "batch",
          status: "failed",
          title: `${ch.label}: bulk publish failed`,
          source: "News",
          chatId: ch.chatId,
          detail: msg,
        });
      }
    }

    if (totalFailed === 0) {
      setTgPublishState("done");
      setTgPublishMsg(`✓ Published ${totalSent} article${totalSent !== 1 ? "s" : ""} across ${channels.length} channel${channels.length !== 1 ? "s" : ""}`);
    } else {
      setTgPublishState("error");
      setTgPublishMsg(`Sent ${totalSent}, failed ${totalFailed}. See activity log for details.`);
    }
    setTimeout(() => { setTgPublishState("idle"); setTgPublishMsg(null); }, 6000);
  };

  // Clear AI results when topic changes
  const handleSaveSettings = useCallback((newSettings: typeof settings) => {
    saveSettings(newSettings);
    if (newSettings.searchTopic !== settings.searchTopic) {
      setTranslations(new Map());
      setRewriteTranslations(new Map());
      setRewrites(new Map());
      setShowTranslated(false);
      setShowRewritten(false);
    }
  }, [saveSettings, settings.searchTopic]);

  // Don't render until settings are loaded from localStorage to prevent flash
  if (!isLoaded) return null;

  const isNonEnglish = settings.translationTargetLanguage.toLowerCase() !== "english";

  return (
    <SettingsContext.Provider value={settings}>
      <div className="min-h-screen bg-background">
        {/* Header */}
        <header className="sticky top-0 z-50 border-b bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60">
          <div className="max-w-7xl mx-auto px-3 sm:px-6 lg:px-8">
            {/* Top row: logo + quick actions */}
            <div className="flex items-center justify-between h-14 sm:h-16">
              <div className="flex items-center gap-2 sm:gap-3 min-w-0">
                <div className="flex items-center justify-center h-8 w-8 sm:h-9 sm:w-9 rounded-lg bg-primary text-primary-foreground shrink-0">
                  <Globe className="h-4 w-4 sm:h-5 sm:w-5" />
                </div>
                <div className="min-w-0">
                  <h1 className="text-sm sm:text-lg font-bold leading-tight truncate">{settings.dashboardName}</h1>
                  <p className="text-[10px] sm:text-xs text-muted-foreground truncate">
                    Tracking: {topic} · 6 sources
                    {isNonEnglish && ` · ${settings.translationTargetLanguage}`}
                  </p>
                </div>
              </div>
              {/* Desktop: full buttons | Mobile: icon-only */}
              <div className="flex items-center gap-1 sm:gap-2 shrink-0">
                <Button
                  variant={showRewritten ? "default" : "outline"}
                  size="sm"
                  onClick={handleToggleRewrites}
                  disabled={isRewritingAll || isLoading}
                  className="gap-1.5 h-8 px-2 sm:px-3"
                >
                  {isRewritingAll ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      <span className="hidden sm:inline">{rewriteProgress.done}/{rewriteProgress.total}</span>
                    </>
                  ) : (
                    <>
                      <Sparkles className="h-3.5 w-3.5" />
                      <span className="hidden sm:inline">
                        {showRewritten && rewrites.size > 0 ? "Show Original" : "AI Rewrite"}
                      </span>
                    </>
                  )}
                </Button>

                <Button
                  variant={showTranslated ? "default" : "outline"}
                  size="sm"
                  onClick={handleToggleTranslations}
                  disabled={isTranslatingAll || isLoading}
                  className="gap-1.5 h-8 px-2 sm:px-3"
                >
                  {isTranslatingAll ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      <span className="hidden sm:inline">{translateProgress.done}/{translateProgress.total}</span>
                    </>
                  ) : (
                    <>
                      <Languages className="h-3.5 w-3.5" />
                      <span className="hidden md:inline">
                        {showTranslated && (showRewritten ? rewriteTranslations : translations).size > 0
                          ? "Show Original"
                          : `Translate → ${settings.translationTargetLanguage.split("/")[0]}`}
                      </span>
                    </>
                  )}
                </Button>

                {/* Publish All to Telegram */}
                <ChannelPicker
                  channels={settings.telegramChannels || []}
                  defaultChannelId={settings.telegramDefaultChannelId}
                  onSend={handlePublishAllToTelegram}
                  isSending={tgPublishState === "publishing"}
                  alwaysShowPicker
                  title={`Publish ${Math.min(filteredArticles.length, 30)} articles to...`}
                  trigger={
                    <Button
                      variant="outline"
                      size="sm"
                      type="button"
                      disabled={tgPublishState === "publishing" || isLoading}
                      className={`gap-1.5 h-8 px-2 sm:px-3 ${
                        tgPublishState === "done"
                          ? "border-green-500/50 text-green-600 dark:text-green-400"
                          : tgPublishState === "error"
                          ? "border-red-500/50 text-red-600 dark:text-red-400"
                          : (settings.telegramChannels?.length ?? 0) > 0 && settings.telegramBotToken
                          ? "border-sky-500/50 text-sky-600 dark:text-sky-400 hover:bg-sky-500/10"
                          : ""
                      }`}
                      title={
                        tgPublishMsg ||
                        ((settings.telegramChannels?.length ?? 0) > 0 && settings.telegramBotToken
                          ? `Publish all visible articles (${settings.telegramChannels?.length ?? 0} channel${(settings.telegramChannels?.length ?? 0) > 1 ? "s" : ""})`
                          : "Open Telegram page to set up channels")
                      }
                    >
                      {tgPublishState === "publishing" ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      ) : (
                        <Send className="h-3.5 w-3.5" />
                      )}
                      <span className="hidden sm:inline">
                        {tgPublishState === "publishing" ? "Publishing..." :
                         tgPublishState === "done" ? "Sent ✓" :
                         "Publish"}
                      </span>
                    </Button>
                  }
                />

                <Button
                  variant="outline"
                  size="sm"
                  onClick={handleRefresh}
                  disabled={isLoading}
                  className="gap-1.5 h-8 px-2 sm:px-3"
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${isRefreshing ? "animate-spin" : ""}`} />
                  <span className="hidden sm:inline">Refresh</span>
                </Button>
                <Link href="/twitter">
                  <Button variant="outline" size="sm" className="gap-1.5 h-8 px-2 sm:px-3">
                    <XLogo />
                    <span className="hidden sm:inline">X Feed</span>
                  </Button>
                </Link>
                <Link href="/telegram">
                  <Button
                    variant="outline"
                    size="sm"
                    className={`gap-1.5 h-8 px-2 sm:px-3 ${
                      settings.telegramBotToken && settings.telegramChatId
                        ? "border-sky-500/40 text-sky-600 dark:text-sky-400 hover:bg-sky-500/10"
                        : ""
                    }`}
                    title={
                      settings.telegramBotToken && settings.telegramChatId
                        ? `Telegram connected (${settings.telegramChatId})`
                        : "Connect your Telegram channel"
                    }
                  >
                    <Send className="h-3.5 w-3.5" />
                    <span className="hidden sm:inline">Telegram</span>
                  </Button>
                </Link>
                <Button variant="outline" size="sm" onClick={() => setSettingsOpen(true)} className="gap-1.5 h-8 px-2 sm:px-3">
                  <Settings2 className="h-3.5 w-3.5" />
                  <span className="hidden sm:inline">Settings</span>
                </Button>
                <ThemeToggle />
              </div>
            </div>
          </div>
        </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-3 sm:px-6 lg:px-8 py-4 sm:py-6 space-y-4 sm:space-y-6">
        {/* Stats */}
        <StatsBar data={data} isLoading={isLoading} />

        {/* Source breakdown */}
        <SourceBreakdown data={data} />

        {/* Errors */}
        {data?.meta.errors && <ErrorList errors={data.meta.errors} />}

        {/* Global error */}
        {error && !data && (
          <div className="rounded-lg border border-red-200 bg-red-50 dark:border-red-900 dark:bg-red-950/50 p-6 text-center">
            <p className="text-red-700 dark:text-red-400 font-medium">Failed to load news data</p>
            <p className="text-sm text-red-600 dark:text-red-500 mt-1">{error.message || "Unknown error"}</p>
            <Button variant="outline" size="sm" onClick={handleRefresh} className="mt-3">
              Try Again
            </Button>
          </div>
        )}

        {/* Translation progress banner */}
        {isTranslatingAll && (
          <div className="rounded-lg border border-primary/30 bg-primary/5 p-3 flex items-center gap-3">
            <Loader2 className="h-4 w-4 animate-spin text-primary" />
            <div className="flex-1">
              <p className="text-sm font-medium">
                Translating to {settings.translationTargetLanguage}...
              </p>
              <div className="mt-1.5 h-1.5 bg-muted rounded-full overflow-hidden">
                <div
                  className="h-full bg-primary rounded-full transition-all duration-300"
                  style={{ width: `${translateProgress.total > 0 ? (translateProgress.done / translateProgress.total) * 100 : 0}%` }}
                />
              </div>
              <p className="text-xs text-muted-foreground mt-1">
                {translateProgress.done} of {translateProgress.total} articles
              </p>
            </div>
          </div>
        )}

        {/* AI Rewrite progress banner */}
        {isRewritingAll && (
          <div className="rounded-lg border border-purple-400/30 bg-purple-500/5 p-3 flex items-center gap-3">
            <Sparkles className="h-4 w-4 animate-pulse text-purple-500" />
            <div className="flex-1">
              <p className="text-sm font-medium">
                AI Rewriting: &quot;{(settings.aiCustomPrompt || "Rewrite article clearly and concisely").slice(0, 60)}{(settings.aiCustomPrompt || "").length > 60 ? "..." : ""}&quot;
              </p>
              <div className="mt-1.5 h-1.5 bg-muted rounded-full overflow-hidden">
                <div
                  className="h-full bg-purple-500 rounded-full transition-all duration-300"
                  style={{ width: `${rewriteProgress.total > 0 ? (rewriteProgress.done / rewriteProgress.total) * 100 : 0}%` }}
                />
              </div>
              <p className="text-xs text-muted-foreground mt-1">
                {rewriteProgress.done} of {rewriteProgress.total} articles
              </p>
            </div>
          </div>
        )}

        {/* Telegram publish banner */}
        {tgPublishMsg && (
          <div className={`rounded-lg border p-3 flex items-center gap-3 ${
            tgPublishState === "done"
              ? "border-green-500/30 bg-green-500/5 text-green-700 dark:text-green-400"
              : tgPublishState === "error"
              ? "border-red-500/30 bg-red-500/5 text-red-700 dark:text-red-400"
              : "border-sky-500/30 bg-sky-500/5 text-sky-700 dark:text-sky-400"
          }`}>
            {tgPublishState === "publishing" ? (
              <Loader2 className="h-4 w-4 animate-spin shrink-0" />
            ) : (
              <Send className="h-4 w-4 shrink-0" />
            )}
            <p className="text-sm font-medium flex-1">{tgPublishMsg}</p>
          </div>
        )}

        {/* Filters */}
        <div className="space-y-4">
          <div className="flex flex-col sm:flex-row gap-4 items-start sm:items-center justify-between">
            <div className="w-full sm:w-80">
              <SearchBar value={search} onChange={setSearch} />
            </div>
            <DateFilter value={dateRange} onChange={setDateRange} />
          </div>
          <SourceFilter activeSources={activeSources} onToggle={toggleSource} />
        </div>

        {/* Results count */}
        {!isLoading && data && (
          <p className="text-sm text-muted-foreground">
            Showing <span className="font-semibold text-foreground">{filteredArticles.length}</span>{" "}
            {filteredArticles.length === 1 ? "article" : "articles"}
            {search && (
              <>
                {" "}matching &quot;<span className="font-medium">{search}</span>&quot;
              </>
            )}
            {showTranslated && (showRewritten ? rewriteTranslations : translations).size > 0 && (
              <span className="text-primary ml-2">
                · {(showRewritten ? rewriteTranslations : translations).size} translated
              </span>
            )}
            {showRewritten && rewrites.size > 0 && (
              <span className="text-purple-500 ml-2">
                · {rewrites.size} rewritten by AI
              </span>
            )}
          </p>
        )}

        {/* News Grid */}
        <NewsGrid
          articles={filteredArticles}
          isLoading={isLoading}
          translations={showTranslated ? (showRewritten ? rewriteTranslations : translations) : undefined}
          rewrites={showRewritten ? rewrites : undefined}
          onExpand={setExpandedArticle}
        />

      </main>

      {/* Footer */}
      <footer className="border-t mt-8 sm:mt-12">
        <div className="max-w-7xl mx-auto px-3 sm:px-6 lg:px-8 py-4 sm:py-6">
          <p className="text-center text-xs text-muted-foreground">
            {settings.dashboardName} — Aggregating news from TheNewsAPI, NewsData.io, Currents API, GNews, Mediastack & RSS Feeds
          </p>
        </div>
      </footer>

      {/* Settings Panel */}
      <SettingsPanel
        isOpen={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        settings={settings}
        onSave={handleSaveSettings}
        onReset={resetSettings}
      />

      {/* Article Modal */}
      <NewsModal
        article={expandedArticle}
        onClose={() => setExpandedArticle(null)}
        translation={
          expandedArticle
            ? showTranslated
              ? (showRewritten ? rewriteTranslations : translations).get(expandedArticle.id)
              : undefined
            : undefined
        }
        rewrite={
          expandedArticle && showRewritten
            ? rewrites.get(expandedArticle.id)
            : undefined
        }
      />
    </div>
    </SettingsContext.Provider>
  );
}
