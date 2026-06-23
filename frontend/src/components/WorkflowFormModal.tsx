"use client";

import { useRef, useState } from "react";
import type { Workflow, WorkflowInputDef, WorkflowPayload, WorkflowStep } from "@/types/chat";
import { extractDocument } from "@/lib/api";
import s from "./WorkflowFormModal.module.css";

const COLORS = ["#2563eb", "#16a34a", "#ea580c", "#9333ea", "#dc2626", "#0891b2", "#db2777"];
const TOOLS = [
  { key: "rag", label: "Kennisbank" },
  { key: "web_search", label: "Web zoeken" },
  { key: "deep_search", label: "Diep zoeken" },
  { key: "code_interpreter", label: "Code" },
] as const;

interface StepDraft extends WorkflowStep {
  loadingFile: boolean;
}

interface Props {
  initial?: Workflow;
  getToken: () => Promise<string>;
  onSave: (body: WorkflowPayload) => Promise<void>;
  onClose: () => void;
}

export default function WorkflowFormModal({ initial, getToken, onSave, onClose }: Props) {
  const [name, setName] = useState(initial?.name ?? "");
  const [description, setDescription] = useState(initial?.description ?? "");
  const [color, setColor] = useState(initial?.color ?? COLORS[0]);
  const [isShared, setIsShared] = useState(initial?.is_shared ?? true);
  const [inputs, setInputs] = useState<WorkflowInputDef[]>(initial?.inputs ?? []);
  const [steps, setSteps] = useState<StepDraft[]>(
    initial?.steps?.map((s) => ({ ...s, loadingFile: false })) ?? []
  );
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const uploadingStepIdx = useRef<number>(-1);

  const addInput = () => {
    setInputs((prev) => [...prev, { key: `in_${Date.now()}`, label: "", type: "text" }]);
  };

  const removeInput = (i: number) => setInputs((prev) => prev.filter((_, idx) => idx !== i));

  const updateInput = (i: number, patch: Partial<WorkflowInputDef>) =>
    setInputs((prev) => prev.map((inp, idx) => (idx === i ? { ...inp, ...patch } : inp)));

  const addStep = () =>
    setSteps((prev) => [...prev, { name: "", system_prompt: "", tools: [], context_files: [], loadingFile: false }]);

  const removeStep = (i: number) => setSteps((prev) => prev.filter((_, idx) => idx !== i));

  const moveStep = (i: number, dir: -1 | 1) => {
    setSteps((prev) => {
      const arr = [...prev];
      const j = i + dir;
      if (j < 0 || j >= arr.length) return arr;
      [arr[i], arr[j]] = [arr[j], arr[i]];
      return arr;
    });
  };

  const updateStep = (i: number, patch: Partial<StepDraft>) =>
    setSteps((prev) => prev.map((st, idx) => (idx === i ? { ...st, ...patch } : st)));

  const toggleTool = (stepIdx: number, tool: string) => {
    setSteps((prev) =>
      prev.map((st, i) =>
        i === stepIdx
          ? { ...st, tools: st.tools.includes(tool) ? st.tools.filter((t) => t !== tool) : [...st.tools, tool] }
          : st
      )
    );
  };

  const triggerFileUpload = (stepIdx: number) => {
    uploadingStepIdx.current = stepIdx;
    fileInputRef.current?.click();
  };

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const idx = uploadingStepIdx.current;
    if (idx < 0) return;
    updateStep(idx, { loadingFile: true });
    try {
      const token = await getToken();
      const result = await extractDocument(token, file);
      setSteps((prev) =>
        prev.map((st, i) =>
          i === idx
            ? { ...st, context_files: [...st.context_files, { filename: result.filename, content: result.text }], loadingFile: false }
            : st
        )
      );
    } catch {
      updateStep(idx, { loadingFile: false });
      setError("Bestand kon niet worden geladen");
    }
    e.target.value = "";
  };

  const removeContextFile = (stepIdx: number, fileIdx: number) => {
    setSteps((prev) =>
      prev.map((st, i) =>
        i === stepIdx ? { ...st, context_files: st.context_files.filter((_, fi) => fi !== fileIdx) } : st
      )
    );
  };

  const handleSave = async () => {
    if (!name.trim()) { setError("Geef een naam op"); return; }
    if (steps.length === 0) { setError("Voeg minimaal één stap toe"); return; }
    setSaving(true);
    setError(null);
    try {
      await onSave({
        name: name.trim(),
        description: description.trim() || undefined,
        color,
        is_shared: isShared,
        inputs,
        steps: steps.map(({ loadingFile: _, ...st }) => st),
      });
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Opslaan mislukt");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className={s.overlay} onClick={(e) => e.target === e.currentTarget && onClose()}>
      <div className={s.modal}>
        <div className={s.header}>
          <span className={s.title}>{initial ? "Workflow bewerken" : "Nieuwe workflow"}</span>
          <button className={s.close} onClick={onClose}>✕</button>
        </div>

        <div className={s.body}>
          {error && <div className={s.error}>{error}</div>}

          {/* Basisinfo */}
          <section className={s.section}>
            <input className={s.nameInput} value={name} onChange={(e) => setName(e.target.value)} placeholder="Naam van de workflow" />
            <input className={s.descInput} value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Omschrijving (optioneel)" />
            <div className={s.row}>
              <div className={s.colorPicker}>
                {COLORS.map((c) => (
                  <button key={c} className={`${s.colorDot} ${color === c ? s.colorDotActive : ""}`} style={{ background: c }} onClick={() => setColor(c)} />
                ))}
              </div>
              <label className={s.toggle}>
                <input type="checkbox" checked={isShared} onChange={(e) => setIsShared(e.target.checked)} />
                <span>Gedeeld met collega's</span>
              </label>
            </div>
          </section>

          {/* Benodigde inputs */}
          <section className={s.section}>
            <div className={s.sectionHeader}>
              <span className={s.sectionTitle}>Benodigde inputs</span>
              <button className={s.addBtn} onClick={addInput}>+ Voeg input toe</button>
            </div>
            {inputs.length === 0 && <p className={s.hint}>Definieer wat de gebruiker moet aanleveren vóór uitvoering.</p>}
            {inputs.map((inp, i) => (
              <div key={inp.key} className={s.inputRow}>
                <input
                  className={s.inputLabel}
                  value={inp.label}
                  onChange={(e) => updateInput(i, { label: e.target.value })}
                  placeholder="Label (bijv. CV, Functieomschrijving)"
                />
                <select className={s.inputType} value={inp.type} onChange={(e) => updateInput(i, { type: e.target.value as "text" | "file" })}>
                  <option value="text">Tekst</option>
                  <option value="file">Bestand</option>
                </select>
                <button className={s.removeBtn} onClick={() => removeInput(i)}>✕</button>
              </div>
            ))}
          </section>

          {/* Stappen */}
          <section className={s.section}>
            <div className={s.sectionHeader}>
              <span className={s.sectionTitle}>Stappen</span>
              <button className={s.addBtn} onClick={addStep}>+ Stap toevoegen</button>
            </div>
            {steps.length === 0 && <p className={s.hint}>Voeg stappen toe die sequentieel worden uitgevoerd.</p>}
            {steps.map((step, i) => (
              <div key={i} className={s.stepCard}>
                <div className={s.stepHeader}>
                  <span className={s.stepNum}>Stap {i + 1}</span>
                  <input
                    className={s.stepName}
                    value={step.name}
                    onChange={(e) => updateStep(i, { name: e.target.value })}
                    placeholder="Naam van deze stap"
                  />
                  <div className={s.stepActions}>
                    <button className={s.iconBtn} onClick={() => moveStep(i, -1)} disabled={i === 0} title="Omhoog">↑</button>
                    <button className={s.iconBtn} onClick={() => moveStep(i, 1)} disabled={i === steps.length - 1} title="Omlaag">↓</button>
                    <button className={s.removeBtn} onClick={() => removeStep(i)}>✕</button>
                  </div>
                </div>

                <textarea
                  className={s.promptArea}
                  value={step.system_prompt}
                  onChange={(e) => updateStep(i, { system_prompt: e.target.value })}
                  placeholder="Systeem-prompt voor deze stap. Vorige stap-outputs worden automatisch als context meegestuurd."
                  rows={4}
                />

                <div className={s.toolRow}>
                  {TOOLS.map((t) => (
                    <button
                      key={t.key}
                      className={`${s.toolBtn} ${step.tools.includes(t.key) ? s.toolBtnActive : ""}`}
                      onClick={() => toggleTool(i, t.key)}
                    >
                      {t.label}
                    </button>
                  ))}
                </div>

                <div className={s.filesRow}>
                  {step.context_files.map((cf, fi) => (
                    <div key={fi} className={s.fileChip}>
                      <span>📄 {cf.filename}</span>
                      <button className={s.fileRemove} onClick={() => removeContextFile(i, fi)}>✕</button>
                    </div>
                  ))}
                  <button className={s.uploadBtn} onClick={() => triggerFileUpload(i)} disabled={step.loadingFile}>
                    {step.loadingFile ? "Laden…" : "+ Contextbestand"}
                  </button>
                </div>
              </div>
            ))}
          </section>
        </div>

        <div className={s.footer}>
          <button className={s.cancelBtn} onClick={onClose}>Annuleer</button>
          <button className={s.saveBtn} onClick={handleSave} disabled={saving}>
            {saving ? "Opslaan…" : "Opslaan"}
          </button>
        </div>

        <input ref={fileInputRef} type="file" className={s.hidden} onChange={handleFileChange}
          accept=".pdf,.txt,.docx,.xlsx,.csv,.md" />
      </div>
    </div>
  );
}
