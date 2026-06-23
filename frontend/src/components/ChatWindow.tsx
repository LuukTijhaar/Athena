"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useMsal } from "@azure/msal-react";

import { loginRequest } from "@/lib/msal";
import {
  createGpt,
  createProject,
  createWorkflow,
  exportGptReport,
  deleteConversation,
  deleteGpt,
  deleteProject,
  deleteWorkflow,
  extractDocument,
  generateConversationTitle,
  generateImage,
  getConversation,
  getMyAdminRole,
  getMyProfile,
  getWorkflow,
  listConversations,
  listGpts,
  listProjects,
  listWorkflows,
  runWorkflow as runWorkflowApi,
  saveConversation,
  streamChat,
  submitFeedback,
  updateGpt,
  updateProject,
  updateWorkflow,
} from "@/lib/api";
import type { AgentStep, Conversation, Gpt, Message, ModelId, Project, Workflow, WorkflowPayload } from "@/types/chat";
import ConversationSidebar from "./ConversationSidebar";
import MessageList from "./MessageList";
import MessageInput from "./MessageInput";
import AdminModal from "./AdminModal";
import OnboardingChat from "./OnboardingChat";
import ProfileModal from "./ProfileModal";
import UsageModal from "./UsageModal";
import WorkflowInputModal from "./WorkflowInputModal";
import s from "./ChatWindow.module.css";

const MODELS: { id: ModelId; label: string }[] = [
  { id: "gpt-4o", label: "GPT-4o" },
  { id: "claude-sonnet-4-6", label: "Claude Sonnet" },
  { id: "claude-opus-4-7", label: "Claude Opus" },
  { id: "gemini/gemini-2.0-flash", label: "Gemini 2.0 Flash" },
];

const IMAGE_TYPES = ["image/jpeg", "image/png", "image/gif", "image/webp"];

type Attachment =
  | { kind: "text"; name: string; text: string }
  | { kind: "image"; name: string; data: string; mime: string };

function readFileAsBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve((reader.result as string).split(",")[1]);
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}

export default function ChatWindow() {
  const { instance, accounts } = useMsal();

  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [gpts, setGpts] = useState<Gpt[]>([]);
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [pendingWorkflow, setPendingWorkflow] = useState<Workflow | null>(null);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [activeProjectId, setActiveProjectId] = useState<string | null>(null);
  const [activeGpt, setActiveGpt] = useState<Gpt | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [model, setModel] = useState<ModelId>("gpt-4o");
  const [useRag, setUseRag] = useState(false);
  const [loading, setLoading] = useState(false);
  const [sidebarLoading, setSidebarLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [attachment, setAttachment] = useState<Attachment | null>(null);
  const [imageMode, setImageMode] = useState(false);
  const [useWebSearch, setUseWebSearch] = useState(false);
  const [useDeepSearch, setUseDeepSearch] = useState(false);
  const [useCodeInterpreter, setUseCodeInterpreter] = useState(false);
  const [showUsage, setShowUsage] = useState(false);
  const [showProfile, setShowProfile] = useState(false);
  const [showOnboarding, setShowOnboarding] = useState(false);
  const [showAdmin, setShowAdmin] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [adminRole, setAdminRole] = useState<"gebruiker" | "management" | "admin">("gebruiker");
  const [replyingTo, setReplyingTo] = useState<Message | null>(null);
  const [streamStatus, setStreamStatus] = useState<string | null>(null);
  const [editPrefill, setEditPrefill] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const dragCounter = useRef(0);
  const streamedContentRef = useRef("");
  const pendingStreamFrameRef = useRef<number | null>(null);
  const searchQueriesRef = useRef<string[]>([]);
  const agentStepsRef = useRef<AgentStep[]>([]);

  const getToken = useCallback(async (): Promise<string> => {
    try {
      const result = await instance.acquireTokenSilent({
        ...loginRequest,
        account: accounts[0],
      });
      return result.accessToken;
    } catch {
      // Silent auth mislukt (sessie verlopen of iframe geblokkeerd) → popup
      const result = await instance.acquireTokenPopup({
        ...loginRequest,
        account: accounts[0],
      });
      return result.accessToken;
    }
  }, [instance, accounts]);

  const loadConversations = useCallback(async (projectId?: string) => {
    try {
      const token = await getToken();
      const [convList, projList, gptList, wfList, profile, role] = await Promise.all([
        listConversations(token, projectId),
        listProjects(token),
        listGpts(token),
        listWorkflows(token),
        getMyProfile(token),
        getMyAdminRole(token),
      ]);
      setConversations(convList);
      setProjects(projList);
      setGpts(gptList);
      setWorkflows(wfList);
      setAdminRole(role);
      if (!profile.field_of_work && !profile.preferences) {
        setShowOnboarding(true);
      }
    } catch {
      // sidebar fout is niet kritiek
    } finally {
      setSidebarLoading(false);
    }
  }, [getToken]);

  useEffect(() => {
    loadConversations();
  }, [loadConversations]);

  const handleNew = () => {
    setActiveId(null);
    setMessages([]);
    setError(null);
    setAttachment(null);
    setActiveGpt(null);
  };

  const handleUseGpt = (gpt: Gpt) => {
    setActiveId(null);
    setMessages([]);
    setError(null);
    setAttachment(null);
    setActiveGpt(gpt);
    setModel(gpt.model as ModelId);
  };

  const handleCreateGpt = async (data: Omit<Gpt, "id" | "creator_email" | "created_at">) => {
    const token = await getToken();
    const gpt = await createGpt(token, data);
    setGpts((prev) => [...prev, gpt]);
  };

  const handleUpdateGpt = async (id: string, data: Partial<Omit<Gpt, "id" | "creator_email" | "created_at">>) => {
    const token = await getToken();
    const gpt = await updateGpt(token, id, data);
    setGpts((prev) => prev.map((g) => (g.id === gpt.id ? gpt : g)));
    if (activeGpt?.id === gpt.id) setActiveGpt(gpt);
  };

  const handleDeleteGpt = async (id: string) => {
    try {
      const token = await getToken();
      await deleteGpt(token, id);
      setGpts((prev) => prev.filter((g) => g.id !== id));
      if (activeGpt?.id === id) handleNew();
    } catch {
      setError("GPT verwijderen mislukt.");
    }
  };

  const handleUseWorkflow = async (wf: Workflow) => {
    setActiveId(null);
    setMessages([]);
    setActiveGpt(null);
    setError(null);
    setSidebarOpen(false);
    try {
      const token = await getToken();
      const full = await getWorkflow(token, wf.id);
      setPendingWorkflow(full);
    } catch {
      setError("Workflow kon niet worden geladen.");
    }
  };

  const handleCreateWorkflow = async (data: WorkflowPayload) => {
    const token = await getToken();
    const wf = await createWorkflow(token, data);
    setWorkflows((prev) => [...prev, wf]);
  };

  const handleUpdateWorkflow = async (id: string, data: WorkflowPayload) => {
    const token = await getToken();
    const wf = await updateWorkflow(token, id, data);
    setWorkflows((prev) => prev.map((w) => (w.id === id ? wf : w)));
  };

  const handleDeleteWorkflow = async (id: string) => {
    try {
      const token = await getToken();
      await deleteWorkflow(token, id);
      setWorkflows((prev) => prev.filter((w) => w.id !== id));
    } catch {
      setError("Workflow verwijderen mislukt.");
    }
  };

  const handleRunWorkflow = async (workflow: Workflow, inputs: Record<string, string>) => {
    setPendingWorkflow(null);
    setLoading(true);
    setError(null);
    setStreamStatus(null);

    const inputLines = Object.entries(inputs)
      .filter(([, v]) => v.trim())
      .map(([k, v]) => {
        const def = workflow.inputs.find((i) => i.key === k);
        return `**${def?.label ?? k}**:\n${v}`;
      })
      .join("\n\n");

    const userMsg: Message = { role: "user", content: inputLines || `Workflow: ${workflow.name}` };
    const localMsgs: Message[] = [userMsg];
    setMessages([...localMsgs]);

    let stepHeader = "";
    let stepContent = "";
    let stepIdx = -1;
    let pendingFrame: number | null = null;

    const flushStep = () => {
      pendingFrame = null;
      if (stepIdx < 0) return;
      localMsgs[stepIdx] = { role: "assistant", content: stepHeader + stepContent };
      setMessages([...localMsgs]);
    };

    try {
      const token = await getToken();
      await runWorkflowApi(
        token,
        workflow.id,
        { inputs, model },
        (step, name, total) => {
          if (pendingFrame !== null) { cancelAnimationFrame(pendingFrame); pendingFrame = null; }
          if (stepIdx >= 0) flushStep();
          stepHeader = `**Stap ${step}/${total} — ${name}**\n\n`;
          stepContent = "";
          localMsgs.push({ role: "assistant", content: stepHeader });
          stepIdx = localMsgs.length - 1;
          setMessages([...localMsgs]);
          setStreamStatus(`Stap ${step}/${total}: ${name}…`);
        },
        (chunk) => {
          stepContent += chunk;
          if (pendingFrame === null) {
            pendingFrame = requestAnimationFrame(flushStep);
          }
        },
        () => {
          if (pendingFrame !== null) { cancelAnimationFrame(pendingFrame); pendingFrame = null; }
          flushStep();
        },
      );

      setStreamStatus(null);
      setLoading(false);

      try {
        const saved = await saveConversation(token, {
          conversation_id: activeId ?? undefined,
          title: `Workflow: ${workflow.name}`,
          messages: localMsgs.map(({ role, content }) => ({ role, content })),
          model,
          project_id: activeProjectId,
        });
        setActiveId(saved.id);
        setConversations((prev) => {
          const exists = prev.find((c) => c.id === saved.id);
          if (exists) return prev.map((c) => (c.id === saved.id ? saved : c));
          return [saved, ...prev];
        });
        generateConversationTitle(token, saved.id)
          .then((titled) => setConversations((prev) => prev.map((c) => (c.id === titled.id ? titled : c))))
          .catch(() => {});
      } catch {
        // opslaan mislukt — resultaat al zichtbaar
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Workflow uitvoeren mislukt");
      setLoading(false);
      setStreamStatus(null);
    }
  };

  const handleAttach = async (file: File) => {
    setError(null);
    try {
      if (IMAGE_TYPES.includes(file.type)) {
        const data = await readFileAsBase64(file);
        setAttachment({ kind: "image", name: file.name, data, mime: file.type });
      } else {
        const token = await getToken();
        const result = await extractDocument(token, file);
        setAttachment({ kind: "text", name: result.filename, text: result.text });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Bijlage kon niet worden geladen");
    }
  };

  const handleSelect = async (id: string) => {
    try {
      const token = await getToken();
      const conv = await getConversation(token, id);
      setActiveId(id);
      setMessages(conv.messages.map((m) => ({ ...m, messageId: m.id, role: m.role as Message["role"] })));
      setError(null);
      setAttachment(null);
    } catch {
      setError("Gesprek kon niet worden geladen.");
    }
  };

  const [exportingReport, setExportingReport] = useState(false);

  const handleExportReport = async () => {
    if (!activeGpt?.report_template) return;
    setExportingReport(true);
    try {
      const token = await getToken();
      const result = await exportGptReport(token, activeGpt.id, messages, model);
      const bytes = atob(result.docx_base64);
      const arr = new Uint8Array(bytes.length);
      for (let i = 0; i < bytes.length; i++) arr[i] = bytes.charCodeAt(i);
      const blob = new Blob([arr], { type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = result.filename;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      setError("Rapport exporteren mislukt.");
    } finally {
      setExportingReport(false);
    }
  };

  const handleExport = () => {
    const title = activeId ? (conversations.find((c) => c.id === activeId)?.title ?? "gesprek") : "gesprek";
    const lines = messages
      .filter((m) => m.role === "user" || m.role === "assistant")
      .map((m) => `**${m.role === "user" ? "Jij" : "baind AI"}**\n\n${m.content}`)
      .join("\n\n---\n\n");
    const blob = new Blob([`# ${title}\n\n${lines}`], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${title.replace(/[^a-z0-9]/gi, "_").toLowerCase()}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleFeedback = async (messageId: string, rating: 1 | -1) => {
    if (!activeId) return;
    try {
      const token = await getToken();
      await submitFeedback(token, activeId, messageId, rating);
      setMessages((prev) => prev.map((m) => m.messageId === messageId ? { ...m, feedback: rating } : m));
    } catch {
      // feedback fout is niet kritiek
    }
  };

  const handleDelete = async (id: string) => {
    try {
      const token = await getToken();
      await deleteConversation(token, id);
      setConversations((prev) => prev.filter((c) => c.id !== id));
      if (activeId === id) handleNew();
    } catch {
      setError("Verwijderen mislukt.");
    }
  };

  const handleSelectProject = (id: string | null) => {
    setActiveProjectId(id);
    handleNew();
  };

  const handleCreateProject = async (name: string, color: string) => {
    try {
      const token = await getToken();
      const project = await createProject(token, name, color);
      setProjects((prev) => [...prev, project]);
      setActiveProjectId(project.id);
      handleNew();
    } catch {
      setError("Project aanmaken mislukt.");
    }
  };

  const handleDeleteProject = async (id: string) => {
    try {
      const token = await getToken();
      await deleteProject(token, id);
      setProjects((prev) => prev.filter((p) => p.id !== id));
      setConversations((prev) => prev.filter((c) => c.project_id !== id));
      if (activeProjectId === id) handleSelectProject(null);
    } catch {
      setError("Project verwijderen mislukt.");
    }
  };

  const handleUpdateProject = (updated: Project) => {
    setProjects((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
  };

  // Gedeelde streaming logica — base bevat de volledige berichtgeschiedenis incl. nieuw gebruikersbericht
  const runStream = async (base: Message[], att: Attachment | null, reply: Message | null) => {
    streamedContentRef.current = "";
    if (pendingStreamFrameRef.current !== null) {
      cancelAnimationFrame(pendingStreamFrameRef.current);
      pendingStreamFrameRef.current = null;
    }
    searchQueriesRef.current = [];
    agentStepsRef.current = [];
    setMessages([...base, { role: "assistant", content: "" }]);
    setLoading(true);
    setStreamStatus(null);
    setError(null);

    try {
      const token = await getToken();

      const apiMessages = base
        .filter((m) => m.role !== "image")
        .map(({ role, content }) => ({ role, content }));

      if (reply) {
        const lastUserIdx = apiMessages.findLastIndex((m) => m.role === "user");
        if (lastUserIdx !== -1) {
          const truncated = reply.content.length > 300
            ? reply.content.slice(0, 300) + "…"
            : reply.content;
          apiMessages[lastUserIdx] = {
            ...apiMessages[lastUserIdx],
            content: `[In antwoord op ${reply.role === "user" ? "mezelf" : "jou"}: "${truncated}"]\n\n${apiMessages[lastUserIdx].content}`,
          };
        }
      }

      const chatBody = {
        messages: apiMessages,
        model,
        use_rag: useRag,
        use_web_search: useWebSearch && !useDeepSearch,
        deep_search: useDeepSearch,
        use_code_interpreter: useCodeInterpreter,
        project_id: activeProjectId ?? undefined,
        gpt_id: activeGpt?.id,
        ...(att?.kind === "text" && { attachment_text: att.text, attachment_name: att.name }),
        ...(att?.kind === "image" && { attachment_image: att.data, attachment_mime: att.mime, attachment_name: att.name }),
      };

      const flushStreamedContent = () => {
        pendingStreamFrameRef.current = null;
        const content = streamedContentRef.current;
        setMessages((prev) => {
          const updated = [...prev];
          updated[updated.length - 1] = { role: "assistant", content };
          return updated;
        });
      };

      const stats = await streamChat(
        token, chatBody,
        (chunk) => {
          streamedContentRef.current += chunk;
          if (pendingStreamFrameRef.current === null) {
            pendingStreamFrameRef.current = requestAnimationFrame(flushStreamedContent);
          }
        },
        (status) => setStreamStatus(status),
        (code) => setStreamStatus(`Code uitvoeren (${code.split("\n").length} regels)...`),
        (_stdout, _stderr, fileNames) => {
          if (fileNames.length > 0)
            setStreamStatus(`Bestanden gegenereerd: ${fileNames.join(", ")}`);
        },
        (queries) => { searchQueriesRef.current = queries; },
        (tool, args) => {
          agentStepsRef.current = [...agentStepsRef.current, { tool, args }];
          setMessages((prev) => {
            const updated = [...prev];
            updated[updated.length - 1] = { ...updated[updated.length - 1], agentSteps: [...agentStepsRef.current] };
            return updated;
          });
        },
        (tool, preview) => {
          agentStepsRef.current = agentStepsRef.current.map((step, i) =>
            i === agentStepsRef.current.length - 1 ? { ...step, preview } : step
          );
          setMessages((prev) => {
            const updated = [...prev];
            updated[updated.length - 1] = { ...updated[updated.length - 1], agentSteps: [...agentStepsRef.current] };
            return updated;
          });
        },
      );

      if (pendingStreamFrameRef.current !== null) {
        cancelAnimationFrame(pendingStreamFrameRef.current);
        pendingStreamFrameRef.current = null;
      }

      const assistantMsg: Message = {
        role: "assistant",
        content: streamedContentRef.current,
        sources: stats.sources?.length ? stats.sources : undefined,
        searchQueries: searchQueriesRef.current.length ? searchQueriesRef.current : undefined,
        files: stats.files?.length ? stats.files : undefined,
        agentSteps: agentStepsRef.current.length ? agentStepsRef.current : undefined,
      };
      const updated = [...base, assistantMsg];
      setMessages(updated);
      setStreamStatus(null);
      setLoading(false);

      const isNew = !activeId;
      const title = activeId
        ? conversations.find((c) => c.id === activeId)?.title ?? "Gesprek"
        : "Nieuw gesprek";

      try {
        const saved = await saveConversation(token, {
          conversation_id: activeId ?? undefined,
          title,
          messages: updated.map(({ role, content }) => ({ role, content })),
          model,
          project_id: activeProjectId,
        });
        setActiveId(saved.id);
        setConversations((prev) => {
          const exists = prev.find((c) => c.id === saved.id);
          if (exists) return prev.map((c) => (c.id === saved.id ? saved : c));
          return [saved, ...prev];
        });
        if (isNew) {
          generateConversationTitle(token, saved.id).then((titled) => {
            setConversations((prev) => prev.map((c) => (c.id === titled.id ? titled : c)));
          }).catch(() => {});
        }
      } catch {
        // opslaan mislukt — antwoord al zichtbaar, niet kritiek
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Onbekende fout");
    } finally {
      if (pendingStreamFrameRef.current !== null) {
        cancelAnimationFrame(pendingStreamFrameRef.current);
        pendingStreamFrameRef.current = null;
      }
      setStreamStatus(null);
      setLoading(false);
    }
  };

  const handleSend = async (text: string) => {
    const att = attachment;
    const reply = replyingTo;
    setAttachment(null);
    setReplyingTo(null);

    const userMsg: Message = {
      role: "user",
      content: text,
      attachmentName: att?.name,
      replyTo: reply ?? undefined,
    };
    const base = [...messages, userMsg];
    setMessages(base);

    if (imageMode) {
      setLoading(true);
      setError(null);
      try {
        const token = await getToken();
        const contextMessages = base
          .filter((m) => m.role !== "image")
          .map(({ role, content }) => ({ role, content }));
        const result = await generateImage(token, text, contextMessages);
        const imageMsg: Message = { role: "image", content: text, imageUrl: result.url };
        const updated = [...base, imageMsg];
        setMessages(updated);
        const isNewImg = !activeId;
        const saved = await saveConversation(token, {
          conversation_id: activeId ?? undefined,
          title: activeId ? (conversations.find((c) => c.id === activeId)?.title ?? "Gesprek") : "Nieuw gesprek",
          messages: updated.map(({ role, content }) => ({ role, content })),
          model,
          project_id: activeProjectId,
        });
        setActiveId(saved.id);
        setConversations((prev) => {
          const exists = prev.find((c) => c.id === saved.id);
          if (exists) return prev.map((c) => (c.id === saved.id ? saved : c));
          return [saved, ...prev];
        });
        if (isNewImg) {
          generateConversationTitle(token, saved.id).then((titled) => {
            setConversations((prev) => prev.map((c) => (c.id === titled.id ? titled : c)));
          }).catch(() => {});
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Onbekende fout");
      } finally {
        setLoading(false);
      }
      return;
    }

    await runStream(base, att, reply);
  };

  const handleDragEnter = (e: React.DragEvent) => {
    e.preventDefault();
    dragCounter.current += 1;
    if (dragCounter.current === 1) setIsDragging(true);
  };

  const handleDragLeave = () => {
    dragCounter.current -= 1;
    if (dragCounter.current === 0) setIsDragging(false);
  };

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault(); // nodig om drop toe te staan
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    dragCounter.current = 0;
    setIsDragging(false);
    const file = e.dataTransfer.files[0];
    if (file) handleAttach(file);
  };

  const handleEdit = (index: number) => {
    setEditPrefill(messages[index].content);
    setMessages(messages.slice(0, index));
  };

  const handleRegenerate = async (index: number) => {
    // Verwijder het assistantbericht op index en alles daarna, stuur opnieuw
    await runStream(messages.slice(0, index), null, null);
  };

  return (
    <div className={s.appLayout}>
      {sidebarOpen && (
        <div className={s.sidebarOverlay} onClick={() => setSidebarOpen(false)} />
      )}
      <div className={`${s.sidebarWrapper} ${sidebarOpen ? s.sidebarWrapperOpen : ""}`}>
        <ConversationSidebar
          conversations={conversations}
          projects={projects}
          gpts={gpts}
          workflows={workflows}
          activeId={activeId}
          activeProjectId={activeProjectId}
          activeGptId={activeGpt?.id ?? null}
          loading={sidebarLoading}
          userEmail={accounts[0]?.username ?? ""}
          onNew={() => { handleNew(); setSidebarOpen(false); }}
          onSelect={(id) => { handleSelect(id); setSidebarOpen(false); }}
          onDelete={handleDelete}
          onSelectProject={(id) => { handleSelectProject(id); setSidebarOpen(false); }}
          onCreateProject={handleCreateProject}
          onDeleteProject={handleDeleteProject}
          onUpdateProject={handleUpdateProject}
          onUseGpt={(g) => { handleUseGpt(g); setSidebarOpen(false); }}
          onCreateGpt={handleCreateGpt}
          onUpdateGpt={handleUpdateGpt}
          onDeleteGpt={handleDeleteGpt}
          onUseWorkflow={handleUseWorkflow}
          onCreateWorkflow={handleCreateWorkflow}
          onUpdateWorkflow={handleUpdateWorkflow}
          onDeleteWorkflow={handleDeleteWorkflow}
          getToken={getToken}
        />
      </div>

      <div
        className={s.layout}
        onDragEnter={handleDragEnter}
        onDragLeave={handleDragLeave}
        onDragOver={handleDragOver}
        onDrop={handleDrop}
      >
        {isDragging && (
          <div className={s.dropOverlay}>
            <div className={s.dropBox}>
              <span className={s.dropIcon}>📂</span>
              <span>Laat het bestand hier vallen</span>
            </div>
          </div>
        )}
        <header
          className={s.header}
          style={activeProjectId ? { borderTop: `3px solid ${projects.find((p) => p.id === activeProjectId)?.color ?? "#2563eb"}` } : {}}
        >
          <button className={s.hamburger} onClick={() => setSidebarOpen((o) => !o)} title="Menu">
            ☰
          </button>
          <div className={s.headerTitle}>
            {activeId
              ? conversations.find((c) => c.id === activeId)?.title ?? "Gesprek"
              : "Nieuw gesprek"}
            {activeProjectId && (() => {
              const proj = projects.find((p) => p.id === activeProjectId);
              return proj ? (
                <span className={s.projectBadge} style={{ background: proj.color + "22", color: proj.color, borderColor: proj.color + "55" }}>
                  {proj.name}
                </span>
              ) : null;
            })()}
            {activeGpt && (
              <span className={s.projectBadge} style={{ background: activeGpt.color + "22", color: activeGpt.color, borderColor: activeGpt.color + "55" }}>
                {activeGpt.name}
              </span>
            )}
          </div>
          <div className={s.controls}>
            <select
              className={s.select}
              value={model}
              onChange={(e) => setModel(e.target.value as ModelId)}
            >
              {MODELS.map((m) => (
                <option key={m.id} value={m.id}>{m.label}</option>
              ))}
            </select>
            <label className={s.ragToggle}>
              <input
                type="checkbox"
                checked={useRag}
                onChange={(e) => setUseRag(e.target.checked)}
              />
              Kennisbank
            </label>
            <label className={`${s.ragToggle} ${useWebSearch && !useDeepSearch ? s.webToggleActive : ""}`}>
              <input
                type="checkbox"
                checked={useWebSearch && !useDeepSearch}
                onChange={(e) => { setUseWebSearch(e.target.checked); setUseDeepSearch(false); }}
              />
              Web zoeken
            </label>
            <button
              className={`${s.imageModeBtn} ${useDeepSearch ? s.deepSearchActive : ""}`}
              onClick={() => { setUseDeepSearch((v) => !v); setUseWebSearch(false); }}
              title="Grondig onderzoek via meerdere zoekopdrachten"
            >
              Deep search
            </button>
            <button
              className={`${s.imageModeBtn} ${useCodeInterpreter ? s.codeInterpreterActive : ""}`}
              onClick={() => setUseCodeInterpreter((v) => !v)}
              title="Python code uitvoeren en bestanden genereren"
            >
              🐍 Code
            </button>
            <button
              className={`${s.imageModeBtn} ${imageMode ? s.imageModeBtnActive : ""}`}
              onClick={() => setImageMode((v) => !v)}
              title="Afbeelding genereren"
            >
              🎨 Afbeelding
            </button>
            <button
              className={s.usageBtn}
              onClick={() => setShowProfile(true)}
              title="Persoonlijk profiel beheren"
            >
              Profiel
            </button>
            {messages.some((m) => m.role === "assistant") && (
              <button className={s.usageBtn} onClick={handleExport} title="Exporteer gesprek als markdown">
                ⬇ Export
              </button>
            )}
            {activeGpt?.report_template && activeGpt.report_placeholders?.length > 0 && messages.some((m) => m.role === "assistant") && (
              <button
                className={s.usageBtn}
                onClick={handleExportReport}
                disabled={exportingReport}
                title="Exporteer naar Word-rapport"
              >
                {exportingReport ? "Bezig…" : "📄 Rapport"}
              </button>
            )}
            <button
              className={s.usageBtn}
              onClick={() => setShowUsage(true)}
              title="Tokenverbruik bekijken"
            >
              📊 Gebruik
            </button>
            {(adminRole === "admin" || adminRole === "management") && (
              <button
                className={s.usageBtn}
                onClick={() => setShowAdmin(true)}
                title="Beheer"
              >
                ⚙️ Beheer
              </button>
            )}
          </div>
        </header>

        {showProfile && <ProfileModal getToken={getToken} onClose={() => setShowProfile(false)} />}
        {showUsage && <UsageModal getToken={getToken} onClose={() => setShowUsage(false)} />}
        {showAdmin && <AdminModal getToken={getToken} onClose={() => setShowAdmin(false)} isAdmin={adminRole === "admin"} />}
        {pendingWorkflow && (
          <WorkflowInputModal
            workflow={pendingWorkflow}
            getToken={getToken}
            onRun={(inputs) => handleRunWorkflow(pendingWorkflow, inputs)}
            onClose={() => setPendingWorkflow(null)}
          />
        )}

        {showOnboarding ? (
          <OnboardingChat
            getToken={getToken}
            userName={accounts[0]?.name ?? accounts[0]?.username ?? ""}
            onComplete={() => setShowOnboarding(false)}
          />
        ) : (
          <>
            <MessageList
              messages={messages}
              loading={loading}
              loadingStatus={streamStatus}
              onReply={setReplyingTo}
              onEdit={handleEdit}
              onRegenerate={handleRegenerate}
              onOptionClick={handleSend}
              onFeedback={handleFeedback}
            />

            {error && <p className={s.error}>{error}</p>}

            <MessageInput
              onSend={handleSend}
              onAttach={handleAttach}
              attachment={attachment?.name ?? null}
              onRemoveAttachment={() => setAttachment(null)}
              replyingTo={replyingTo}
              onCancelReply={() => setReplyingTo(null)}
              disabled={loading}
              prefill={editPrefill}
              onPrefillConsumed={() => setEditPrefill(null)}
            />
          </>
        )}
      </div>
    </div>
  );
}
