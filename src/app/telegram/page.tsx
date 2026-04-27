"use client";

import { useState, useEffect, useCallback, useMemo } from "react";
import Link from "next/link";
import { useSettings } from "@/hooks/use-settings";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ThemeToggle } from "@/components/theme-toggle";
import {
  ArrowLeft,
  Send,
  Bot,
  Hash,
  CheckCircle2,
  XCircle,
  Loader2,
  Trash2,
  ExternalLink,
  Eye,
  Sparkles,
  Globe,
  Newspaper,
  MessageCircle,
  History,
  Star,
  StarOff,
  Plus,
  Pencil,
  RefreshCw,
} from "lucide-react";
import {
  verifyBotToken,
  getChat,
  sendTestMessage,
  TelegramChat,
} from "@/lib/telegram-client";
import {
  loadTelegramHistory,
  appendTelegramHistory,
  clearTelegramHistory,
  TelegramHistoryEntry,
} from "@/lib/telegram-history";
import { TelegramChannel, newChannelId } from "@/lib/settings";
import { formatDistanceToNow } from "date-fns";

// ─────────────────────────────────────────────────────────────────────
// Helpers
// ─────────────────────────────────────────────────────────────────────

function formatChatId(raw: string): string {
  let s = (raw || "").trim();
  if (!s) return "";
  // Strip Telegram URL prefixes
  const urlMatch = s.match(
    /^(?:https?:\/\/)?(?:www\.)?(?:t\.me|telegram\.me|telegram\.dog)\/(.+)$/i
  );
  if (urlMatch) {
    s = urlMatch[1].split("/")[0].replace(/^@/, "");
  }
  if (/^-?\d+$/.test(s)) return s;
  if (s.startsWith("@")) return s;
  if (s.startsWith("+")) return s;
  return `@${s}`;
}

function humanError(err: string): string {
  const e = (err || "").toLowerCase();
  if (e.includes("unauthorized") || e.includes("invalid bot token")) {
    return "Invalid bot token. Open @BotFather and use /token to copy the correct one.";
  }
  if (e.includes("chat not found")) {
    return "Channel not found. Make sure (1) the bot is added as administrator, (2) the chat ID is correct (e.g. @channel or -1001234567890).";
  }
  if (e.includes("not enough rights") || e.includes("forbidden")) {
    return "Bot doesn't have permission. Make the bot an administrator with 'Post Messages' permission in your channel.";
  }
  if (e.includes("too many requests")) {
    return "Telegram rate limit hit. Wait 30-60 seconds and try again.";
  }
  if (e.includes("network")) {
    return "Network error reaching Telegram. Try again in a few seconds.";
  }
  return err;
}

// ─────────────────────────────────────────────────────────────────────
// Page
// ─────────────────────────────────────────────────────────────────────

export default function TelegramPage() {
  const { settings, saveSettings, isLoaded } = useSettings();

  // ── Bot token state ─────────────────────────────────────────────
  const [botToken, setBotToken] = useState("");
  const [showToken, setShowToken] = useState(false);
  const [botCheck, setBotCheck] = useState<{
    state: "idle" | "checking" | "ok" | "error";
    bot?: { username?: string; first_name?: string; id: number };
    error?: string;
  }>({ state: "idle" });

  // ── New channel form state ──────────────────────────────────────
  const [newLabel, setNewLabel] = useState("");
  const [newChatId, setNewChatId] = useState("");
  const [addCheck, setAddCheck] = useState<{
    state: "idle" | "checking" | "ok" | "error";
    chat?: TelegramChat;
    error?: string;
  }>({ state: "idle" });
  const [addingNow, setAddingNow] = useState(false);

  // ── Per-channel transient state (verifying, sending test, removing) ──
  const [channelOps, setChannelOps] = useState<Record<string, "verifying" | "testing" | null>>({});
  const [channelMsg, setChannelMsg] = useState<Record<string, { type: "ok" | "err"; text: string } | null>>({});

  // ── Activity log ────────────────────────────────────────────────
  const [history, setHistory] = useState<TelegramHistoryEntry[]>([]);

  // ── Edit-label state ────────────────────────────────────────────
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editLabel, setEditLabel] = useState("");

  // ── Load settings into local form once ──────────────────────────
  useEffect(() => {
    if (isLoaded) {
      setBotToken(settings.telegramBotToken);
    }
  }, [isLoaded, settings.telegramBotToken]);

  // ── Load history + listen for updates ───────────────────────────
  useEffect(() => {
    setHistory(loadTelegramHistory());
    const handler = () => setHistory(loadTelegramHistory());
    window.addEventListener("telegram-history-updated", handler);
    window.addEventListener("storage", handler);
    return () => {
      window.removeEventListener("telegram-history-updated", handler);
      window.removeEventListener("storage", handler);
    };
  }, []);

  // ── Auto-verify bot token (debounced) ──────────────────────────
  useEffect(() => {
    if (!botToken.trim()) {
      setBotCheck({ state: "idle" });
      return;
    }
    const t = setTimeout(async () => {
      setBotCheck({ state: "checking" });
      try {
        const r = await verifyBotToken(botToken);
        if (r.ok && r.bot) {
          setBotCheck({ state: "ok", bot: r.bot });
          // Auto-save token if it changed and verifies
          if (botToken.trim() !== settings.telegramBotToken.trim()) {
            saveSettings({ ...settings, telegramBotToken: botToken.trim() });
          }
        } else {
          setBotCheck({ state: "error", error: humanError(r.error || "Verification failed") });
        }
      } catch (e) {
        setBotCheck({
          state: "error",
          error: humanError(e instanceof Error ? e.message : "Verification failed"),
        });
      }
    }, 800);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [botToken]);

  // ── Auto-verify the new-channel form (debounced) ──────────────
  useEffect(() => {
    if (botCheck.state !== "ok" || !newChatId.trim()) {
      setAddCheck({ state: "idle" });
      return;
    }
    const t = setTimeout(async () => {
      setAddCheck({ state: "checking" });
      try {
        const r = await getChat(botToken, newChatId);
        if (r.ok && r.chat) {
          setAddCheck({ state: "ok", chat: r.chat });
        } else {
          setAddCheck({ state: "error", error: humanError(r.error || "Verification failed") });
        }
      } catch (e) {
        setAddCheck({
          state: "error",
          error: humanError(e instanceof Error ? e.message : "Verification failed"),
        });
      }
    }, 800);
    return () => clearTimeout(t);
  }, [newChatId, botToken, botCheck.state]);

  // ─────────────────────────────────────────────────────────────────
  // Channel management
  // ─────────────────────────────────────────────────────────────────

  const channels = settings.telegramChannels || [];
  const defaultId = settings.telegramDefaultChannelId;

  const persistChannels = useCallback(
    (next: TelegramChannel[], nextDefault?: string) => {
      const newDefault =
        nextDefault !== undefined
          ? nextDefault
          : (next.find((c) => c.id === defaultId)?.id || next[0]?.id || "");
      const def = next.find((c) => c.id === newDefault);
      saveSettings({
        ...settings,
        telegramChannels: next,
        telegramDefaultChannelId: newDefault,
        telegramChatId: def?.chatId || "", // keep legacy in sync
      });
    },
    [saveSettings, settings, defaultId]
  );

  const handleAddChannel = useCallback(() => {
    if (addCheck.state !== "ok" || !addCheck.chat) return;
    setAddingNow(true);
    const chat = addCheck.chat;
    const normalizedChatId = formatChatId(newChatId);
    const id = newChannelId();
    const label = newLabel.trim() || chat.title || chat.username || normalizedChatId;
    const ch: TelegramChannel = {
      id,
      chatId: normalizedChatId,
      label,
      title: chat.title,
      chatType: chat.type,
      memberCount: chat.member_count,
      verified: true,
      verifiedAt: Date.now(),
      addedAt: Date.now(),
    };
    const newChannels = [...channels, ch];
    // Make this default if it's the first channel
    const newDefaultId = channels.length === 0 ? id : defaultId;
    persistChannels(newChannels, newDefaultId);
    // Reset form
    setNewLabel("");
    setNewChatId("");
    setAddCheck({ state: "idle" });
    setTimeout(() => setAddingNow(false), 400);
  }, [addCheck, newChatId, newLabel, channels, defaultId, persistChannels]);

  const handleRemoveChannel = useCallback(
    (id: string) => {
      const ch = channels.find((c) => c.id === id);
      if (!ch) return;
      if (!window.confirm(`Remove channel "${ch.label}"? You can re-add it later.`)) return;
      persistChannels(channels.filter((c) => c.id !== id));
    },
    [channels, persistChannels]
  );

  const handleSetDefault = useCallback(
    (id: string) => {
      persistChannels(channels, id);
    },
    [channels, persistChannels]
  );

  const handleVerifyChannel = useCallback(
    async (id: string) => {
      const ch = channels.find((c) => c.id === id);
      if (!ch) return;
      if (!botToken.trim()) {
        setChannelMsg((m) => ({ ...m, [id]: { type: "err", text: "Bot token missing." } }));
        return;
      }
      setChannelOps((s) => ({ ...s, [id]: "verifying" }));
      setChannelMsg((m) => ({ ...m, [id]: null }));
      try {
        const r = await getChat(botToken, ch.chatId);
        if (r.ok && r.chat) {
          const updated: TelegramChannel = {
            ...ch,
            verified: true,
            verifiedAt: Date.now(),
            title: r.chat.title || ch.title,
            chatType: r.chat.type || ch.chatType,
            memberCount: r.chat.member_count ?? ch.memberCount,
          };
          persistChannels(channels.map((c) => (c.id === id ? updated : c)));
          setChannelMsg((m) => ({ ...m, [id]: { type: "ok", text: "Verified" } }));
        } else {
          const updated = { ...ch, verified: false, verifiedAt: Date.now() };
          persistChannels(channels.map((c) => (c.id === id ? updated : c)));
          setChannelMsg((m) => ({
            ...m,
            [id]: { type: "err", text: humanError(r.error || "Verification failed") },
          }));
        }
      } catch (e) {
        setChannelMsg((m) => ({
          ...m,
          [id]: {
            type: "err",
            text: humanError(e instanceof Error ? e.message : "Verification failed"),
          },
        }));
      } finally {
        setChannelOps((s) => ({ ...s, [id]: null }));
        setTimeout(() => setChannelMsg((m) => ({ ...m, [id]: null })), 5000);
      }
    },
    [botToken, channels, persistChannels]
  );

  const handleTestSend = useCallback(
    async (id: string) => {
      const ch = channels.find((c) => c.id === id);
      if (!ch) return;
      if (!botToken.trim()) {
        setChannelMsg((m) => ({ ...m, [id]: { type: "err", text: "Bot token missing." } }));
        return;
      }
      setChannelOps((s) => ({ ...s, [id]: "testing" }));
      setChannelMsg((m) => ({ ...m, [id]: null }));
      try {
        const r = await sendTestMessage(botToken, ch.chatId);
        if (r.ok) {
          setChannelMsg((m) => ({ ...m, [id]: { type: "ok", text: "Test sent ✓" } }));
          appendTelegramHistory({
            kind: "test",
            status: "sent",
            title: "Connection test",
            chatId: ch.chatId,
            source: ch.label,
            detail: r.result?.messageId ? `messageId ${r.result.messageId}` : undefined,
          });
        } else {
          const msg = humanError(r.error || "Test failed");
          setChannelMsg((m) => ({ ...m, [id]: { type: "err", text: msg } }));
          appendTelegramHistory({
            kind: "test",
            status: "failed",
            title: "Connection test",
            chatId: ch.chatId,
            source: ch.label,
            detail: msg,
          });
        }
      } catch (e) {
        const msg = humanError(e instanceof Error ? e.message : "Test failed");
        setChannelMsg((m) => ({ ...m, [id]: { type: "err", text: msg } }));
        appendTelegramHistory({
          kind: "test",
          status: "failed",
          title: "Connection test",
          chatId: ch.chatId,
          source: ch.label,
          detail: msg,
        });
      } finally {
        setChannelOps((s) => ({ ...s, [id]: null }));
        setTimeout(() => setChannelMsg((m) => ({ ...m, [id]: null })), 5000);
      }
    },
    [botToken, channels]
  );

  const handleStartEdit = useCallback((ch: TelegramChannel) => {
    setEditingId(ch.id);
    setEditLabel(ch.label);
  }, []);

  const handleSaveEdit = useCallback(() => {
    if (!editingId) return;
    const trimmed = editLabel.trim();
    if (!trimmed) {
      setEditingId(null);
      return;
    }
    const next = channels.map((c) => (c.id === editingId ? { ...c, label: trimmed } : c));
    persistChannels(next);
    setEditingId(null);
  }, [editingId, editLabel, channels, persistChannels]);

  const handleClearHistory = () => {
    if (window.confirm("Clear all activity log entries?")) {
      clearTelegramHistory();
    }
  };

  // ── Stats ─────────────────────────────────────────────────────
  const stats = useMemo(() => {
    const sent = history.filter((h) => h.status === "sent").length;
    const failed = history.filter((h) => h.status === "failed").length;
    return { sent, failed, total: history.length };
  }, [history]);

  const verifiedCount = channels.filter((c) => c.verified).length;
  const allConnected = botCheck.state === "ok" && channels.length > 0 && verifiedCount === channels.length;

  if (!isLoaded) return null;

  return (
    <div className="min-h-screen bg-background">
      {/* Header */}
      <header className="sticky top-0 z-40 border-b bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60">
        <div className="max-w-5xl mx-auto px-3 sm:px-6 lg:px-8">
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
                  <Send className="h-3.5 w-3.5 sm:h-4 sm:w-4 text-sky-500" />
                </div>
                <div className="min-w-0">
                  <h1 className="text-sm sm:text-base font-bold leading-tight truncate">Telegram Publisher</h1>
                  <p className="text-[10px] sm:text-xs text-muted-foreground truncate">
                    {channels.length === 0 ? "No channels yet" : `${channels.length} channel${channels.length > 1 ? "s" : ""} configured`}
                  </p>
                </div>
              </div>
            </div>
            <ThemeToggle />
          </div>
        </div>
      </header>

      <main className="max-w-5xl mx-auto px-3 sm:px-6 lg:px-8 py-6 space-y-6">
        {/* ── Status hero ─────────────────────────────────────────── */}
        <div
          className={`rounded-xl border-2 p-5 sm:p-6 transition-colors ${
            allConnected
              ? "border-green-500/50 bg-green-500/5"
              : botCheck.state === "ok"
              ? "border-amber-500/40 bg-amber-500/5"
              : "border-border bg-muted/30"
          }`}
        >
          <div className="flex flex-col sm:flex-row sm:items-center gap-4">
            <div
              className={`h-14 w-14 rounded-full flex items-center justify-center shrink-0 ${
                allConnected ? "bg-green-500/15" : "bg-sky-500/15"
              }`}
            >
              {allConnected ? (
                <CheckCircle2 className="h-7 w-7 text-green-500" />
              ) : (
                <Bot className="h-7 w-7 text-sky-500" />
              )}
            </div>
            <div className="flex-1 min-w-0">
              <h2 className="text-lg sm:text-xl font-bold">
                {allConnected
                  ? "Connected & Ready"
                  : botCheck.state === "ok" && channels.length === 0
                  ? "Add your first channel"
                  : botCheck.state === "ok"
                  ? "Verify your channels"
                  : "Set up your bot"}
              </h2>
              <p className="text-sm text-muted-foreground mt-0.5">
                {allConnected ? (
                  <>
                    Bot <span className="font-medium text-foreground">@{botCheck.bot?.username}</span> can post to{" "}
                    <span className="font-medium text-foreground">
                      {channels.length} channel{channels.length > 1 ? "s" : ""}
                    </span>
                    . Use the <strong>Send</strong> button on any card or <strong>Publish</strong> in the header.
                  </>
                ) : botCheck.state === "ok" ? (
                  channels.length === 0
                    ? "Bot is verified. Add a channel below to start publishing."
                    : `${verifiedCount}/${channels.length} channels verified.`
                ) : (
                  "Get a bot token from @BotFather, then add one or more channels below."
                )}
              </p>
            </div>
            {allConnected && (
              <span className="inline-flex items-center gap-1 self-start sm:self-center text-xs font-medium text-green-700 dark:text-green-400 bg-green-500/10 px-2.5 py-1 rounded-full border border-green-500/30">
                <CheckCircle2 className="h-3 w-3" /> Active
              </span>
            )}
          </div>
        </div>

        {/* ── Bot token section ───────────────────────────────────── */}
        <div className="rounded-xl border bg-card overflow-hidden">
          <div className="px-5 py-4 border-b bg-muted/30 flex items-center justify-between gap-2">
            <div>
              <h3 className="font-semibold flex items-center gap-2">
                <Bot className="h-4 w-4 text-sky-500" /> Bot Token
              </h3>
              <p className="text-xs text-muted-foreground mt-0.5">
                One bot can post to many channels. Get a token from{" "}
                <a
                  href="https://t.me/BotFather"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-primary underline"
                >
                  @BotFather
                </a>{" "}
                via <code className="bg-muted px-1 rounded font-mono">/newbot</code>.
              </p>
            </div>
            {botCheck.state === "ok" && botCheck.bot && (
              <span className="hidden sm:inline-flex items-center gap-1 text-xs font-medium text-green-700 dark:text-green-400 bg-green-500/10 px-2 py-1 rounded border border-green-500/30 shrink-0">
                <CheckCircle2 className="h-3 w-3" /> @{botCheck.bot.username}
              </span>
            )}
          </div>
          <div className="p-5 space-y-3">
            <div className="relative">
              <Bot className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
              <Input
                type={showToken ? "text" : "password"}
                value={botToken}
                onChange={(e) => setBotToken(e.target.value)}
                placeholder="123456789:ABC-DEF1234ghIkl-zyx57W2v1u123ew11"
                className="pl-9 pr-20 font-mono text-xs"
                autoComplete="off"
                spellCheck={false}
              />
              <button
                type="button"
                onClick={() => setShowToken((v) => !v)}
                className="absolute right-2 top-1/2 -translate-y-1/2 text-[10px] uppercase text-muted-foreground hover:text-foreground px-2 py-1 rounded"
              >
                {showToken ? "Hide" : "Show"}
              </button>
            </div>
            {botCheck.state === "ok" && botCheck.bot && (
              <p className="flex items-center gap-1.5 text-xs text-green-700 dark:text-green-400">
                <CheckCircle2 className="h-3.5 w-3.5" />
                Verified as <strong>@{botCheck.bot.username}</strong> ({botCheck.bot.first_name}). Saved automatically.
              </p>
            )}
            {botCheck.state === "error" && botCheck.error && (
              <p className="flex items-start gap-1.5 text-xs text-red-600 dark:text-red-400">
                <XCircle className="h-3.5 w-3.5 mt-0.5 shrink-0" /> <span>{botCheck.error}</span>
              </p>
            )}
            {botCheck.state === "checking" && (
              <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
                <Loader2 className="h-3.5 w-3.5 animate-spin" /> Verifying with Telegram...
              </p>
            )}
          </div>
        </div>

        {/* ── Channels section ────────────────────────────────────── */}
        <div className="rounded-xl border bg-card overflow-hidden">
          <div className="px-5 py-4 border-b bg-muted/30 flex items-center justify-between gap-2">
            <div>
              <h3 className="font-semibold flex items-center gap-2">
                <Hash className="h-4 w-4 text-sky-500" /> Channels{" "}
                <span className="text-xs font-normal text-muted-foreground">
                  ({channels.length})
                </span>
              </h3>
              <p className="text-xs text-muted-foreground mt-0.5">
                Add as many channels or groups as you like. The default channel (★) gets one-click sends; others appear in the picker.
              </p>
            </div>
          </div>

          <div className="p-5 space-y-4">
            {/* ── Add channel form ───────────────────────────── */}
            <div
              className={`rounded-lg border-2 border-dashed p-4 ${
                botCheck.state === "ok"
                  ? "border-sky-500/30 bg-sky-500/5"
                  : "border-muted-foreground/20 bg-muted/30 opacity-60"
              }`}
            >
              <p className="text-xs font-semibold flex items-center gap-1.5 mb-3">
                <Plus className="h-3.5 w-3.5 text-sky-500" /> Add a channel
                {botCheck.state !== "ok" && (
                  <span className="text-muted-foreground font-normal">(verify your bot first)</span>
                )}
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-[1fr_2fr_auto] gap-2">
                <Input
                  value={newLabel}
                  onChange={(e) => setNewLabel(e.target.value)}
                  placeholder="Label (optional)"
                  className="text-xs"
                  disabled={botCheck.state !== "ok"}
                  spellCheck={false}
                />
                <div className="relative">
                  <Hash className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
                  <Input
                    value={newChatId}
                    onChange={(e) => setNewChatId(e.target.value)}
                    onBlur={() => setNewChatId((v) => formatChatId(v))}
                    placeholder="@yourchannel · t.me/yourchannel · -1001234567890"
                    className="pl-9 font-mono text-xs"
                    disabled={botCheck.state !== "ok"}
                    spellCheck={false}
                    autoComplete="off"
                  />
                </div>
                <Button
                  size="sm"
                  onClick={handleAddChannel}
                  disabled={addCheck.state !== "ok" || addingNow}
                  className="gap-1.5"
                >
                  {addingNow ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Plus className="h-3.5 w-3.5" />
                  )}
                  Add
                </Button>
              </div>

              {/* Add-form status */}
              <div className="mt-2 min-h-[20px] text-xs">
                {addCheck.state === "checking" && (
                  <span className="flex items-center gap-1.5 text-muted-foreground">
                    <Loader2 className="h-3 w-3 animate-spin" /> Verifying channel...
                  </span>
                )}
                {addCheck.state === "ok" && addCheck.chat && (
                  <span className="flex items-center gap-1.5 text-green-700 dark:text-green-400">
                    <CheckCircle2 className="h-3 w-3" />
                    Will add <strong>{addCheck.chat.title || addCheck.chat.username || newChatId}</strong>
                    {addCheck.chat.member_count !== undefined && (
                      <> · {addCheck.chat.member_count.toLocaleString()} members</>
                    )}
                  </span>
                )}
                {addCheck.state === "error" && addCheck.error && (
                  <span className="flex items-start gap-1.5 text-red-600 dark:text-red-400">
                    <XCircle className="h-3 w-3 mt-0.5 shrink-0" /> {addCheck.error}
                  </span>
                )}
              </div>
            </div>

            {/* ── Channels list ──────────────────────────────── */}
            {channels.length === 0 ? (
              <div className="text-center py-6 text-sm text-muted-foreground">
                <Hash className="h-8 w-8 mx-auto mb-2 opacity-30" />
                No channels yet. Add one above to start publishing.
              </div>
            ) : (
              <ul className="divide-y border rounded-lg overflow-hidden">
                {channels.map((ch) => {
                  const isDefault = ch.id === defaultId;
                  const isEditing = editingId === ch.id;
                  const op = channelOps[ch.id];
                  const msg = channelMsg[ch.id];
                  return (
                    <li key={ch.id} className="bg-background hover:bg-muted/30 transition-colors">
                      <div className="flex flex-col sm:flex-row sm:items-center gap-3 p-3 sm:p-4">
                        {/* Status dot */}
                        <div className="flex items-center gap-2 sm:gap-3 flex-1 min-w-0">
                          <div
                            className={`h-2 w-2 rounded-full shrink-0 ${
                              ch.verified ? "bg-green-500" : "bg-amber-500"
                            }`}
                            title={ch.verified ? "Verified" : "Unverified"}
                          />
                          <div className="flex-1 min-w-0">
                            {isEditing ? (
                              <div className="flex items-center gap-1">
                                <Input
                                  value={editLabel}
                                  onChange={(e) => setEditLabel(e.target.value)}
                                  onKeyDown={(e) => {
                                    if (e.key === "Enter") handleSaveEdit();
                                    if (e.key === "Escape") setEditingId(null);
                                  }}
                                  autoFocus
                                  className="h-7 text-xs"
                                />
                                <Button size="sm" onClick={handleSaveEdit} className="h-7 px-2 text-[10px]">
                                  Save
                                </Button>
                                <Button
                                  size="sm"
                                  variant="ghost"
                                  onClick={() => setEditingId(null)}
                                  className="h-7 px-2 text-[10px]"
                                >
                                  Cancel
                                </Button>
                              </div>
                            ) : (
                              <div className="flex items-center gap-1.5">
                                <p className="text-sm font-medium truncate">{ch.label}</p>
                                {isDefault && (
                                  <span title="Default channel" className="shrink-0">
                                    <Star className="h-3.5 w-3.5 text-amber-500 fill-amber-500" />
                                  </span>
                                )}
                                <button
                                  type="button"
                                  onClick={() => handleStartEdit(ch)}
                                  className="text-muted-foreground hover:text-foreground shrink-0"
                                  title="Edit label"
                                >
                                  <Pencil className="h-3 w-3" />
                                </button>
                              </div>
                            )}
                            <p className="text-[11px] text-muted-foreground truncate font-mono">
                              {ch.chatId}
                              {ch.chatType && ` · ${ch.chatType}`}
                              {ch.memberCount !== undefined && ` · ${ch.memberCount.toLocaleString()} members`}
                            </p>
                            {msg && (
                              <p
                                className={`text-[11px] mt-0.5 ${
                                  msg.type === "ok"
                                    ? "text-green-700 dark:text-green-400"
                                    : "text-red-600 dark:text-red-400"
                                }`}
                              >
                                {msg.text}
                              </p>
                            )}
                          </div>
                        </div>

                        {/* Actions */}
                        <div className="flex items-center gap-1 flex-wrap">
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => handleVerifyChannel(ch.id)}
                            disabled={op === "verifying" || botCheck.state !== "ok"}
                            className="h-7 px-2 gap-1 text-xs"
                            title="Re-verify this channel"
                          >
                            {op === "verifying" ? (
                              <Loader2 className="h-3 w-3 animate-spin" />
                            ) : (
                              <RefreshCw className="h-3 w-3" />
                            )}
                            <span className="hidden sm:inline">Verify</span>
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => handleTestSend(ch.id)}
                            disabled={op === "testing" || botCheck.state !== "ok"}
                            className="h-7 px-2 gap-1 text-xs"
                            title="Send a test message"
                          >
                            {op === "testing" ? (
                              <Loader2 className="h-3 w-3 animate-spin" />
                            ) : (
                              <Send className="h-3 w-3" />
                            )}
                            <span className="hidden sm:inline">Test</span>
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => handleSetDefault(ch.id)}
                            disabled={isDefault}
                            className="h-7 px-2 gap-1 text-xs"
                            title={isDefault ? "Already default" : "Make default"}
                          >
                            {isDefault ? (
                              <Star className="h-3 w-3 fill-amber-500 text-amber-500" />
                            ) : (
                              <StarOff className="h-3 w-3" />
                            )}
                            <span className="hidden sm:inline">{isDefault ? "Default" : "Default"}</span>
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => handleRemoveChannel(ch.id)}
                            className="h-7 px-2 gap-1 text-xs text-red-500 hover:text-red-600 hover:bg-red-500/10"
                            title="Remove channel"
                          >
                            <Trash2 className="h-3 w-3" />
                            <span className="hidden sm:inline">Remove</span>
                          </Button>
                        </div>
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>
        </div>

        {/* ── Stats + Activity log ─────────────────────────────────── */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <div className="lg:col-span-1 space-y-3">
            <StatCard icon={<CheckCircle2 className="h-4 w-4" />} label="Sent" value={stats.sent} tone="green" />
            <StatCard icon={<XCircle className="h-4 w-4" />} label="Failed" value={stats.failed} tone="red" />
            <StatCard icon={<History className="h-4 w-4" />} label="Total" value={stats.total} tone="muted" />
          </div>

          <div className="lg:col-span-2 rounded-xl border bg-card overflow-hidden flex flex-col">
            <div className="px-5 py-4 border-b bg-muted/30 flex items-center justify-between">
              <h3 className="font-semibold flex items-center gap-2">
                <History className="h-4 w-4 text-sky-500" /> Activity Log
              </h3>
              {history.length > 0 && (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={handleClearHistory}
                  className="gap-1.5 text-muted-foreground hover:text-foreground h-7"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Clear
                </Button>
              )}
            </div>
            <div className="flex-1 max-h-[480px] overflow-y-auto">
              {history.length === 0 ? (
                <div className="p-8 text-center text-sm text-muted-foreground">
                  <Eye className="h-8 w-8 mx-auto mb-2 opacity-40" />
                  No messages sent yet. Click <Send className="h-3 w-3 inline-block" /> on any channel above for a test, or send a card from the dashboard.
                </div>
              ) : (
                <ul className="divide-y">
                  {history.map((entry) => (
                    <HistoryRow key={entry.id} entry={entry} />
                  ))}
                </ul>
              )}
            </div>
          </div>
        </div>

        {/* ── Quick links ──────────────────────────────────────────── */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <Link
            href="/"
            className="rounded-lg border bg-card p-4 hover:border-primary/40 hover:shadow-md transition-all flex items-center gap-3 group"
          >
            <div className="h-10 w-10 rounded-lg bg-primary/10 flex items-center justify-center shrink-0">
              <Newspaper className="h-5 w-5 text-primary" />
            </div>
            <div className="flex-1 min-w-0">
              <p className="font-medium text-sm">News Dashboard</p>
              <p className="text-xs text-muted-foreground">Browse and publish articles</p>
            </div>
            <ArrowLeft className="h-4 w-4 text-muted-foreground rotate-180 group-hover:translate-x-1 transition-transform" />
          </Link>
          <Link
            href="/twitter"
            className="rounded-lg border bg-card p-4 hover:border-sky-400/40 hover:shadow-md transition-all flex items-center gap-3 group"
          >
            <div className="h-10 w-10 rounded-lg bg-sky-500/10 flex items-center justify-center shrink-0">
              <MessageCircle className="h-5 w-5 text-sky-500" />
            </div>
            <div className="flex-1 min-w-0">
              <p className="font-medium text-sm">Twitter / X Feed</p>
              <p className="text-xs text-muted-foreground">Browse and publish tweets</p>
            </div>
            <ArrowLeft className="h-4 w-4 text-muted-foreground rotate-180 group-hover:translate-x-1 transition-transform" />
          </Link>
        </div>

        {/* Footer note */}
        <div className="rounded-lg border bg-muted/20 p-4 text-xs text-muted-foreground">
          <div className="flex items-start gap-2">
            <Globe className="h-4 w-4 mt-0.5 shrink-0" />
            <p className="leading-relaxed">
              Your bot token and channel list are stored only in this browser&apos;s local storage. They are never logged or persisted on the server. The dashboard backend forwards each message directly to{" "}
              <code className="bg-muted px-1 rounded font-mono text-[11px]">api.telegram.org</code>{" "}
              using your token, then immediately forgets it. Use the{" "}
              <strong>Trash</strong> button to remove a channel anytime.
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}

// ─────────────────────────────────────────────────────────────────────
// Subcomponents
// ─────────────────────────────────────────────────────────────────────

function StatCard({
  icon,
  label,
  value,
  tone,
}: {
  icon: React.ReactNode;
  label: string;
  value: number;
  tone: "green" | "red" | "muted";
}) {
  const colors = {
    green: "text-green-600 dark:text-green-400 bg-green-500/10 border-green-500/20",
    red: "text-red-600 dark:text-red-400 bg-red-500/10 border-red-500/20",
    muted: "text-muted-foreground bg-muted/40 border-border",
  };
  return (
    <div className={`rounded-lg border p-4 ${colors[tone]}`}>
      <div className="flex items-center gap-2">
        {icon}
        <p className="text-xs font-medium uppercase tracking-wider">{label}</p>
      </div>
      <p className="text-2xl font-bold mt-1.5">{value.toLocaleString()}</p>
    </div>
  );
}

function HistoryRow({ entry }: { entry: TelegramHistoryEntry }) {
  const isError = entry.status === "failed";
  const date = new Date(entry.timestamp);
  const timeAgo = formatDistanceToNow(date, { addSuffix: true });

  const KindIcon =
    entry.kind === "tweet"
      ? MessageCircle
      : entry.kind === "test"
      ? Sparkles
      : entry.kind === "batch"
      ? Send
      : Newspaper;

  return (
    <li className="px-4 sm:px-5 py-3 hover:bg-muted/30 transition-colors">
      <div className="flex items-start gap-3">
        <div
          className={`h-7 w-7 rounded-md flex items-center justify-center shrink-0 ${
            isError ? "bg-red-500/10 text-red-500" : "bg-green-500/10 text-green-500"
          }`}
        >
          {isError ? <XCircle className="h-3.5 w-3.5" /> : <KindIcon className="h-3.5 w-3.5" />}
        </div>
        <div className="flex-1 min-w-0">
          <p className="text-sm font-medium leading-snug line-clamp-2 break-words">{entry.title}</p>
          <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5 mt-1 text-[11px] text-muted-foreground">
            {entry.source && <span className="truncate max-w-[160px]">{entry.source}</span>}
            <span title={date.toLocaleString()}>{timeAgo}</span>
            {entry.chatId && <span className="font-mono">{entry.chatId}</span>}
            {entry.detail && (
              <span className={isError ? "text-red-500" : ""}>· {entry.detail}</span>
            )}
          </div>
        </div>
        {entry.url && (
          <a
            href={entry.url}
            target="_blank"
            rel="noopener noreferrer"
            className="text-muted-foreground hover:text-primary shrink-0 mt-0.5"
            title="Open original"
          >
            <ExternalLink className="h-3.5 w-3.5" />
          </a>
        )}
      </div>
    </li>
  );
}

