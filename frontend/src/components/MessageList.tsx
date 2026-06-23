"use client";

import { useEffect, useRef, useState } from "react";
import type { Message, Source } from "@/types/chat";
import MarkdownContent from "./MarkdownContent";
import s from "./MessageList.module.css";

function truncate(text: string, max = 120) {
  return text.length > max ? text.slice(0, max) + "…" : text;
}

function SourcesList({ sources }: { sources: Source[] }) {
  const [open, setOpen] = useState(false);
  return (
    <div className={s.sources}>
      <button className={s.sourcesToggle} onClick={() => setOpen((v) => !v)}>
        <span>🔗</span>
        {sources.length} {sources.length === 1 ? "bron" : "bronnen"}
        <span>{open ? "▲" : "▼"}</span>
      </button>
      {open && (
        <div className={s.sourcesList}>
          {sources.map((src, i) => (
            <div key={i} className={s.sourceItem}>
              <a href={src.url} target="_blank" rel="noopener noreferrer" className={s.sourceTitle}>
                {src.title || src.url}
              </a>
              {src.content && (
                <p className={s.sourceSnippet}>{src.content.slice(0, 180)}{src.content.length > 180 ? "…" : ""}</p>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

interface Props {
  messages: Message[];
  loading: boolean;
  loadingStatus?: string | null;
  onReply: (msg: Message) => void;
}

function MessageActions({ msg, onReply }: { msg: Message; onReply: (m: Message) => void }) {
  const [copied, setCopied] = useState(false);

  const copy = () => {
    navigator.clipboard.writeText(msg.content).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    });
  };

  return (
    <div className={s.actions}>
      <button className={s.actionBtn} onClick={() => onReply(msg)} title="Reageer op dit bericht">
        ↩ Reageer
      </button>
      <button className={s.actionBtn} onClick={copy} title="Kopieer bericht">
        {copied ? "✓ Gekopieerd" : "⎘ Kopieer"}
      </button>
    </div>
  );
}

export default function MessageList({ messages, loading, loadingStatus, onReply }: Props) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  if (messages.length === 0 && !loading) {
    return (
      <div className={s.list}>
        <div className={s.empty}>
          <span className={s.emptyTitle}>bind AI</span>
          <span>Stel een vraag of zoek in de kennisbank.</span>
        </div>
      </div>
    );
  }

  return (
    <div className={s.list}>
      {messages.map((msg, i) => {
        if (msg.role === "image") {
          return (
            <div key={i} className={`${s.row} ${s.rowAssistant}`}>
              <div className={s.imageCard}>
                {msg.imageUrl
                  ? <img src={msg.imageUrl} alt={msg.content} className={s.generatedImage} />
                  : <div className={s.imagePlaceholder}>🖼️ Afbeelding niet meer beschikbaar</div>
                }
                <div className={s.imageCaption}>{msg.content}</div>
              </div>
            </div>
          );
        }

        const isUser = msg.role === "user";

        return (
          <div key={i} className={`${s.row} ${isUser ? s.rowUser : s.rowAssistant}`}>
            <div className={s.msgWrapper}>
              <div className={`${s.bubble} ${isUser ? s.bubbleUser : s.bubbleAssistant}`}>
                {msg.replyTo && (
                  <div className={`${s.replyQuote} ${isUser ? s.replyQuoteUser : s.replyQuoteAssistant}`}>
                    <span className={s.replyQuoteLabel}>
                      {msg.replyTo.role === "user" ? "Jij" : "bind AI"}
                    </span>
                    <span className={s.replyQuoteText}>{truncate(msg.replyTo.content)}</span>
                  </div>
                )}

                {msg.attachmentName && (
                  <div className={s.attachmentChip}>
                    <span>{msg.attachmentName.match(/\.(jpe?g|png|gif|webp)$/i) ? "🖼️" : "📄"}</span>
                    {msg.attachmentName}
                  </div>
                )}

                {isUser
                  ? <span className={s.userText}>{msg.content}</span>
                  : <MarkdownContent content={msg.content} />
                }
              </div>

              {!isUser && msg.sources && msg.sources.length > 0 && (
                <SourcesList sources={msg.sources} />
              )}

              <MessageActions msg={msg} onReply={onReply} />
            </div>
          </div>
        );
      })}

      {loading && (
        <div className={s.rowAssistant} style={{ display: "flex" }}>
          {loadingStatus ? (
            <div className={s.statusIndicator}>
              <span className={s.statusPulse} />
              {loadingStatus}
            </div>
          ) : (
            <div className={s.typing}>
              <span className={s.dot} />
              <span className={s.dot} />
              <span className={s.dot} />
            </div>
          )}
        </div>
      )}
      <div ref={bottomRef} />
    </div>
  );
}
