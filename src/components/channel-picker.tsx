"use client";

import { useState, useRef, useEffect } from "react";
import Link from "next/link";
import { TelegramChannel } from "@/lib/settings";
import { Check, Hash, Loader2, Send, Star, Settings2, ExternalLink } from "lucide-react";

interface ChannelPickerProps {
  /** Channels available for selection */
  channels: TelegramChannel[];
  /** Default channel id — pre-selected when popover opens */
  defaultChannelId: string;
  /** Trigger button (the ✉️ icon for cards). The popover opens beneath it. */
  trigger: React.ReactNode;
  /** Called with chosen channel ids. May be empty (user cancelled). */
  onSend: (channelIds: string[]) => Promise<void> | void;
  /** Optional title — shown at the top of the popover */
  title?: string;
  /** Disable the trigger entirely */
  disabled?: boolean;
  /** External "loading" override (e.g. while parent is sending) */
  isSending?: boolean;
  /** Show in a compact mode (single send context) */
  compact?: boolean;
  /** Always show the popover even when only 1 channel exists (used for bulk publish confirmation). */
  alwaysShowPicker?: boolean;
}

/**
 * Popover that lets users pick one or more channels to send to.
 * - If only 1 channel is configured, clicking the trigger sends immediately (no popover).
 * - If 0 channels configured, shows a hint linking to /telegram.
 * - If 2+ channels, shows checkbox list with "Send to all" shortcut.
 */
export function ChannelPicker({
  channels,
  defaultChannelId,
  trigger,
  onSend,
  title = "Send to channels",
  disabled,
  isSending,
  compact = true,
  alwaysShowPicker = false,
}: ChannelPickerProps) {
  const [open, setOpen] = useState(false);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [internalSending, setInternalSending] = useState(false);
  const popoverRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLDivElement>(null);

  const sending = !!isSending || internalSending;

  // Reset selection whenever the popover opens
  useEffect(() => {
    if (open) {
      setSelected(new Set(defaultChannelId ? [defaultChannelId] : []));
    }
  }, [open, defaultChannelId]);

  // Close on outside click or Escape
  useEffect(() => {
    if (!open) return;
    const onClick = (e: MouseEvent) => {
      const t = e.target as Node;
      if (popoverRef.current?.contains(t) || triggerRef.current?.contains(t)) return;
      setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onClick);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onClick);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const handleTriggerClick = async (e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (disabled || sending) return;
    if (channels.length === 0) {
      setOpen(true);
      return;
    }
    if (channels.length === 1 && !alwaysShowPicker) {
      setInternalSending(true);
      try {
        await onSend([channels[0].id]);
      } finally {
        setInternalSending(false);
      }
      return;
    }
    setOpen((v) => !v);
  };

  const toggle = (id: string) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const selectAll = () => {
    setSelected(new Set(channels.map((c) => c.id)));
  };

  const handleConfirm = async () => {
    if (selected.size === 0) return;
    setOpen(false);
    setInternalSending(true);
    try {
      await onSend(Array.from(selected));
    } finally {
      setInternalSending(false);
    }
  };

  return (
    <div className="relative inline-block" onClick={(e) => e.stopPropagation()}>
      <div ref={triggerRef} onClick={handleTriggerClick}>
        {trigger}
      </div>
      {open && (
        <div
          ref={popoverRef}
          className={`absolute right-0 top-full mt-1 z-50 ${compact ? "w-64" : "w-80"} rounded-lg border bg-popover text-popover-foreground shadow-lg overflow-hidden`}
        >
          {/* Header */}
          <div className="px-3 py-2 border-b bg-muted/40 flex items-center justify-between gap-2">
            <p className="text-xs font-semibold flex items-center gap-1.5">
              <Send className="h-3 w-3 text-sky-500" /> {title}
            </p>
            <Link
              href="/telegram"
              className="text-[10px] text-muted-foreground hover:text-primary flex items-center gap-0.5"
              onClick={() => setOpen(false)}
            >
              <Settings2 className="h-3 w-3" /> Manage
            </Link>
          </div>

          {channels.length === 0 ? (
            <div className="p-4 text-center space-y-2">
              <p className="text-xs text-muted-foreground">No channels configured.</p>
              <Link
                href="/telegram"
                className="text-xs text-primary hover:underline inline-flex items-center gap-1"
                onClick={() => setOpen(false)}
              >
                Add a channel <ExternalLink className="h-3 w-3" />
              </Link>
            </div>
          ) : (
            <>
              {/* Channel list */}
              <ul className="max-h-64 overflow-y-auto py-1">
                {channels.map((ch) => {
                  const isSelected = selected.has(ch.id);
                  const isDefault = ch.id === defaultChannelId;
                  return (
                    <li key={ch.id}>
                      <button
                        type="button"
                        onClick={() => toggle(ch.id)}
                        className="w-full flex items-center gap-2 px-3 py-2 hover:bg-muted/60 transition-colors text-left"
                      >
                        <div
                          className={`h-4 w-4 rounded border-2 flex items-center justify-center shrink-0 transition-colors ${
                            isSelected
                              ? "border-sky-500 bg-sky-500"
                              : "border-muted-foreground/30 bg-transparent"
                          }`}
                        >
                          {isSelected && <Check className="h-2.5 w-2.5 text-white" />}
                        </div>
                        <Hash className="h-3 w-3 text-muted-foreground shrink-0" />
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-1">
                            <p className="text-xs font-medium truncate">{ch.label || ch.title || ch.chatId}</p>
                            {isDefault && (
                              <Star className="h-3 w-3 text-amber-500 fill-amber-500 shrink-0" />
                            )}
                          </div>
                          <p className="text-[10px] text-muted-foreground truncate font-mono">
                            {ch.chatId}
                            {ch.memberCount !== undefined && ` · ${ch.memberCount.toLocaleString()} members`}
                          </p>
                        </div>
                        {!ch.verified && (
                          <span className="text-[9px] uppercase text-amber-600 dark:text-amber-400 shrink-0">
                            unverified
                          </span>
                        )}
                      </button>
                    </li>
                  );
                })}
              </ul>

              {/* Footer */}
              <div className="px-3 py-2 border-t bg-muted/30 flex items-center justify-between gap-2">
                <button
                  type="button"
                  onClick={selectAll}
                  className="text-[11px] text-muted-foreground hover:text-foreground"
                >
                  Select all
                </button>
                <button
                  type="button"
                  onClick={handleConfirm}
                  disabled={selected.size === 0 || sending}
                  className="text-xs bg-sky-500 text-white px-3 py-1 rounded font-medium hover:bg-sky-600 disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-1"
                >
                  {sending ? (
                    <>
                      <Loader2 className="h-3 w-3 animate-spin" /> Sending...
                    </>
                  ) : (
                    <>
                      Send <span className="opacity-75">({selected.size})</span>
                    </>
                  )}
                </button>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}
