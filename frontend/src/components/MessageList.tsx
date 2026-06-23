"use client";

import { useEffect, useRef, useState } from "react";
import type { AgentStep, GeneratedFile, Message, Source } from "@/types/chat";
import MarkdownContent from "./MarkdownContent";
import s from "./MessageList.module.css";

function truncate(text: string, max = 120) {
  return text.length > max ? text.slice(0, max) + "…" : text;
}

function FileDownloads({ files }: { files: GeneratedFile[] }) {
  const download = (file: GeneratedFile) => {
    const bytes = atob(file.data);
    const arr = new Uint8Array(bytes.length);
    for (let i = 0; i < bytes.length; i++) arr[i] = bytes.charCodeAt(i);
    const blob = new Blob([arr], { type: file.mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = file.name;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className={s.fileDownloads}>
      {files.map((file, i) => (
        <button key={i} className={s.fileChip} onClick={() => download(file)} title={`Download ${file.name}`}>
          <span className={s.fileIcon}>{fileIcon(file.name)}</span>
          <span className={s.fileName}>{file.name}</span>
          <span className={s.fileSize}>{formatSize(file.size)}</span>
          <span className={s.downloadArrow}>↓</span>
        </button>
      ))}
    </div>
  );
}

function fileIcon(name: string): string {
  const ext = name.split(".").pop()?.toLowerCase();
  if (ext === "xlsx" || ext === "xls") return "📊";
  if (ext === "docx" || ext === "doc") return "📝";
  if (ext === "pdf") return "📄";
  if (ext === "png" || ext === "jpg" || ext === "jpeg" || ext === "svg") return "🖼️";
  if (ext === "csv") return "📋";
  return "📁";
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function SearchDetails({ queries, sources }: { queries?: string[]; sources?: Source[] }) {
  const [open, setOpen] = useState(false);
  const hasQueries = queries && queries.length > 0;
  const hasSources = sources && sources.length > 0;
  if (!hasQueries && !hasSources) return null;

  const label = hasSources
    ? `${sources!.length} ${sources!.length === 1 ? "bron" : "bronnen"}${hasQueries ? ` · ${queries!.length} zoekopdrachten` : ""}`
    : `${queries!.length} zoekopdrachten`;

  return (
    <div className={s.sources}>
      <button className={s.sourcesToggle} onClick={() => setOpen((v) => !v)}>
        <span>🔍</span>
        {label}
        <span>{open ? "▲" : "▼"}</span>
      </button>
      {open && (
        <div className={s.sourcesList}>
          {hasQueries && (
            <div className={s.queriesBlock}>
              <div className={s.queriesLabel}>Zoekopdrachten</div>
              {queries!.map((q, i) => (
                <div key={i} className={s.queryItem}>
                  <span className={s.queryNum}>{i + 1}</span>
                  {q}
                </div>
              ))}
            </div>
          )}
          {hasSources && (
            <>
              {hasQueries && <div className={s.sectionDivider}>Resultaten</div>}
              {sources!.map((src, i) => (
                <div key={i} className={s.sourceItem}>
                  <div className={s.sourceItemHeader}>
                    <a href={src.url} target="_blank" rel="noopener noreferrer" className={s.sourceTitle}>
                      {src.title || src.url}
                    </a>
                    {src.score !== undefined && (
                      <span className={s.sourceScore}>{(src.score * 100).toFixed(0)}%</span>
                    )}
                  </div>
                  {src.content && (
                    <p className={s.sourceSnippet}>{src.content.slice(0, 200)}{src.content.length > 200 ? "…" : ""}</p>
                  )}
                </div>
              ))}
            </>
          )}
        </div>
      )}
    </div>
  );
}

function toolLabel(tool: string): string {
  if (tool === "search_kennisbank") return "Kennisbank";
  if (tool === "web_search") return "Web";
  if (tool === "run_python") return "Python";
  return tool;
}

function toolIcon(tool: string): string {
  if (tool === "search_kennisbank") return "🔍";
  if (tool === "web_search") return "🌐";
  if (tool === "run_python") return "🐍";
  return "🔧";
}

function AgentSteps({ steps }: { steps: AgentStep[] }) {
  const [openIdx, setOpenIdx] = useState<number | null>(null);

  return (
    <div className={s.agentSteps}>
      {steps.map((step, i) => {
        const query = typeof step.args.query === "string" ? step.args.query : "";
        const summary = query ? `"${query.slice(0, 55)}${query.length > 55 ? "…" : ""}"` : "";
        const isDone = !!step.preview;
        return (
          <div key={i} className={s.agentStep}>
            <button
              className={s.agentStepHeader}
              onClick={() => setOpenIdx(openIdx === i ? null : i)}
              disabled={!isDone}
            >
              <span className={s.agentStepIcon}>{toolIcon(step.tool)}</span>
              <span className={s.agentStepLabel}>{toolLabel(step.tool)}</span>
              {summary && <span className={s.agentStepArgs}>{summary}</span>}
              <span className={s.agentStepStatus}>
                {isDone ? (openIdx === i ? "▲" : "▼") : <span className={s.agentSpinner}>⟳</span>}
              </span>
            </button>
            {openIdx === i && isDone && (
              <pre className={s.agentStepPreview}>{step.preview}</pre>
            )}
          </div>
        );
      })}
    </div>
  );
}

function parseOptions(content: string): { text: string; options: string[] } {
  const match = content.match(/\[\[([^\]]+)\]\]/);
  if (!match) return { text: content, options: [] };
  const options = match[1].split("|").map((o) => o.trim()).filter(Boolean);
  const text = content.replace(/\[\[([^\]]+)\]\]/, "").trimEnd();
  return { text, options };
}

interface Props {
  messages: Message[];
  loading: boolean;
  loadingStatus?: string | null;
  onReply: (msg: Message) => void;
  onEdit: (index: number) => void;
  onRegenerate: (index: number) => void;
  onOptionClick: (option: string) => void;
  onFeedback?: (messageId: string, rating: 1 | -1) => void;
}

function MessageActions({
  msg, index, onReply, onEdit, onRegenerate,
}: {
  msg: Message;
  index: number;
  onReply: (m: Message) => void;
  onEdit: (i: number) => void;
  onRegenerate: (i: number) => void;
}) {
  const [copied, setCopied] = useState(false);
  const isUser = msg.role === "user";

  const copy = () => {
    navigator.clipboard.writeText(msg.content).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    });
  };

  return (
    <div className={s.actions}>
      {isUser ? (
        <button className={s.actionBtn} onClick={() => onEdit(index)} title="Bericht bewerken">
          ✎ Bewerk
        </button>
      ) : (
        <button className={s.actionBtn} onClick={() => onRegenerate(index)} title="Antwoord opnieuw genereren">
          ↻ Regenereer
        </button>
      )}
      <button className={s.actionBtn} onClick={() => onReply(msg)} title="Reageer op dit bericht">
        ↩ Reageer
      </button>
      <button className={s.actionBtn} onClick={copy} title="Kopieer bericht">
        {copied ? "✓ Gekopieerd" : "⎘ Kopieer"}
      </button>
    </div>
  );
}

export default function MessageList({ messages, loading, loadingStatus, onReply, onEdit, onRegenerate, onOptionClick, onFeedback }: Props) {
  const listRef = useRef<HTMLDivElement>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const autoScrollRef = useRef(true);
  const [activeIdx, setActiveIdx] = useState<number | null>(null);

  const handleScroll = () => {
    const el = listRef.current;
    if (!el) return;
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    autoScrollRef.current = distanceFromBottom < 120;
  };

  useEffect(() => {
    if (autoScrollRef.current) {
      bottomRef.current?.scrollIntoView({ behavior: loading ? "auto" : "smooth" });
    }
  }, [messages, loading]);

  if (messages.length === 0 && !loading) {
    return (
      <div className={s.list} ref={listRef} onScroll={handleScroll}>
        <div className={s.empty}>
          <span className={s.emptyTitle}>baind AI</span>
          <span>Stel een vraag of zoek in de kennisbank.</span>
        </div>
      </div>
    );
  }

  return (
    <div className={s.list} ref={listRef} onScroll={handleScroll}>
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
        const isLast = i === messages.length - 1;
        const { text: displayContent, options } = !isUser
          ? parseOptions(msg.content)
          : { text: msg.content, options: [] };
        const showOptions = options.length > 0 && isLast && !loading;

        return (
          <div key={i} className={`${s.row} ${isUser ? s.rowUser : s.rowAssistant}`}>
            <div
              className={`${s.msgWrapper} ${activeIdx === i ? s.msgWrapperActive : ""}`}
              onClick={() => setActiveIdx((prev) => (prev === i ? null : i))}
            >
              <div className={`${s.bubble} ${isUser ? s.bubbleUser : s.bubbleAssistant}`}>
                {msg.replyTo && (
                  <div className={`${s.replyQuote} ${isUser ? s.replyQuoteUser : s.replyQuoteAssistant}`}>
                    <span className={s.replyQuoteLabel}>
                      {msg.replyTo.role === "user" ? "Jij" : "baind AI"}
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
                  ? <span className={s.userText}>{displayContent}</span>
                  : <MarkdownContent content={displayContent} />
                }
              </div>

              {showOptions && (
                <div className={s.optionButtons}>
                  {options.map((opt, oi) => (
                    <button key={oi} className={s.optionBtn} onClick={() => onOptionClick(opt)}>
                      {opt}
                    </button>
                  ))}
                </div>
              )}

              {!isUser && msg.agentSteps && msg.agentSteps.length > 0 && (
                <AgentSteps steps={msg.agentSteps} />
              )}

              {!isUser && msg.files && msg.files.length > 0 && (
                <FileDownloads files={msg.files} />
              )}
              {!isUser && (msg.sources?.length || msg.searchQueries?.length) ? (
                <SearchDetails queries={msg.searchQueries} sources={msg.sources} />
              ) : null}

              {!isUser && onFeedback && msg.messageId && (
                <div className={s.feedbackRow}>
                  <button
                    className={`${s.feedbackBtn} ${msg.feedback === 1 ? s.feedbackActive : ""}`}
                    onClick={() => onFeedback(msg.messageId!, 1)}
                    title="Goed antwoord"
                  >
                    👍
                  </button>
                  <button
                    className={`${s.feedbackBtn} ${msg.feedback === -1 ? s.feedbackBad : ""}`}
                    onClick={() => onFeedback(msg.messageId!, -1)}
                    title="Slecht antwoord"
                  >
                    👎
                  </button>
                </div>
              )}
              <MessageActions msg={msg} index={i} onReply={onReply} onEdit={onEdit} onRegenerate={onRegenerate} />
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
