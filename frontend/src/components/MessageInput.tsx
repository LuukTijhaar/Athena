"use client";

import { useEffect, useRef, useState } from "react";
import type { Message } from "@/types/chat";
import s from "./MessageInput.module.css";

interface Props {
  onSend: (text: string) => void;
  onAttach: (file: File) => void;
  attachment: string | null;
  onRemoveAttachment: () => void;
  replyingTo: Message | null;
  onCancelReply: () => void;
  disabled: boolean;
  prefill?: string | null;
  onPrefillConsumed?: () => void;
}

const SendIcon = () => (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
    <line x1="22" y1="2" x2="11" y2="13" />
    <polygon points="22 2 15 22 11 13 2 9 22 2" />
  </svg>
);

const ClipIcon = () => (
  <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M21.44 11.05l-9.19 9.19a6 6 0 01-8.49-8.49l9.19-9.19a4 4 0 015.66 5.66l-9.2 9.19a2 2 0 01-2.83-2.83l8.49-8.48" />
  </svg>
);

export default function MessageInput({
  onSend, onAttach, attachment, onRemoveAttachment,
  replyingTo, onCancelReply, disabled, prefill, onPrefillConsumed,
}: Props) {
  const [value, setValue] = useState("");
  const fileRef = useRef<HTMLInputElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    if (replyingTo) textareaRef.current?.focus();
  }, [replyingTo]);

  useEffect(() => {
    if (prefill) {
      setValue(prefill);
      onPrefillConsumed?.();
      setTimeout(() => textareaRef.current?.focus(), 0);
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [prefill]);

  const submit = () => {
    const trimmed = value.trim();
    if (!trimmed || disabled) return;
    onSend(trimmed);
    setValue("");
  };

  const onFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) onAttach(file);
    e.target.value = "";
  };

  const handlePaste = (e: React.ClipboardEvent<HTMLTextAreaElement>) => {
    const imageItem = Array.from(e.clipboardData.items).find((item) =>
      item.type.startsWith("image/"),
    );
    if (imageItem) {
      const blob = imageItem.getAsFile();
      if (blob) {
        e.preventDefault();
        const ext = imageItem.type.split("/")[1] ?? "png";
        onAttach(new File([blob], `screenshot.${ext}`, { type: imageItem.type }));
      }
    }
  };

  const replyLabel = replyingTo?.role === "user" ? "Jij" : "baind AI";
  const replyPreview = replyingTo ? (replyingTo.content.length > 100 ? replyingTo.content.slice(0, 100) + "…" : replyingTo.content) : "";

  return (
    <div className={s.wrapper}>
      {/* Reply preview */}
      {replyingTo && (
        <div className={s.replyPreview}>
          <div className={s.replyPreviewInner}>
            <span className={s.replyIcon}>↩</span>
            <div className={s.replyPreviewContent}>
              <span className={s.replyPreviewLabel}>{replyLabel}</span>
              <span className={s.replyPreviewText}>{replyPreview}</span>
            </div>
          </div>
          <button className={s.replyCancel} onClick={onCancelReply} title="Annuleer">✕</button>
        </div>
      )}

      {/* Attachment chip */}
      {attachment && (
        <div className={s.attachmentChip}>
          <span className={s.attachmentIcon}>📄</span>
          <span className={s.attachmentName}>{attachment}</span>
          <button className={s.removeAttachment} onClick={onRemoveAttachment} title="Verwijderen">×</button>
        </div>
      )}

      <div className={s.bar}>
        <button
          className={s.clipButton}
          onClick={() => fileRef.current?.click()}
          disabled={disabled}
          title="Bijlage toevoegen"
          type="button"
        >
          <ClipIcon />
        </button>
        <input
          ref={fileRef}
          type="file"
          className={s.hiddenInput}
          accept=".txt,.md,.pdf,.xlsx,.csv,image/jpeg,image/png,image/gif,image/webp"
          onChange={onFileChange}
        />
        <textarea
          ref={textareaRef}
          className={s.textarea}
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onPaste={handlePaste}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              submit();
            }
            if (e.key === "Escape" && replyingTo) onCancelReply();
          }}
          placeholder={replyingTo ? "Typ je reactie…" : "Stel een vraag… (Shift+Enter voor nieuwe regel)"}
          rows={1}
          disabled={disabled}
        />
        <button className={s.button} onClick={submit} disabled={disabled || !value.trim()}>
          <SendIcon />
        </button>
      </div>
    </div>
  );
}
