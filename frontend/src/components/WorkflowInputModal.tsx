"use client";

import { useState } from "react";
import type { Workflow } from "@/types/chat";
import { extractDocument } from "@/lib/api";
import s from "./WorkflowInputModal.module.css";

interface Props {
  workflow: Workflow;
  getToken: () => Promise<string>;
  onRun: (inputs: Record<string, string>) => void;
  onClose: () => void;
}

export default function WorkflowInputModal({ workflow, getToken, onRun, onClose }: Props) {
  const [values, setValues] = useState<Record<string, string>>(() =>
    Object.fromEntries(workflow.inputs.map((i) => [i.key, ""]))
  );
  const [fileNames, setFileNames] = useState<Record<string, string>>({});
  const [loadingKey, setLoadingKey] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleFileChange = async (key: string, file: File) => {
    setLoadingKey(key);
    setError(null);
    try {
      const token = await getToken();
      const result = await extractDocument(token, file);
      setValues((prev) => ({ ...prev, [key]: result.text }));
      setFileNames((prev) => ({ ...prev, [key]: result.filename }));
    } catch {
      setError("Bestand kon niet worden geladen");
    } finally {
      setLoadingKey(null);
    }
  };

  const handleRun = () => {
    if (workflow.inputs.some((inp) => !values[inp.key]?.trim())) {
      setError("Vul alle verplichte velden in");
      return;
    }
    onRun(values);
  };

  return (
    <div className={s.overlay} onClick={(e) => e.target === e.currentTarget && onClose()}>
      <div className={s.modal}>
        <div className={s.header}>
          <div className={s.wfInfo}>
            <div className={s.avatar} style={{ background: workflow.color }}>⚡</div>
            <div>
              <div className={s.title}>{workflow.name}</div>
              {workflow.description && <div className={s.desc}>{workflow.description}</div>}
            </div>
          </div>
          <button className={s.close} onClick={onClose}>✕</button>
        </div>

        {workflow.steps && workflow.steps.length > 0 && (
          <div className={s.stepsPreview}>
            {workflow.steps.map((step, i) => (
              <span key={i} className={s.stepPill}>
                {i + 1}. {step.name || `Stap ${i + 1}`}
              </span>
            ))}
          </div>
        )}

        <div className={s.body}>
          {error && <div className={s.error}>{error}</div>}

          {workflow.inputs.length === 0 ? (
            <p className={s.noInputs}>Deze workflow heeft geen verplichte inputs. Klik "Uitvoeren" om te starten.</p>
          ) : (
            workflow.inputs.map((inp) => (
              <div key={inp.key} className={s.inputGroup}>
                <label className={s.label}>{inp.label}</label>
                {inp.type === "file" ? (
                  <div className={s.fileField}>
                    {fileNames[inp.key] ? (
                      <div className={s.fileChip}>
                        📄 {fileNames[inp.key]}
                        <button
                          className={s.fileRemove}
                          onClick={() => {
                            setValues((prev) => ({ ...prev, [inp.key]: "" }));
                            setFileNames((prev) => { const n = { ...prev }; delete n[inp.key]; return n; });
                          }}
                        >✕</button>
                      </div>
                    ) : (
                      <label className={`${s.fileBtn} ${loadingKey === inp.key ? s.fileBtnLoading : ""}`}>
                        {loadingKey === inp.key ? "Laden…" : "+ Bestand kiezen"}
                        <input
                          type="file"
                          style={{ display: "none" }}
                          disabled={loadingKey !== null}
                          accept=".pdf,.txt,.docx,.xlsx,.csv,.md"
                          onChange={(e) => { const f = e.target.files?.[0]; if (f) handleFileChange(inp.key, f); e.target.value = ""; }}
                        />
                      </label>
                    )}
                  </div>
                ) : (
                  <textarea
                    className={s.textarea}
                    value={values[inp.key] ?? ""}
                    onChange={(e) => setValues((prev) => ({ ...prev, [inp.key]: e.target.value }))}
                    placeholder={`Voer ${inp.label.toLowerCase()} in…`}
                    rows={4}
                  />
                )}
              </div>
            ))
          )}
        </div>

        <div className={s.footer}>
          <button className={s.cancelBtn} onClick={onClose}>Annuleer</button>
          <button className={s.runBtn} onClick={handleRun} disabled={loadingKey !== null}>
            ▶ Uitvoeren
          </button>
        </div>
      </div>
    </div>
  );
}
