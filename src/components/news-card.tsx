"use client";

import { useState } from "react";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Article, API_SOURCES } from "@/lib/types";
import { ExternalLink, Calendar, Languages, RotateCcw, Loader2, Copy, Check, Expand, Globe, Send } from "lucide-react";
import { formatDistanceToNow } from "date-fns";
import { useSettingsContext } from "@/contexts/settings-context";
import { sendArticleToTelegram } from "@/lib/telegram-client";
import { appendTelegramHistory } from "@/lib/telegram-history";
import { TranslationEntry } from "@/app/page";

interface NewsCardProps {
  article: Article;
  globalTranslation?: TranslationEntry;
  globalRewrite?: TranslationEntry;
  onExpand?: (article: Article) => void;
}

export function NewsCard({ article, globalTranslation, globalRewrite, onExpand }: NewsCardProps) {
  const settings = useSettingsContext();
  const sourceInfo = API_SOURCES[article.apiSource];
  const publishedDate = new Date(article.publishedAt);
  const isValidDate = !isNaN(publishedDate.getTime());
  const timeAgo = isValidDate
    ? formatDistanceToNow(publishedDate, { addSuffix: true })
    : "Unknown date";

  const [copied, setCopied] = useState(false);
  const [localTranslation, setLocalTranslation] = useState<TranslationEntry | null>(null);
  const [isTranslating, setIsTranslating] = useState(false);
  const [showLocalTranslated, setShowLocalTranslated] = useState(false);
  const [translationError, setTranslationError] = useState<string | null>(null);
  const [tgState, setTgState] = useState<"idle" | "sending" | "sent" | "error">("idle");
  const [tgError, setTgError] = useState<string | null>(null);

  const handleTranslate = async () => {
    if (localTranslation) {
      setShowLocalTranslated((v) => !v);
      return;
    }
    
    const activeRewrite = globalRewrite || null;
    const sourceTitle = activeRewrite ? activeRewrite.title : article.title;
    const sourceDesc = activeRewrite ? activeRewrite.description : article.description;

    setIsTranslating(true);
    setTranslationError(null);
    try {
      const res = await fetch("/api/translate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: sourceTitle,
          description: sourceDesc,
          targetLanguage: settings.translationTargetLanguage,
          model: settings.translationModel,
        }),
      });
      const data = await res.json();
      if (data.error) {
        setTranslationError(data.error.slice(0, 160));
      } else {
        setLocalTranslation(data);
        setShowLocalTranslated(true);
      }
    } catch (e) {
      setTranslationError(e instanceof Error ? e.message : "Translation failed");
    } finally {
      setIsTranslating(false);
    }
  };

  // Priority: global translation > local translation > rewrite > original
  const activeRewrite = globalRewrite || null;
  const activeTranslation = globalTranslation || (showLocalTranslated ? localTranslation : null);

  // Translations take priority over rewrites for display since they are the final step
  const displayTitle = activeTranslation
    ? activeTranslation.title
    : activeRewrite
    ? activeRewrite.title
    : article.title;
  const displayDesc = activeTranslation
    ? activeTranslation.description
    : activeRewrite
    ? activeRewrite.description
    : article.description;

  const isShowingTranslation = !!activeTranslation;
  const isShowingRewrite = !!activeRewrite;

  const handleCopy = async () => {
    const title = displayTitle;
    const desc = displayDesc;
    const lines = [`📰 ${title}`, "", desc, "", `🔗 ${article.url}`, `Source: ${article.source} · ${timeAgo}`];
    if (article.imageUrl) lines.push(`🖼️ ${article.imageUrl}`);
    const text = lines.join("\n");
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

  const handleSendToTelegram = async () => {
    if (!settings.telegramBotToken.trim() || !settings.telegramChatId.trim()) {
      setTgState("error");
      setTgError("Telegram not configured. Open Settings → Telegram Publisher.");
      setTimeout(() => { setTgState("idle"); setTgError(null); }, 3500);
      return;
    }
    setTgState("sending");
    setTgError(null);
    try {
      // Send the currently-displayed version (translated/rewritten if active)
      const payload: Article = {
        ...article,
        title: displayTitle,
        description: displayDesc,
      };
      const r = await sendArticleToTelegram(
        settings.telegramBotToken,
        settings.telegramChatId,
        payload
      );
      if (r.ok) {
        setTgState("sent");
        appendTelegramHistory({
          kind: "article",
          status: "sent",
          title: displayTitle.slice(0, 200),
          source: article.source,
          url: article.url,
          chatId: settings.telegramChatId,
          detail: r.result?.messageId ? `messageId ${r.result.messageId}` : undefined,
        });
        setTimeout(() => setTgState("idle"), 2500);
      } else {
        setTgState("error");
        const msg = (r.error || "Failed to send").slice(0, 140);
        setTgError(msg);
        appendTelegramHistory({
          kind: "article",
          status: "failed",
          title: displayTitle.slice(0, 200),
          source: article.source,
          url: article.url,
          chatId: settings.telegramChatId,
          detail: msg,
        });
        setTimeout(() => { setTgState("idle"); setTgError(null); }, 4000);
      }
    } catch (e) {
      setTgState("error");
      const msg = e instanceof Error ? e.message.slice(0, 140) : "Failed to send";
      setTgError(msg);
      appendTelegramHistory({
        kind: "article",
        status: "failed",
        title: displayTitle.slice(0, 200),
        source: article.source,
        url: article.url,
        chatId: settings.telegramChatId,
        detail: msg,
      });
      setTimeout(() => { setTgState("idle"); setTgError(null); }, 4000);
    }
  };

  // Extract domain from article URL for display
  const sourceDomain = (() => {
    try {
      return new URL(article.url).hostname.replace(/^www\./, "");
    } catch {
      return "";
    }
  })();

  return (
    <Card className={`group overflow-hidden hover:shadow-lg transition-all duration-300 hover:border-primary/30 flex flex-col h-full cursor-pointer ${
      isShowingTranslation ? "ring-1 ring-primary/20" : isShowingRewrite ? "ring-1 ring-purple-400/30" : ""
    }`}
      onClick={() => onExpand?.(article)}
    >
      {article.imageUrl && (
        <div className="relative h-36 sm:h-48 overflow-hidden bg-muted">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={article.imageUrl}
            alt={article.title}
            className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
            loading="lazy"
            onError={(e) => {
              (e.target as HTMLImageElement).style.display = "none";
            }}
          />
          <div className="absolute top-2 right-2">
            <Badge
              className="text-[10px]"
              style={{ backgroundColor: sourceInfo.color, color: "white", border: "none" }}
            >
              {sourceInfo.icon} {sourceInfo.name}
            </Badge>
          </div>
          {(isShowingTranslation || isShowingRewrite) && (
            <div className="absolute top-2 left-2 flex gap-1">
              {isShowingRewrite && (
                <Badge className="text-[10px] bg-purple-500 text-white">
                  ✨ AI
                </Badge>
              )}
              {isShowingTranslation && (
                <Badge className="text-[10px] bg-primary text-primary-foreground">
                  🌐 {settings.translationTargetLanguage.split("/")[0]}
                </Badge>
              )}
            </div>
          )}
        </div>
      )}
      <CardContent className="flex flex-col flex-1 p-3 sm:p-4">
        {!article.imageUrl && (
          <div className="mb-2 flex items-center gap-1.5 flex-wrap">
            <Badge
              className="text-[10px]"
              style={{ backgroundColor: sourceInfo.color, color: "white", border: "none" }}
            >
              {sourceInfo.icon} {sourceInfo.name}
            </Badge>
            {isShowingRewrite && (
              <Badge className="text-[10px] bg-purple-500 text-white border-none">
                ✨ AI Rewritten
              </Badge>
            )}
            {isShowingTranslation && (
              <Badge className="text-[10px] bg-primary text-primary-foreground">
                🌐 {settings.translationTargetLanguage.split("/")[0]}
              </Badge>
            )}
          </div>
        )}

        <a
          href={article.url}
          target="_blank"
          rel="noopener noreferrer"
          className="group/link"
          onClick={(e) => e.stopPropagation()}
        >
          <h3 className="font-semibold text-sm leading-tight mb-2 line-clamp-2 group-hover/link:text-primary transition-colors">
            {displayTitle}
          </h3>
        </a>

        <p className="text-xs text-muted-foreground line-clamp-3 mb-3 flex-1">
          {displayDesc}
        </p>

        {/* Source info row */}
        <div className="flex items-center gap-2 mb-2 p-2 rounded-lg bg-muted/50 border border-border/40">
          <div className="flex items-center justify-center h-7 w-7 rounded-md shrink-0" style={{ backgroundColor: sourceInfo.color + "20" }}>
            <Globe className="h-3.5 w-3.5" style={{ color: sourceInfo.color }} />
          </div>
          <div className="flex-1 min-w-0">
            <p className="text-xs font-semibold truncate leading-tight">{article.source}</p>
            <p className="text-[10px] text-muted-foreground truncate">
              {sourceDomain} · via {sourceInfo.name}
            </p>
          </div>
        </div>

        {/* Footer */}
        <div className="flex items-center justify-between mt-auto pt-2 border-t border-border/50">
          <div className="flex items-center gap-1.5 sm:gap-3 text-[10px] sm:text-xs text-muted-foreground min-w-0">
            <span className="flex items-center gap-1 shrink-0">
              <Calendar className="h-3 w-3" />
              <span className="truncate max-w-[80px] sm:max-w-none">{timeAgo}</span>
            </span>
          </div>
          <div className="flex items-center gap-0.5 sm:gap-1 shrink-0" onClick={(e) => e.stopPropagation()}>
            {/* Translate */}
            <Button
              variant="ghost"
              size="sm"
              onClick={handleTranslate}
              disabled={isTranslating}
              className="h-6 px-1 sm:px-1.5 text-[10px] gap-0.5 sm:gap-1 text-muted-foreground hover:text-primary"
              title={isShowingTranslation ? "Show original" : `Translate to ${settings.translationTargetLanguage}`}
            >
              {isTranslating ? (
                <Loader2 className="h-3 w-3 animate-spin" />
              ) : showLocalTranslated && !globalTranslation ? (
                <RotateCcw className="h-3 w-3" />
              ) : (
                <Languages className="h-3 w-3" />
              )}
              <span className="hidden sm:inline">
                {isTranslating ? "..." : showLocalTranslated && !globalTranslation ? "Orig" : settings.translationTargetLanguage.split("/")[0].split(" ")[0]}
              </span>
            </Button>
            {/* Copy */}
            <button
              onClick={handleCopy}
              className="h-6 w-6 flex items-center justify-center rounded text-muted-foreground hover:text-foreground hover:bg-muted transition-colors"
              title="Copy article"
            >
              {copied ? <Check className="h-3 w-3 text-green-500" /> : <Copy className="h-3 w-3" />}
            </button>
            {/* Send to Telegram */}
            <button
              onClick={handleSendToTelegram}
              disabled={tgState === "sending"}
              className={`h-6 w-6 flex items-center justify-center rounded transition-colors ${
                tgState === "sent"
                  ? "text-green-500 bg-green-500/10"
                  : tgState === "error"
                  ? "text-red-500 bg-red-500/10"
                  : settings.telegramBotToken && settings.telegramChatId
                  ? "text-sky-500 hover:text-sky-600 hover:bg-sky-500/10"
                  : "text-muted-foreground/60 hover:text-sky-500 hover:bg-muted"
              }`}
              title={
                tgError ||
                (settings.telegramBotToken && settings.telegramChatId
                  ? `Send to Telegram (${settings.telegramChatId})`
                  : "Send to Telegram (configure in Settings)")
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
            {/* Expand */}
            <button
              onClick={() => onExpand?.(article)}
              className="h-6 w-6 flex items-center justify-center rounded text-muted-foreground hover:text-primary hover:bg-muted transition-colors"
              title="View full article"
            >
              <Expand className="h-3 w-3" />
            </button>
            {/* External link */}
            <a
              href={article.url}
              target="_blank"
              rel="noopener noreferrer"
              onClick={(e) => e.stopPropagation()}
              className="h-6 w-6 flex items-center justify-center rounded text-muted-foreground hover:text-primary hover:bg-muted transition-colors"
              title="Open original article"
            >
              <ExternalLink className="h-3 w-3" />
            </a>
          </div>
        </div>

        {translationError && (
          <p className="text-[10px] text-red-500 mt-1 leading-tight">{translationError}</p>
        )}

        {article.categories.length > 0 && (
          <div className="flex flex-wrap gap-1 mt-2">
            {article.categories.slice(0, 3).map((cat, i) => {
              const label = typeof cat === "string" ? cat : String(cat);
              return (
                <Badge key={`${label}-${i}`} variant="secondary" className="text-[10px] px-1.5 py-0">
                  {label}
                </Badge>
              );
            })}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
