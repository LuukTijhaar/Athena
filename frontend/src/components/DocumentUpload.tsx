"use client";

import { useRef, useState } from "react";
import { uploadDocument } from "@/lib/api";
import s from "./DocumentUpload.module.css";

interface Props {
  getToken: () => Promise<string>;
}

type Status =
  | { type: "idle" }
  | { type: "uploading"; name: string }
  | { type: "success"; name: string; chunks: number }
  | { type: "error"; message: string };

export default function DocumentUpload({ getToken }: Props) {
  const [status, setStatus] = useState<Status>({ type: "idle" });
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const handleFile = async (file: File) => {
    setStatus({ type: "uploading", name: file.name });
    try {
      const token = await getToken();
      const result = await uploadDocument(token, file);
      setStatus({ type: "success", name: result.source, chunks: result.chunks_indexed });
      setTimeout(() => setStatus({ type: "idle" }), 4000);
    } catch (err) {
      setStatus({
        type: "error",
        message: err instanceof Error ? err.message : "Upload mislukt",
      });
      setTimeout(() => setStatus({ type: "idle" }), 5000);
    }
  };

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragging(false);
    const file = e.dataTransfer.files[0];
    if (file) handleFile(file);
  };

  const onPick = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) handleFile(file);
    e.target.value = "";
  };

  return (
    <div className={s.panel}>
      <div className={s.panelLabel}>Kennisbank</div>

      <button
        className={`${s.dropzone} ${dragging ? s.dropzoneActive : ""}`}
        onClick={() => inputRef.current?.click()}
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        disabled={status.type === "uploading"}
      >
        <span className={s.dropzoneIcon}>↑</span>
        Upload document
        <br />
        <span style={{ fontSize: "0.72rem", opacity: 0.7 }}>txt · md · pdf, max 10 MB</span>
      </button>

      <input
        ref={inputRef}
        type="file"
        className={s.hiddenInput}
        accept=".txt,.md,.pdf"
        onChange={onPick}
      />

      {status.type === "uploading" && (
        <div className={s.uploading}>
          <span className={s.spinner} />
          {status.name} wordt verwerkt…
        </div>
      )}

      {status.type === "success" && (
        <div className={s.success}>
          ✓ {status.name} — {status.chunks} fragmenten toegevoegd
        </div>
      )}

      {status.type === "error" && (
        <div className={s.error}>✕ {status.message}</div>
      )}
    </div>
  );
}
