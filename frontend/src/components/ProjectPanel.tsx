"use client";

import { useEffect, useRef, useState } from "react";
import type { Project, ProjectFile } from "@/types/chat";
import { deleteProjectFile, listProjectFiles, updateProject, uploadProjectFile } from "@/lib/api";
import s from "./ProjectPanel.module.css";

interface Props {
  project: Project;
  getToken: () => Promise<string>;
  onUpdate: (updated: Project) => void;
}

export default function ProjectPanel({ project, getToken, onUpdate }: Props) {
  const [files, setFiles] = useState<ProjectFile[]>([]);
  const [prompt, setPrompt] = useState(project.context_prompt ?? "");
  const [promptDirty, setPromptDirty] = useState(false);
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    setPrompt(project.context_prompt ?? "");
    setPromptDirty(false);
    getToken()
      .then((t) => listProjectFiles(t, project.id))
      .then(setFiles)
      .catch(() => {});
  }, [project.id]);

  const savePrompt = async () => {
    setSaving(true);
    setError(null);
    try {
      const token = await getToken();
      const updated = await updateProject(token, project.id, { context_prompt: prompt });
      onUpdate(updated);
      setPromptDirty(false);
    } catch {
      setError("Opslaan mislukt");
    } finally {
      setSaving(false);
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    e.target.value = "";
    setUploading(true);
    setError(null);
    try {
      const token = await getToken();
      const pf = await uploadProjectFile(token, project.id, file);
      setFiles((prev) => [...prev, pf]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload mislukt");
    } finally {
      setUploading(false);
    }
  };

  const handleDeleteFile = async (fileId: string) => {
    try {
      const token = await getToken();
      await deleteProjectFile(token, project.id, fileId);
      setFiles((prev) => prev.filter((f) => f.id !== fileId));
    } catch {
      setError("Verwijderen mislukt");
    }
  };

  return (
    <div className={s.panel}>
      <div className={s.section}>
        <div className={s.label}>Contextprompt</div>
        <textarea
          className={s.textarea}
          value={prompt}
          onChange={(e) => { setPrompt(e.target.value); setPromptDirty(true); }}
          placeholder="Beschrijf het project, aanpak, tone of voice…"
          rows={4}
        />
        {promptDirty && (
          <button className={s.saveBtn} onClick={savePrompt} disabled={saving}>
            {saving ? "Opslaan…" : "Opslaan"}
          </button>
        )}
      </div>

      <div className={s.section}>
        <div className={s.labelRow}>
          <span className={s.label}>Contextbestanden</span>
          <button
            className={s.uploadBtn}
            onClick={() => fileInputRef.current?.click()}
            disabled={uploading}
            title="Bestand toevoegen"
          >
            {uploading ? "…" : "+"}
          </button>
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.txt,.md,.csv,.xlsx"
            style={{ display: "none" }}
            onChange={handleFileUpload}
          />
        </div>

        {files.length === 0 && (
          <div className={s.empty}>Geen bestanden</div>
        )}

        {files.map((f) => (
          <div key={f.id} className={s.fileRow}>
            <span className={s.fileName}>📄 {f.filename}</span>
            <button className={s.deleteFile} onClick={() => handleDeleteFile(f.id)} title="Verwijderen">✕</button>
          </div>
        ))}
      </div>

      {error && <div className={s.error}>{error}</div>}
    </div>
  );
}
