"use client";

import { useState } from "react";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Article, API_SOURCES } from "@/lib/types";
import { ExternalLink, Calendar, Languages, RotateCcw, Loader2, Sparkles, Copy, Check, Expand } from "lucide-react";
import { formatDistanceToNow } from "date-fns";
import { useSettingsContext } from "@/contexts/settings-context";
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

  return (
    <Card className={`group overflow-hidden hover:shadow-lg transition-all duration-300 hover:border-primary/30 flex flex-col h-full cursor-pointer ${
      isShowingTranslation ? "ring-1 ring-primary/20" : isShowingRewrite ? "ring-1 ring-purple-400/30" : ""
    }`}
      onClick={() => onExpand?.(article)}
    >
      {article.imageUrl && (
        <div className="relative h-48 overflow-hidden bg-muted">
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
      <CardContent className="flex flex-col flex-1 p-4">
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
        >
          <h3 className="font-semibold text-sm leading-tight mb-2 line-clamp-2 group-hover/link:text-primary transition-colors">
            {displayTitle}
          </h3>
        </a>

        <p className="text-xs text-muted-foreground line-clamp-3 mb-3 flex-1">
          {displayDesc}
        </p>

        <div className="flex items-center justify-between mt-auto pt-2 border-t border-border/50">
          <div className="flex items-center gap-3 text-xs text-muted-foreground">
            <span className="font-medium truncate max-w-[120px]">{article.source}</span>
            <span className="flex items-center gap-1">
              <Calendar className="h-3 w-3" />
              {timeAgo}
            </span>
          </div>
          <div className="flex items-center gap-1" onClick={(e) => e.stopPropagation()}>
            {/* Translate */}
            <Button
              variant="ghost"
              size="sm"
              onClick={handleTranslate}
              disabled={isTranslating}
              className="h-6 px-1.5 text-[10px] gap-1 text-muted-foreground hover:text-primary"
              title={isShowingTranslation ? "Show original" : `Translate to ${settings.translationTargetLanguage}`}
            >
              {isTranslating ? (
                <Loader2 className="h-3 w-3 animate-spin" />
              ) : showLocalTranslated && !globalTranslation ? (
                <RotateCcw className="h-3 w-3" />
              ) : (
                <Languages className="h-3 w-3" />
              )}
              {isTranslating ? "..." : showLocalTranslated && !globalTranslation ? "Orig" : settings.translationTargetLanguage.split("/")[0].split(" ")[0]}
            </Button>
            {/* Copy */}
            <button
              onClick={handleCopy}
              className="h-6 w-6 flex items-center justify-center rounded text-muted-foreground hover:text-foreground hover:bg-muted transition-colors"
              title="Copy article"
            >
              {copied ? <Check className="h-3 w-3 text-green-500" /> : <Copy className="h-3 w-3" />}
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
