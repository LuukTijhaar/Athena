"use client";

import { useRef, useState } from "react";
import type { Gpt, ReportPlaceholder } from "@/types/chat";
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
  const [isAgent, setIsAgent] = useState(initial?.is_agent ?? false);
  const [placeholders, setPlaceholders] = useState<ReportPlaceholder[]>(
    initial?.report_placeholders ?? []
  );
  const [templateB64, setTemplateB64] = useState<string | null>(initial?.report_template ?? null);
  const [templateName, setTemplateName] = useState<string>(initial?.report_template_name ?? "");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const templateInputRef = useRef<HTMLInputElement>(null);

  const handleTemplateUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      const b64 = (reader.result as string).split(",")[1];
      setTemplateB64(b64);
      setTemplateName(file.name);
    };
    reader.readAsDataURL(file);
    e.target.value = "";
  };

  const addPlaceholder = () =>
    setPlaceholders((prev) => [...prev, { key: "", label: "" }]);

  const updatePlaceholder = (i: number, field: keyof ReportPlaceholder, value: string) =>
    setPlaceholders((prev) => prev.map((p, idx) => idx === i ? { ...p, [field]: value } : p));

  const removePlaceholder = (i: number) =>
    setPlaceholders((prev) => prev.filter((_, idx) => idx !== i));

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim() || !instructions.trim()) {
      setError("Naam en instructies zijn verplicht");
      return;
    }
    const invalidPlaceholder = placeholders.find((p) => !p.key.trim() || !p.label.trim());
    if (invalidPlaceholder) {
      setError("Vul alle veldnamen en labels in voor de rapporttemplate");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await onSave({
        name,
        description: description || null,
        instructions,
        model,
        color,
        is_shared: isShared,
        is_agent: isAgent,
        report_placeholders: placeholders,
        report_template: templateB64,
        report_template_name: templateName || null,
      });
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

          <label className={s.checkboxRow}>
            <input type="checkbox" checked={isAgent} onChange={(e) => setIsAgent(e.target.checked)} />
            Agent-modus — kan zelfstandig kennisbank, web en Python aanroepen
          </label>

          {/* ── Rapporttemplate ── */}
          <div className={s.templateSection}>
            <div className={s.templateHeader}>
              <span className={s.templateTitle}>Rapporttemplate</span>
              <span className={s.templateHint}>
                Upload een .docx met <code>{"{{veldnaam}}"}</code> als plaatshouder
              </span>
            </div>

            <div className={s.templateUpload}>
              {templateB64 ? (
                <div className={s.templateFile}>
                  <span className={s.templateFileIcon}>📄</span>
                  <span className={s.templateFileName}>{templateName}</span>
                  <button
                    type="button"
                    className={s.templateRemove}
                    onClick={() => { setTemplateB64(null); setTemplateName(""); }}
                  >
                    ✕
                  </button>
                </div>
              ) : (
                <button
                  type="button"
                  className={s.uploadBtn}
                  onClick={() => templateInputRef.current?.click()}
                >
                  + Template uploaden
                </button>
              )}
              <input
                ref={templateInputRef}
                type="file"
                accept=".docx"
                style={{ display: "none" }}
                onChange={handleTemplateUpload}
              />
            </div>

            {templateB64 && (
              <>
                <div className={s.placeholderHeader}>
                  <span className={s.label} style={{ margin: 0 }}>Rapportvelden</span>
                  <button type="button" className={s.addPlaceholderBtn} onClick={addPlaceholder}>
                    + Veld
                  </button>
                </div>
                {placeholders.length === 0 && (
                  <div className={s.placeholderEmpty}>
                    Voeg velden toe die overeenkomen met de plaatshouders in je template
                  </div>
                )}
                {placeholders.map((p, i) => (
                  <div key={i} className={s.placeholderRow}>
                    <code className={s.placeholderBrace}>{"{{"}  </code>
                    <input
                      className={s.placeholderKey}
                      value={p.key}
                      onChange={(e) => updatePlaceholder(i, "key", e.target.value.replace(/\s/g, "_"))}
                      placeholder="veldnaam"
                    />
                    <code className={s.placeholderBrace}>{"}}"}</code>
                    <input
                      className={s.placeholderLabel}
                      value={p.label}
                      onChange={(e) => updatePlaceholder(i, "label", e.target.value)}
                      placeholder="Label (bijv. Conclusie)"
                    />
                    <button type="button" className={s.removePlaceholderBtn} onClick={() => removePlaceholder(i)}>✕</button>
                  </div>
                ))}
              </>
            )}
          </div>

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
