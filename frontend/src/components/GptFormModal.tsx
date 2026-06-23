"use client";

import { useState } from "react";
import type { Gpt } from "@/types/chat";
import s from "./GptFormModal.module.css";

const COLORS = ["#2563eb", "#16a34a", "#ea580c", "#9333ea", "#dc2626", "#0891b2", "#db2777", "#ca8a04"];
const MODELS = [
  { id: "gpt-4o", label: "GPT-4o" },
  { id: "claude-sonnet-4-6", label: "Claude Sonnet" },
  { id: "claude-opus-4-7", label: "Claude Opus" },
  { id: "gemini/gemini-2.0-flash", label: "Gemini 2.0 Flash" },
];

interface Props {
  initial?: Gpt;
  userEmail: string;
  onSave: (data: Omit<Gpt, "id" | "creator_email" | "created_at">) => Promise<void>;
  onClose: () => void;
}

export default function GptFormModal({ initial, userEmail, onSave, onClose }: Props) {
  const [name, setName] = useState(initial?.name ?? "");
  const [description, setDescription] = useState(initial?.description ?? "");
  const [instructions, setInstructions] = useState(initial?.instructions ?? "");
  const [model, setModel] = useState(initial?.model ?? "gpt-4o");
  const [color, setColor] = useState(initial?.color ?? COLORS[0]);
  const [isShared, setIsShared] = useState(initial?.is_shared ?? true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim() || !instructions.trim()) {
      setError("Naam en instructies zijn verplicht");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await onSave({ name, description: description || null, instructions, model, color, is_shared: isShared });
      onClose();
    } catch {
      setError("Opslaan mislukt");
      setSaving(false);
    }
  };

  return (
    <div className={s.overlay} onClick={onClose}>
      <div className={s.modal} onClick={(e) => e.stopPropagation()}>
        <div className={s.modalHeader}>
          <div className={s.modalTitle}>{initial ? "GPT bewerken" : "Nieuwe GPT"}</div>
          <button className={s.close} onClick={onClose}>✕</button>
        </div>

        <form className={s.form} onSubmit={handleSubmit}>
          <div className={s.row}>
            {/* Color + avatar preview */}
            <div className={s.avatarCol}>
              <div className={s.avatar} style={{ background: color }}>
                {name.trim() ? name.trim()[0].toUpperCase() : "?"}
              </div>
              <div className={s.colorPicker}>
                {COLORS.map((c) => (
                  <button
                    key={c} type="button"
                    className={`${s.colorDot} ${color === c ? s.colorDotActive : ""}`}
                    style={{ background: c }}
                    onClick={() => setColor(c)}
                  />
                ))}
              </div>
            </div>

            <div className={s.mainCol}>
              <label className={s.label}>Naam *</label>
              <input className={s.input} value={name} onChange={(e) => setName(e.target.value)} placeholder="Naam van de GPT" required />

              <label className={s.label}>Omschrijving</label>
              <input className={s.input} value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Korte omschrijving (optioneel)" />

              <label className={s.label}>Model</label>
              <select className={s.select} value={model} onChange={(e) => setModel(e.target.value)}>
                {MODELS.map((m) => <option key={m.id} value={m.id}>{m.label}</option>)}
              </select>
            </div>
          </div>

          <label className={s.label}>Instructies *</label>
          <textarea
            className={s.textarea}
            value={instructions}
            onChange={(e) => setInstructions(e.target.value)}
            placeholder="Jij bent een assistent die… Jouw taak is… Je antwoordt altijd in…"
            rows={8}
            required
          />

          <label className={s.checkboxRow}>
            <input type="checkbox" checked={isShared} onChange={(e) => setIsShared(e.target.checked)} />
            Zichtbaar voor alle collega's
          </label>

          {error && <div className={s.error}>{error}</div>}

          <div className={s.actions}>
            <button type="button" className={s.cancelBtn} onClick={onClose}>Annuleer</button>
            <button type="submit" className={s.saveBtn} disabled={saving}>
              {saving ? "Opslaan…" : initial ? "Bijwerken" : "Aanmaken"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
