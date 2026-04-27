/**
 * Lightweight localStorage-backed history of Telegram publish events.
 * Used by the /telegram page activity log.
 */

export interface TelegramHistoryEntry {
  id: string;
  timestamp: number;
  kind: "article" | "tweet" | "test" | "batch";
  status: "sent" | "failed";
  /** Truncated title or text preview shown in the activity list */
  title: string;
  /** Optional source name (e.g. "Reuters", "@elonmusk") */
  source?: string;
  /** Optional original article/tweet URL for click-through */
  url?: string;
  /** Telegram chat where it was sent */
  chatId?: string;
  /** Returned messageId on success, error string on failure */
  detail?: string;
}

const STORAGE_KEY = "telegram_history";
const MAX_ENTRIES = 100;

function isClient(): boolean {
  return typeof window !== "undefined" && typeof window.localStorage !== "undefined";
}

export function loadTelegramHistory(): TelegramHistoryEntry[] {
  if (!isClient()) return [];
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed as TelegramHistoryEntry[];
  } catch {
    return [];
  }
}

export function saveTelegramHistory(entries: TelegramHistoryEntry[]): void {
  if (!isClient()) return;
  try {
    const trimmed = entries.slice(0, MAX_ENTRIES);
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(trimmed));
  } catch {
    // Quota exceeded — drop oldest half and retry
    try {
      const trimmed = entries.slice(0, Math.floor(MAX_ENTRIES / 2));
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(trimmed));
    } catch {
      // Give up silently — history is best-effort
    }
  }
}

export function appendTelegramHistory(entry: Omit<TelegramHistoryEntry, "id" | "timestamp">): TelegramHistoryEntry {
  const full: TelegramHistoryEntry = {
    ...entry,
    id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
    timestamp: Date.now(),
  };
  const list = loadTelegramHistory();
  saveTelegramHistory([full, ...list]);
  // Notify any listeners (e.g. /telegram page) that history changed
  if (isClient()) {
    try {
      window.dispatchEvent(new CustomEvent("telegram-history-updated"));
    } catch {
      // ignore
    }
  }
  return full;
}

export function clearTelegramHistory(): void {
  if (!isClient()) return;
  try {
    window.localStorage.removeItem(STORAGE_KEY);
    window.dispatchEvent(new CustomEvent("telegram-history-updated"));
  } catch {
    // ignore
  }
}
