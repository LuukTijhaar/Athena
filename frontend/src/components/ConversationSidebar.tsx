"use client";

import { useRef, useState } from "react";
import type { Conversation, Gpt, Project, Workflow, WorkflowPayload } from "@/types/chat";
import { getWorkflow } from "@/lib/api";
import DocumentUpload from "./DocumentUpload";
import GptFormModal from "./GptFormModal";
import ProjectPanel from "./ProjectPanel";
import WorkflowFormModal from "./WorkflowFormModal";
import s from "./ConversationSidebar.module.css";

const COLORS = ["#2563eb", "#16a34a", "#ea580c", "#9333ea", "#dc2626", "#0891b2", "#db2777"];

interface Props {
  conversations: Conversation[];
  projects: Project[];
  gpts: Gpt[];
  workflows: Workflow[];
  activeId: string | null;
  activeProjectId: string | null;
  activeGptId: string | null;
  loading: boolean;
  userEmail: string;
  onNew: () => void;
  onSelect: (id: string) => void;
  onDelete: (id: string) => void;
  onSelectProject: (id: string | null) => void;
  onCreateProject: (name: string, color: string) => void;
  onDeleteProject: (id: string) => void;
  onUpdateProject: (updated: Project) => void;
  onUseGpt: (gpt: Gpt) => void;
  onCreateGpt: (data: Omit<Gpt, "id" | "creator_email" | "created_at">) => Promise<void>;
  onUpdateGpt: (id: string, data: Partial<Omit<Gpt, "id" | "creator_email" | "created_at">>) => Promise<void>;
  onDeleteGpt: (id: string) => void;
  onUseWorkflow: (wf: Workflow) => void;
  onCreateWorkflow: (data: WorkflowPayload) => Promise<void>;
  onUpdateWorkflow: (id: string, data: WorkflowPayload) => Promise<void>;
  onDeleteWorkflow: (id: string) => void;
  getToken: () => Promise<string>;
}

export default function ConversationSidebar({
  conversations, projects, gpts, workflows,
  activeId, activeProjectId, activeGptId,
  loading, userEmail,
  onNew, onSelect, onDelete,
  onSelectProject, onCreateProject, onDeleteProject, onUpdateProject,
  onUseGpt, onCreateGpt, onUpdateGpt, onDeleteGpt,
  onUseWorkflow, onCreateWorkflow, onUpdateWorkflow, onDeleteWorkflow,
  getToken,
}: Props) {
  const [tab, setTab] = useState<"chats" | "gpts">("chats");
  const [newProjectOpen, setNewProjectOpen] = useState(false);
  const [newProjectName, setNewProjectName] = useState("");
  const [newProjectColor, setNewProjectColor] = useState(COLORS[0]);
  const [expandedProjectId, setExpandedProjectId] = useState<string | null>(null);
  const [gptForm, setGptForm] = useState<{ open: boolean; editing?: Gpt }>({ open: false });
  const [wfForm, setWfForm] = useState<{ open: boolean; editing?: Workflow }>({ open: false });
  const [search, setSearch] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  const handleEditWorkflow = async (wf: Workflow) => {
    const token = await getToken();
    const full = await getWorkflow(token, wf.id);
    setWfForm({ open: true, editing: full });
  };

  const submitProject = () => {
    const name = newProjectName.trim();
    if (!name) return;
    onCreateProject(name, newProjectColor);
    setNewProjectName("");
    setNewProjectColor(COLORS[0]);
    setNewProjectOpen(false);
  };

  const toggleExpand = (e: React.MouseEvent, id: string) => {
    e.stopPropagation();
    setExpandedProjectId((prev) => (prev === id ? null : id));
  };

  const filteredConversations = conversations
    .filter((c) => !activeProjectId || c.project_id === activeProjectId)
    .filter((c) => !search || c.title.toLowerCase().includes(search.toLowerCase()));

  return (
    <aside className={s.sidebar}>
      <div className={s.logo}>
        <span className={s.logoBind}>baind</span>
        <span className={s.logoAi}>AI</span>
      </div>

      <button className={s.newBtn} onClick={onNew}>
        <span className={s.newBtnIcon}>+</span>
        Nieuw gesprek
      </button>

      {/* Tabs */}
      <div className={s.tabs}>
        <button className={`${s.tab} ${tab === "chats" ? s.tabActive : ""}`} onClick={() => setTab("chats")}>
          Gesprekken
        </button>
        <button className={`${s.tab} ${tab === "gpts" ? s.tabActive : ""}`} onClick={() => setTab("gpts")}>
          GPTs
        </button>
      </div>

      {/* ── CHATS TAB ── */}
      {tab === "chats" && (
        <div className={s.list}>
          <div className={s.sectionHeader}>
            <span className={s.sectionLabel}>Projecten</span>
            <button
              className={s.sectionAction}
              onClick={() => { setNewProjectOpen(true); setTimeout(() => inputRef.current?.focus(), 50); }}
              title="Nieuw project"
            >+</button>
          </div>

          <button
            className={`${s.item} ${activeProjectId === null ? s.itemActiveAll : ""}`}
            onClick={() => onSelectProject(null)}
          >
            <span className={s.dot} style={{ background: "#475569" }} />
            <span className={s.itemTitle}>Alle gesprekken</span>
          </button>

          {projects.map((p) => {
            const isActive = activeProjectId === p.id;
            const isExpanded = expandedProjectId === p.id;
            return (
              <div key={p.id}>
                <button
                  className={`${s.item} ${isActive ? s.itemActiveProject : ""}`}
                  style={isActive ? { borderLeft: `3px solid ${p.color}` } : {}}
                  onClick={() => onSelectProject(p.id)}
                >
                  <span className={s.dot} style={{ background: p.color }} />
                  <span className={s.itemTitle}>{p.name}</span>
                  <span
                    className={`${s.iconBtn} ${isExpanded ? s.iconBtnActive : ""}`}
                    role="button"
                    onClick={(e) => toggleExpand(e, p.id)}
                    title="Instellingen"
                  >⚙</span>
                  <span
                    className={s.deleteBtn}
                    role="button"
                    onClick={(e) => { e.stopPropagation(); onDeleteProject(p.id); }}
                    title="Project verwijderen"
                  >✕</span>
                </button>
                {isExpanded && (
                  <ProjectPanel project={p} getToken={getToken} onUpdate={onUpdateProject} />
                )}
              </div>
            );
          })}

          {newProjectOpen && (
            <div className={s.newProjectForm}>
              <div className={s.colorPicker}>
                {COLORS.map((c) => (
                  <button
                    key={c}
                    className={`${s.colorDot} ${newProjectColor === c ? s.colorDotActive : ""}`}
                    style={{ background: c }}
                    onClick={() => setNewProjectColor(c)}
                  />
                ))}
              </div>
              <input
                ref={inputRef}
                className={s.newProjectInput}
                value={newProjectName}
                onChange={(e) => setNewProjectName(e.target.value)}
                placeholder="Projectnaam…"
                onKeyDown={(e) => {
                  if (e.key === "Enter") submitProject();
                  if (e.key === "Escape") setNewProjectOpen(false);
                }}
              />
              <div className={s.newProjectActions}>
                <button className={s.newProjectSave} onClick={submitProject}>Aanmaken</button>
                <button className={s.newProjectCancel} onClick={() => setNewProjectOpen(false)}>Annuleer</button>
              </div>
            </div>
          )}

          <div className={s.divider} style={{ margin: "0.5rem 0" }} />

          <div className={s.sectionLabel}>
            {activeProjectId
              ? projects.find((p) => p.id === activeProjectId)?.name ?? "Project"
              : "Recente gesprekken"}
          </div>

          <div className={s.searchWrapper}>
            <span className={s.searchIcon}>🔍</span>
            <input
              className={s.searchInput}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Zoek gesprekken…"
            />
            {search && (
              <button className={s.searchClear} onClick={() => setSearch("")}>✕</button>
            )}
          </div>

          {loading && <div className={s.loading}>Laden…</div>}

          {!loading && filteredConversations.length === 0 && (
            <div className={s.empty}>
              {search ? `Geen gesprekken gevonden voor "${search}"` : "Nog geen gesprekken"}
            </div>
          )}

          {filteredConversations.map((c) => {
            const proj = projects.find((p) => p.id === c.project_id);
            return (
              <button
                key={c.id}
                className={`${s.item} ${activeId === c.id ? s.itemActive : ""}`}
                onClick={() => onSelect(c.id)}
              >
                {proj && <span className={s.dot} style={{ background: proj.color }} />}
                <span className={s.itemTitle}>{c.title}</span>
                <span
                  className={s.deleteBtn}
                  role="button"
                  onClick={(e) => { e.stopPropagation(); onDelete(c.id); }}
                  title="Verwijderen"
                >✕</span>
              </button>
            );
          })}
        </div>
      )}

      {/* ── GPTS TAB ── */}
      {tab === "gpts" && (
        <div className={s.list}>
          <div className={s.sectionHeader}>
            <span className={s.sectionLabel}>GPTs</span>
            <button
              className={s.sectionAction}
              onClick={() => setGptForm({ open: true })}
              title="Nieuwe GPT"
            >+</button>
          </div>

          {gpts.length === 0 && (
            <div className={s.empty}>Nog geen GPTs</div>
          )}

          {gpts.map((g) => (
            <div
              key={g.id}
              className={`${s.gptCard} ${activeGptId === g.id ? s.gptCardActive : ""}`}
              onClick={() => { onUseGpt(g); setTab("chats"); }}
            >
              <div className={s.gptAvatar} style={{ background: g.color }}>
                {g.name[0].toUpperCase()}
              </div>
              <div className={s.gptInfo}>
                <div className={s.gptName}>{g.name}</div>
                {g.description && <div className={s.gptDesc}>{g.description}</div>}
                <div className={s.gptMeta}>
                  {g.creator_email === userEmail ? "Jouw GPT" : g.creator_email.split("@")[0]}
                  {" · "}{g.model.includes("claude") ? "Claude" : g.model.includes("gemini") ? "Gemini" : "GPT"}
                </div>
              </div>
              {g.creator_email === userEmail && (
                <div className={s.gptActions}>
                  <span
                    className={s.iconBtn}
                    role="button"
                    onClick={(e) => { e.stopPropagation(); setGptForm({ open: true, editing: g }); }}
                    title="Bewerken"
                  >✏</span>
                  <span
                    className={s.deleteBtn}
                    role="button"
                    onClick={(e) => { e.stopPropagation(); onDeleteGpt(g.id); }}
                    title="Verwijderen"
                  >✕</span>
                </div>
              )}
            </div>
          ))}

          {/* ── Workflows ── */}
          <div className={s.divider} style={{ margin: "0.5rem 0" }} />
          <div className={s.sectionHeader}>
            <span className={s.sectionLabel}>Workflows</span>
            <button
              className={s.sectionAction}
              onClick={() => setWfForm({ open: true })}
              title="Nieuwe workflow"
            >+</button>
          </div>

          {workflows.length === 0 && (
            <div className={s.empty}>Nog geen workflows</div>
          )}

          {workflows.map((wf) => (
            <div
              key={wf.id}
              className={s.gptCard}
              onClick={() => { onUseWorkflow(wf); setTab("chats"); }}
            >
              <div className={s.gptAvatar} style={{ background: wf.color, fontSize: "1rem" }}>⚡</div>
              <div className={s.gptInfo}>
                <div className={s.gptName}>{wf.name}</div>
                {wf.description && <div className={s.gptDesc}>{wf.description}</div>}
                <div className={s.gptMeta}>
                  {wf.creator_email === userEmail ? "Jouw workflow" : wf.creator_email.split("@")[0]}
                  {wf.inputs.length > 0 && ` · ${wf.inputs.length} input${wf.inputs.length !== 1 ? "s" : ""}`}
                </div>
              </div>
              {wf.creator_email === userEmail && (
                <div className={s.gptActions}>
                  <span
                    className={s.iconBtn}
                    role="button"
                    onClick={(e) => { e.stopPropagation(); handleEditWorkflow(wf); }}
                    title="Bewerken"
                  >✏</span>
                  <span
                    className={s.deleteBtn}
                    role="button"
                    onClick={(e) => { e.stopPropagation(); onDeleteWorkflow(wf.id); }}
                    title="Verwijderen"
                  >✕</span>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      <DocumentUpload getToken={getToken} />

      {gptForm.open && (
        <GptFormModal
          initial={gptForm.editing}
          userEmail={userEmail}
          onSave={gptForm.editing
            ? (data) => onUpdateGpt(gptForm.editing!.id, data)
            : onCreateGpt
          }
          onClose={() => setGptForm({ open: false })}
        />
      )}

      {wfForm.open && (
        <WorkflowFormModal
          initial={wfForm.editing}
          getToken={getToken}
          onSave={wfForm.editing
            ? (data) => onUpdateWorkflow(wfForm.editing!.id, data)
            : onCreateWorkflow
          }
          onClose={() => setWfForm({ open: false })}
        />
      )}
    </aside>
  );
}
