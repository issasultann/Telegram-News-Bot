"use client";

import { useState } from "react";
import { Tweet } from "@/lib/types";
import { formatDistanceToNow } from "date-fns";
import { Heart, Repeat2, MessageCircle, Copy, Check, ExternalLink, Send, Loader2 } from "lucide-react";
import { useSettingsContext } from "@/contexts/settings-context";
import { sendTweetToTelegram } from "@/lib/telegram-client";
import { appendTelegramHistory } from "@/lib/telegram-history";
import { ChannelPicker } from "@/components/channel-picker";

interface TweetCardProps {
  tweet: Tweet;
  isTranslated?: boolean;
}

export function TweetCard({ tweet, isTranslated }: TweetCardProps) {
  const settings = useSettingsContext();
  const [copied, setCopied] = useState(false);
  const [tgState, setTgState] = useState<"idle" | "sending" | "sent" | "error">("idle");
  const [tgError, setTgError] = useState<string | null>(null);

  const publishedDate = new Date(tweet.createdAt);
  const isValidDate = !isNaN(publishedDate.getTime());
  const timeAgo = isValidDate ? formatDistanceToNow(publishedDate, { addSuffix: true }) : "";

  const initial = tweet.author.name?.[0]?.toUpperCase() || "X";

  const handleCopy = async () => {
    const text = `${tweet.text}\n\n— @${tweet.author.username}\n🔗 ${tweet.url}`;
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      const el = document.createElement("textarea");
      el.value = text;
      document.body.appendChild(el);
      el.select();
      document.execCommand("copy");
      document.body.removeChild(el);
    }
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleSendToChannels = async (channelIds: string[]) => {
    const channels = (settings.telegramChannels || []).filter((c) => channelIds.includes(c.id));
    if (channels.length === 0) {
      setTgState("error");
      setTgError("No channel selected. Open the Telegram page to add one.");
      setTimeout(() => { setTgState("idle"); setTgError(null); }, 3500);
      return;
    }
    if (!settings.telegramBotToken.trim()) {
      setTgState("error");
      setTgError("Bot token missing. Open the Telegram page to set it.");
      setTimeout(() => { setTgState("idle"); setTgError(null); }, 3500);
      return;
    }
    setTgState("sending");
    setTgError(null);
    let okCount = 0;
    let failCount = 0;
    let lastError: string | null = null;
    for (const ch of channels) {
      try {
        const r = await sendTweetToTelegram(settings.telegramBotToken, ch.chatId, tweet);
        if (r.ok) {
          okCount += 1;
          appendTelegramHistory({
            kind: "tweet",
            status: "sent",
            title: tweet.text.slice(0, 200),
            source: `@${tweet.author.username}`,
            url: tweet.url,
            chatId: ch.chatId,
            detail: r.result?.messageId ? `${ch.label} · messageId ${r.result.messageId}` : ch.label,
          });
        } else {
          failCount += 1;
          lastError = (r.error || "Failed to send").slice(0, 140);
          appendTelegramHistory({
            kind: "tweet",
            status: "failed",
            title: tweet.text.slice(0, 200),
            source: `@${tweet.author.username}`,
            url: tweet.url,
            chatId: ch.chatId,
            detail: `${ch.label}: ${lastError}`,
          });
        }
      } catch (e) {
        failCount += 1;
        lastError = e instanceof Error ? e.message.slice(0, 140) : "Failed to send";
        appendTelegramHistory({
          kind: "tweet",
          status: "failed",
          title: tweet.text.slice(0, 200),
          source: `@${tweet.author.username}`,
          url: tweet.url,
          chatId: ch.chatId,
          detail: `${ch.label}: ${lastError}`,
        });
      }
    }
    if (failCount === 0) {
      setTgState("sent");
      setTimeout(() => setTgState("idle"), 2500);
    } else {
      setTgState("error");
      setTgError(
        okCount > 0
          ? `Sent to ${okCount}/${channels.length}. ${lastError ?? ""}`.slice(0, 140)
          : lastError || "Failed to send"
      );
      setTimeout(() => { setTgState("idle"); setTgError(null); }, 4000);
    }
  };

  return (
    <div className="group flex flex-col gap-3 rounded-xl border bg-card p-4 hover:border-sky-400/50 hover:shadow-md transition-all duration-200">
      {/* Author row */}
      <div className="flex items-center gap-2.5">
        {tweet.author.profileImageUrl ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={tweet.author.profileImageUrl}
            alt={tweet.author.name}
            className="h-9 w-9 rounded-full object-cover ring-1 ring-border"
            onError={(e) => { (e.target as HTMLImageElement).style.display = "none"; }}
          />
        ) : (
          <div className="h-9 w-9 rounded-full bg-sky-500/20 border border-sky-400/30 flex items-center justify-center text-sky-600 dark:text-sky-400 font-bold text-sm shrink-0">
            {initial}
          </div>
        )}
        <div className="flex-1 min-w-0">
          <p className="text-sm font-semibold leading-tight truncate">{tweet.author.name}</p>
          <p className="text-xs text-muted-foreground">@{tweet.author.username}</p>
        </div>
        {isTranslated && (
          <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-primary/10 text-primary font-medium">🌐 translated</span>
        )}
      {/* X/Twitter logo */}
        <svg className="h-4 w-4 text-muted-foreground/60 shrink-0" viewBox="0 0 24 24" fill="currentColor">
          <path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z" />
        </svg>
      </div>

      {/* Tweet text */}
      <p className="text-sm leading-relaxed text-foreground/90 flex-1">
        {tweet.text}
      </p>

      {/* Media thumbnail */}
      {tweet.mediaUrl && (
        <div className="rounded-lg overflow-hidden border">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={tweet.mediaUrl}
            alt="Tweet media"
            className="w-full max-h-48 object-cover"
            onError={(e) => { (e.target as HTMLImageElement).parentElement!.style.display = "none"; }}
          />
        </div>
      )}

      {/* Footer */}
      <div className="flex items-center justify-between pt-1 border-t border-border/50">
        {/* Metrics */}
        <div className="flex items-center gap-3 text-xs text-muted-foreground">
          {tweet.metrics && (
            <>
              <span className="flex items-center gap-1">
                <Heart className="h-3 w-3" />
                {tweet.metrics.likes.toLocaleString()}
              </span>
              <span className="flex items-center gap-1">
                <Repeat2 className="h-3 w-3" />
                {tweet.metrics.retweets.toLocaleString()}
              </span>
              <span className="flex items-center gap-1">
                <MessageCircle className="h-3 w-3" />
                {tweet.metrics.replies.toLocaleString()}
              </span>
            </>
          )}
          {timeAgo && <span>{timeAgo}</span>}
        </div>

        {/* Actions */}
        <div className="flex items-center gap-1">
          <button
            onClick={handleCopy}
            className="h-6 w-6 flex items-center justify-center rounded text-muted-foreground hover:text-foreground hover:bg-muted transition-colors"
            title="Copy tweet"
          >
            {copied ? <Check className="h-3 w-3 text-green-500" /> : <Copy className="h-3 w-3" />}
          </button>
          <ChannelPicker
            channels={settings.telegramChannels || []}
            defaultChannelId={settings.telegramDefaultChannelId}
            onSend={handleSendToChannels}
            isSending={tgState === "sending"}
            title="Send tweet to..."
            trigger={
              <button
                type="button"
                disabled={tgState === "sending"}
                className={`h-6 w-6 flex items-center justify-center rounded transition-colors ${
                  tgState === "sent"
                    ? "text-green-500 bg-green-500/10"
                    : tgState === "error"
                    ? "text-red-500 bg-red-500/10"
                    : (settings.telegramChannels?.length ?? 0) > 0 && settings.telegramBotToken
                    ? "text-sky-500 hover:text-sky-600 hover:bg-sky-500/10"
                    : "text-muted-foreground/60 hover:text-sky-500 hover:bg-muted"
                }`}
                title={
                  tgError ||
                  ((settings.telegramChannels?.length ?? 0) > 0 && settings.telegramBotToken
                    ? `Send to Telegram (${settings.telegramChannels?.length ?? 0} channel${(settings.telegramChannels?.length ?? 0) > 1 ? "s" : ""})`
                    : "Send to Telegram (open Telegram page to set up)")
                }
              >
                {tgState === "sending" ? (
                  <Loader2 className="h-3 w-3 animate-spin" />
                ) : tgState === "sent" ? (
                  <Check className="h-3 w-3" />
                ) : (
                  <Send className="h-3 w-3" />
                )}
              </button>
            }
          />
          <a
            href={tweet.url}
            target="_blank"
            rel="noopener noreferrer"
            className="h-6 w-6 flex items-center justify-center rounded text-muted-foreground hover:text-sky-500 hover:bg-sky-500/10 transition-colors"
            title="Open on X"
          >
            <ExternalLink className="h-3 w-3" />
          </a>
        </div>
      </div>
    </div>
  );
}
