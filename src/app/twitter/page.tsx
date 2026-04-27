"use client";

import { useState, useMemo, useCallback, useEffect } from "react";
import useSWR from "swr";
import Link from "next/link";
import { useSettings } from "@/hooks/use-settings";
import { SettingsContext } from "@/contexts/settings-context";
import { TweetCard } from "@/components/tweet-card";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { ThemeToggle } from "@/components/theme-toggle";
import { Tweet, TweetSearchResponse } from "@/lib/types";
import { translateText, getLangCode } from "@/lib/translate-client";
import {
  ArrowLeft,
  RefreshCw,
  Hash,
  Plus,
  X,
  Search,
  Languages,
  Loader2,
  MessageCircle,
  Send,
} from "lucide-react";
import { sendBatchToTelegram } from "@/lib/telegram-client";
import { appendTelegramHistory } from "@/lib/telegram-history";
import { ChannelPicker } from "@/components/channel-picker";

interface TwitterAPIResponse {
  results: TweetSearchResponse[];
  useOfficialAPI: boolean;
  error?: string;
  message?: string;
}

const fetcher = (url: string) =>
  fetch(url).then(async (r) => {
    const json = await r.json();
    if (!r.ok) return json; // pass error body through
    return json;
  });

function TweetSkeleton() {
  return (
    <div className="rounded-xl border bg-card p-4 space-y-3">
      <div className="flex items-center gap-2.5">
        <Skeleton className="h-9 w-9 rounded-full shrink-0" />
        <div className="space-y-1.5 flex-1">
          <Skeleton className="h-3.5 w-28" />
          <Skeleton className="h-3 w-20" />
        </div>
      </div>
      <Skeleton className="h-3.5 w-full" />
      <Skeleton className="h-3.5 w-5/6" />
      <Skeleton className="h-3.5 w-3/4" />
      <div className="flex gap-3 pt-1">
        <Skeleton className="h-3 w-10" />
        <Skeleton className="h-3 w-10" />
        <Skeleton className="h-3 w-10" />
      </div>
    </div>
  );
}

function TwitterPageContent() {
  const { settings, saveSettings, isLoaded } = useSettings();

  const [hashtags, setHashtags] = useState<string[]>(() =>
    (settings.twitterHashtags || "Iran, Tehran, IRGC")
      .split(",")
      .map((h) => h.trim().replace(/^#/, ""))
      .filter(Boolean)
  );
  const [activeHashtag, setActiveHashtag] = useState<string>("");
  const [newTag, setNewTag] = useState("");
  const [search, setSearch] = useState("");

  // Translation state for tweets
  const [translations, setTranslations] = useState<Map<string, string>>(new Map());
  const [isTranslatingAll, setIsTranslatingAll] = useState(false);
  const [translateProgress, setTranslateProgress] = useState({ done: 0, total: 0 });
  const [showTranslated, setShowTranslated] = useState(false);

  // Telegram bulk publish state
  const [tgPublishState, setTgPublishState] = useState<"idle" | "publishing" | "done" | "error">("idle");
  const [tgPublishMsg, setTgPublishMsg] = useState<string | null>(null);

  const swrKey =
    hashtags.length > 0
      ? `/api/twitter?q=${encodeURIComponent(hashtags.join(","))}${settings.twitterBearerToken ? `&bearer_token=${encodeURIComponent(settings.twitterBearerToken)}` : ""}`
      : null;

  const { data, isLoading, isValidating, error, mutate } = useSWR<TwitterAPIResponse>(
    swrKey,
    fetcher,
    { refreshInterval: 5 * 60 * 1000, revalidateOnFocus: false, dedupingInterval: 10_000 }
  );

  // Sync hashtags from localStorage once settings load
  useEffect(() => {
    if (!isLoaded) return;
    const fromSettings = (settings.twitterHashtags || "")
      .split(",")
      .map((h) => h.trim().replace(/^#/, ""))
      .filter(Boolean);
    if (fromSettings.length > 0) {
      setHashtags(fromSettings);
      setActiveHashtag((prev) => prev || fromSettings[0] || "");
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isLoaded]);

  const persistHashtags = useCallback(
    (tags: string[]) => {
      setHashtags(tags);
      saveSettings({ ...settings, twitterHashtags: tags.join(", ") });
    },
    [saveSettings, settings]
  );

  const addHashtag = () => {
    const tag = newTag.trim().replace(/^#/, "");
    if (!tag || hashtags.includes(tag)) { setNewTag(""); return; }
    const next = [...hashtags, tag];
    persistHashtags(next);
    setNewTag("");
    setActiveHashtag(tag);
  };

  const removeHashtag = (tag: string) => {
    const next = hashtags.filter((h) => h !== tag);
    persistHashtags(next);
    if (activeHashtag === tag) setActiveHashtag(next[0] || "");
  };

  // All tweets from active hashtag (or all if none selected)
  const currentTag = activeHashtag || hashtags[0] || "";
  const rawTweets: Tweet[] = useMemo(() => {
    if (!data?.results) return [];
    if (currentTag) {
      return data.results.find((r) => r.hashtag === currentTag)?.tweets ?? [];
    }
    return data.results.flatMap((r) => r.tweets);
  }, [data, currentTag]);

  // Filter by search
  const filteredTweets = useMemo(() => {
    if (!search.trim()) return rawTweets;
    const q = search.toLowerCase();
    return rawTweets.filter(
      (t) =>
        t.text.toLowerCase().includes(q) ||
        t.author.name.toLowerCase().includes(q) ||
        t.author.username.toLowerCase().includes(q)
    );
  }, [rawTweets, search]);

  // Translate all tweets
  const handleTranslateAll = useCallback(async () => {
    if (isTranslatingAll || filteredTweets.length === 0) return;

    const toTranslate = filteredTweets.filter((t) => !translations.has(t.id));
    if (toTranslate.length === 0) {
      setShowTranslated((v) => !v);
      return;
    }

    setIsTranslatingAll(true);
    setTranslateProgress({ done: 0, total: toTranslate.length });
    setShowTranslated(true);

    const BATCH = 5;
    let done = 0;

    for (let i = 0; i < toTranslate.length; i += BATCH) {
      const batch = toTranslate.slice(i, i + BATCH);
      await Promise.all(
        batch.map(async (tweet) => {
          try {
            const targetCode = getLangCode(settings.translationTargetLanguage);
            const translated = await translateText(tweet.text, targetCode);
            if (translated && translated !== tweet.text) {
              setTranslations((prev) => new Map(prev).set(tweet.id, translated));
            }
          } catch { /* skip */ }
          done++;
          setTranslateProgress({ done, total: toTranslate.length });
        })
      );
      if (i + BATCH < toTranslate.length) {
        await new Promise((r) => setTimeout(r, 500));
      }
    }

    setIsTranslatingAll(false);
  }, [isTranslatingAll, filteredTweets, translations, settings]);

  const handlePublishAllToTelegram = useCallback(async (channelIds: string[]) => {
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
    if (filteredTweets.length === 0) {
      setTgPublishState("error");
      setTgPublishMsg("No tweets to publish.");
      setTimeout(() => { setTgPublishState("idle"); setTgPublishMsg(null); }, 3000);
      return;
    }

    const count = Math.min(filteredTweets.length, 30);
    const totalMessages = count * channels.length;
    const estSeconds = Math.ceil(totalMessages * 1.3);
    if (!window.confirm(
      `Publish ${count} tweet${count !== 1 ? "s" : ""} to ${channels.length} channel${channels.length !== 1 ? "s" : ""}?\n` +
      `Total: ${totalMessages} messages, ~${estSeconds} seconds.`
    )) return;

    setTgPublishState("publishing");
    setTgPublishMsg(`Publishing ${count} tweets to ${channels.length} channel${channels.length !== 1 ? "s" : ""}…`);

    const tweetsToSend = filteredTweets.slice(0, count).map((t) => {
      const translated = showTranslated ? translations.get(t.id) : undefined;
      return translated ? { ...t, text: translated } : t;
    });

    let totalSent = 0;
    let totalFailed = 0;
    for (const ch of channels) {
      try {
        const result = await sendBatchToTelegram(
          settings.telegramBotToken,
          ch.chatId,
          tweetsToSend,
          "tweet"
        );
        if (result.ok) {
          const sent = result.sent ?? 0;
          const failed = result.failed ?? 0;
          totalSent += sent;
          totalFailed += failed;
          appendTelegramHistory({
            kind: "batch",
            status: failed === 0 ? "sent" : "failed",
            title: `${ch.label}: ${sent} tweets sent, ${failed} failed`,
            source: "Twitter",
            chatId: ch.chatId,
            detail: `${count} tweets attempted`,
          });
        } else {
          totalFailed += count;
          appendTelegramHistory({
            kind: "batch",
            status: "failed",
            title: `${ch.label}: bulk publish failed`,
            source: "Twitter",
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
          source: "Twitter",
          chatId: ch.chatId,
          detail: msg,
        });
      }
    }

    if (totalFailed === 0) {
      setTgPublishState("done");
      setTgPublishMsg(`✓ Published ${totalSent} tweet${totalSent !== 1 ? "s" : ""} across ${channels.length} channel${channels.length !== 1 ? "s" : ""}`);
    } else {
      setTgPublishState("error");
      setTgPublishMsg(`Sent ${totalSent}, failed ${totalFailed}.`);
    }
    setTimeout(() => { setTgPublishState("idle"); setTgPublishMsg(null); }, 6000);
  }, [tgPublishState, settings.telegramBotToken, settings.telegramChannels, filteredTweets, showTranslated, translations]);

  const notConfigured =
    data?.error === "not_configured" || data?.error === "auth_failed";

  const totalTweets = data?.results?.reduce((s, r) => s + r.tweets.length, 0) ?? 0;

  if (!isLoaded) return null;

  return (
    <SettingsContext.Provider value={settings}>
      <div className="min-h-screen bg-background">
        {/* Header */}
        <header className="sticky top-0 z-50 border-b bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60">
          <div className="max-w-7xl mx-auto px-3 sm:px-6 lg:px-8">
            <div className="flex items-center justify-between h-14 sm:h-16 gap-2 sm:gap-4">
              <div className="flex items-center gap-2 sm:gap-3 min-w-0">
                <Link href="/">
                  <Button variant="ghost" size="sm" className="gap-1 sm:gap-1.5 text-muted-foreground hover:text-foreground h-8 px-2 sm:px-3">
                    <ArrowLeft className="h-4 w-4" />
                    <span className="hidden sm:inline">Dashboard</span>
                  </Button>
                </Link>
                <div className="h-5 w-px bg-border hidden sm:block" />
                <div className="flex items-center gap-2 min-w-0">
                  <div className="h-7 w-7 sm:h-8 sm:w-8 rounded-lg bg-sky-500/15 flex items-center justify-center shrink-0">
                    <svg className="h-3.5 w-3.5 sm:h-4 sm:w-4 text-sky-500" viewBox="0 0 24 24" fill="currentColor">
                      <path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z" />
                    </svg>
                  </div>
                  <div className="min-w-0">
                    <h1 className="text-sm sm:text-base font-bold leading-tight truncate">X / Twitter Feed</h1>
                    <p className="text-[10px] sm:text-xs text-muted-foreground truncate">
                      {hashtags.length} tag{hashtags.length !== 1 ? "s" : ""}
                      {totalTweets > 0 && ` · ${totalTweets} posts`}
                    </p>
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-1 sm:gap-2 shrink-0">
                <Button
                  variant={showTranslated ? "default" : "outline"}
                  size="sm"
                  onClick={handleTranslateAll}
                  disabled={isTranslatingAll || isLoading || filteredTweets.length === 0}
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
                        {showTranslated && translations.size > 0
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
                  title={`Publish ${Math.min(filteredTweets.length, 30)} tweets to...`}
                  trigger={
                    <Button
                      variant="outline"
                      size="sm"
                      type="button"
                      disabled={tgPublishState === "publishing" || isLoading || filteredTweets.length === 0}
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
                          ? `Publish all visible tweets (${settings.telegramChannels?.length ?? 0} channel${(settings.telegramChannels?.length ?? 0) > 1 ? "s" : ""})`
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
                  onClick={() => { setTranslations(new Map()); setShowTranslated(false); mutate(undefined, { revalidate: true }); }}
                  disabled={isValidating}
                  className="gap-1.5 h-8 px-2 sm:px-3"
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${isValidating ? "animate-spin" : ""}`} />
                  <span className="hidden sm:inline">Refresh</span>
                </Button>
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
                <ThemeToggle />
              </div>
            </div>
          </div>
        </header>

        <main className="max-w-7xl mx-auto px-3 sm:px-6 lg:px-8 py-4 sm:py-6 space-y-4 sm:space-y-6">

          {/* Translation language hint */}
          {showTranslated && translations.size > 0 && (
            <div className="flex items-center gap-2 text-xs text-muted-foreground">
              <Languages className="h-3.5 w-3.5 text-primary" />
              <span>
                Showing <span className="font-medium text-primary">{translations.size}</span> tweets translated to{" "}
                <span className="font-medium">{settings.translationTargetLanguage}</span>
                {" · "}
                <Link href="/" className="underline underline-offset-2 hover:text-foreground">
                  change in Settings
                </Link>
              </span>
            </div>
          )}

          {/* Hashtag management */}
          <div className="rounded-xl border bg-card p-4 space-y-3">
            <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
              Tracked Hashtags
            </p>
            <div className="flex items-center gap-2 flex-wrap">
              {hashtags.map((tag) => (
                <button
                  key={tag}
                  onClick={() => setActiveHashtag(tag)}
                  className={`inline-flex items-center gap-1 px-3 py-1.5 rounded-full text-sm font-medium border transition-all ${
                    currentTag === tag
                      ? "bg-sky-500 text-white border-sky-500 shadow-sm"
                      : "bg-muted/60 text-muted-foreground border-border hover:border-sky-400/60 hover:text-foreground"
                  }`}
                >
                  <Hash className="h-3 w-3" />
                  {tag}
                  <span
                    role="button"
                    tabIndex={0}
                    onClick={(e) => { e.stopPropagation(); removeHashtag(tag); }}
                    onKeyDown={(e) => { if (e.key === "Enter") { e.stopPropagation(); removeHashtag(tag); } }}
                    className="ml-0.5 opacity-60 hover:opacity-100 rounded-full hover:bg-white/20 p-0.5"
                  >
                    <X className="h-2.5 w-2.5" />
                  </span>
                </button>
              ))}

              {/* Add hashtag */}
              <form
                onSubmit={(e) => { e.preventDefault(); addHashtag(); }}
                className="flex items-center gap-1.5"
              >
                <div className="relative">
                  <Hash className="absolute left-2.5 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-muted-foreground" />
                  <Input
                    value={newTag}
                    onChange={(e) => setNewTag(e.target.value)}
                    placeholder="Add hashtag"
                    className="h-8 pl-7 pr-2 text-sm w-36 rounded-full"
                  />
                </div>
                <Button type="submit" size="sm" variant="outline" className="h-8 w-8 p-0 rounded-full">
                  <Plus className="h-3.5 w-3.5" />
                </Button>
              </form>
            </div>
          </div>

          {/* Search bar */}
          {!notConfigured && (
            <div className="relative max-w-sm">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
              <Input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search tweets..."
                className="pl-9"
              />
            </div>
          )}

          {/* Translation progress banner */}
          {isTranslatingAll && (
            <div className="rounded-lg border border-primary/30 bg-primary/5 p-3 flex items-center gap-3">
              <Loader2 className="h-4 w-4 animate-spin text-primary shrink-0" />
              <div className="flex-1">
                <p className="text-sm font-medium">Translating to {settings.translationTargetLanguage}...</p>
                <div className="mt-1.5 h-1.5 bg-muted rounded-full overflow-hidden">
                  <div
                    className="h-full bg-primary rounded-full transition-all duration-300"
                    style={{ width: `${translateProgress.total > 0 ? (translateProgress.done / translateProgress.total) * 100 : 0}%` }}
                  />
                </div>
                <p className="text-xs text-muted-foreground mt-1">{translateProgress.done} of {translateProgress.total} tweets</p>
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

          {/* Tweet count */}
          {!isLoading && !notConfigured && filteredTweets.length > 0 && (
            <div className="flex items-center justify-between">
              <p className="text-sm text-muted-foreground">
                Showing <span className="font-semibold text-foreground">{filteredTweets.length}</span> posts
                {search && <> matching &quot;<span className="font-medium">{search}</span>&quot;</>}
                {showTranslated && translations.size > 0 && (
                  <span className="text-primary ml-2">· {translations.size} translated</span>
                )}
              </p>
              <Badge variant="outline" className="text-xs">
                #{currentTag}
              </Badge>
            </div>
          )}

          {/* Content area */}
          {notConfigured ? (
            <div className="rounded-xl border border-dashed p-12 text-center">
              <div className="h-14 w-14 rounded-2xl bg-sky-500/10 flex items-center justify-center mx-auto mb-4">
                <svg className="h-7 w-7 text-sky-500" viewBox="0 0 24 24" fill="currentColor">
                  <path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z" />
                </svg>
              </div>
              <h3 className="text-lg font-semibold mb-2">
                {data?.error === "auth_failed" ? "Authentication Failed" : "Twitter Not Connected"}
              </h3>
              <p className="text-sm text-muted-foreground max-w-md mx-auto mb-4">
                {data?.message || "Add your throwaway X account cookies to .env.local to fetch live tweets."}
              </p>
              <div className="inline-block text-left bg-muted rounded-lg p-4 text-sm font-mono space-y-1 mb-4">
                <p className="text-muted-foreground"># .env.local</p>
                <p><span className="text-sky-500">TWITTER_CT0</span>=your_ct0_value</p>
                <p><span className="text-sky-500">TWITTER_AUTH_TOKEN</span>=your_auth_token</p>
              </div>
              <p className="text-xs text-muted-foreground">
                Get these from DevTools → Application → Cookies → https://x.com
              </p>
            </div>
          ) : isLoading ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {[...Array(9)].map((_, i) => <TweetSkeleton key={i} />)}
            </div>
          ) : error ? (
            <div className="rounded-xl border border-dashed p-10 text-center text-muted-foreground">
              <MessageCircle className="h-10 w-10 mx-auto mb-3 opacity-20" />
              <p className="text-sm font-medium">Failed to load tweets</p>
              <p className="text-xs mt-1 max-w-sm mx-auto">{String(error)}</p>
              <Button variant="outline" size="sm" className="mt-4" onClick={() => mutate()}>
                <RefreshCw className="h-3.5 w-3.5 mr-1.5" /> Retry
              </Button>
            </div>
          ) : filteredTweets.length === 0 ? (
            search ? (
              <div className="rounded-xl border border-dashed p-10 text-center text-muted-foreground">
                <MessageCircle className="h-10 w-10 mx-auto mb-3 opacity-20" />
                <p className="text-sm font-medium">No tweets matching &quot;{search}&quot;</p>
                <Button variant="ghost" size="sm" className="mt-3" onClick={() => setSearch("")}>
                  Clear search
                </Button>
              </div>
            ) : (
              <div className="rounded-xl border-2 border-dashed border-amber-300/40 dark:border-amber-700/30 bg-amber-50/30 dark:bg-amber-950/10 p-8 text-center">
                <div className="h-14 w-14 mx-auto mb-4 rounded-full bg-amber-500/15 flex items-center justify-center">
                  <MessageCircle className="h-7 w-7 text-amber-600 dark:text-amber-400" />
                </div>
                <p className="text-base font-semibold mb-1">No tweets found for #{currentTag}</p>
                <p className="text-xs text-muted-foreground max-w-md mx-auto leading-relaxed mb-5">
                  Public Twitter scrapers (Brave / DuckDuckGo) are rate-limiting our backend&apos;s datacenter IP.
                  This is intermittent — try Refresh in a minute, or set up the official Twitter API for reliable results.
                </p>
                <div className="flex items-center gap-2 justify-center flex-wrap">
                  <Button variant="default" size="sm" onClick={() => mutate()} className="gap-1.5">
                    <RefreshCw className="h-3.5 w-3.5" /> Try Again
                  </Button>
                  <a
                    href="https://developer.x.com/en/portal/products/free"
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1.5 text-xs font-medium px-3 py-1.5 rounded-md border bg-background hover:bg-muted/50 transition-colors"
                  >
                    Get Twitter Bearer Token →
                  </a>
                </div>
                <p className="text-[10px] text-muted-foreground/70 mt-4">
                  Then set <code className="bg-muted px-1 py-0.5 rounded font-mono">TWITTER_BEARER_TOKEN</code> on the Railway backend &amp; redeploy.
                </p>
              </div>
            )
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {filteredTweets.map((tweet) => {
                const translatedText = showTranslated ? translations.get(tweet.id) : undefined;
                return (
                  <TweetCard
                    key={tweet.id}
                    tweet={translatedText ? { ...tweet, text: translatedText } : tweet}
                    isTranslated={!!translatedText}
                  />
                );
              })}
            </div>
          )}

          {/* Last updated */}
          {!isLoading && totalTweets > 0 && (
            <p className="text-xs text-muted-foreground/60 text-center">
              Refreshes every 5 minutes · Use a throwaway account · Keep request rate low
            </p>
          )}
        </main>
      </div>
    </SettingsContext.Provider>
  );
}

export default function TwitterPage() {
  return <TwitterPageContent />;
}
