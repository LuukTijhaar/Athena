"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useMsal } from "@azure/msal-react";

import { loginRequest } from "@/lib/msal";
import {
  createGpt,
  createProject,
  deleteConversation,
  deleteGpt,
  deleteProject,
  extractDocument,
  generateImage,
  getConversation,
  listConversations,
  listGpts,
  listProjects,
  saveConversation,
  streamChat,
  updateGpt,
  updateProject,
} from "@/lib/api";
import type { Conversation, Gpt, Message, ModelId, Project } from "@/types/chat";
import ConversationSidebar from "./ConversationSidebar";
import MessageList from "./MessageList";
import MessageInput from "./MessageInput";
import UsageModal from "./UsageModal";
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
  const [showUsage, setShowUsage] = useState(false);
  const [replyingTo, setReplyingTo] = useState<Message | null>(null);
  const [streamStatus, setStreamStatus] = useState<string | null>(null);
  const streamedContentRef = useRef("");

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
      const [convList, projList, gptList] = await Promise.all([
        listConversations(token, projectId),
        listProjects(token),
        listGpts(token),
      ]);
      setConversations(convList);
      setProjects(projList);
      setGpts(gptList);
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
      setMessages(conv.messages as Message[]);
      setError(null);
      setAttachment(null);
    } catch {
      setError("Gesprek kon niet worden geladen.");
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

  const handleSend = async (text: string) => {
    const currentAttachment = attachment;
    const currentReply = replyingTo;
    setAttachment(null);
    setReplyingTo(null);

    const userMsg: Message = {
      role: "user",
      content: text,
      attachmentName: currentAttachment?.name,
      replyTo: currentReply ?? undefined,
    };
    const next = [...messages, userMsg];
    setMessages(next);
    setLoading(true);
    setError(null);

    try {
      const token = await getToken();

      if (imageMode) {
        const contextMessages = next
          .filter((m) => m.role !== "image")
          .map(({ role, content }) => ({ role, content }));
        const result = await generateImage(token, text, contextMessages);
        const imageMsg: Message = { role: "image", content: text, imageUrl: result.url };
        const updated = [...next, imageMsg];
        setMessages(updated);
        const title = activeId
          ? conversations.find((c) => c.id === activeId)?.title ?? "Gesprek"
          : text.slice(0, 50);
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
        return;
      }

      const apiMessages = next
        .filter((m) => m.role !== "image")
        .map(({ role, content }) => ({ role, content }));

      if (currentReply) {
        const lastUserIdx = apiMessages.findLastIndex((m) => m.role === "user");
        if (lastUserIdx !== -1) {
          const truncated = currentReply.content.length > 300
            ? currentReply.content.slice(0, 300) + "…"
            : currentReply.content;
          apiMessages[lastUserIdx] = {
            ...apiMessages[lastUserIdx],
            content: `[In antwoord op ${currentReply.role === "user" ? "mezelf" : "jou"}: "${truncated}"]\n\n${apiMessages[lastUserIdx].content}`,
          };
        }
      }

      // Placeholder voor streaming
      streamedContentRef.current = "";
      setMessages([...next, { role: "assistant", content: "" }]);

      const chatBody = {
        messages: apiMessages,
        model,
        use_rag: useRag,
        use_web_search: useWebSearch && !useDeepSearch,
        deep_search: useDeepSearch,
        project_id: activeProjectId ?? undefined,
        gpt_id: activeGpt?.id,
        ...(currentAttachment?.kind === "text" && {
          attachment_text: currentAttachment.text,
          attachment_name: currentAttachment.name,
        }),
        ...(currentAttachment?.kind === "image" && {
          attachment_image: currentAttachment.data,
          attachment_mime: currentAttachment.mime,
          attachment_name: currentAttachment.name,
        }),
      };

      const stats = await streamChat(
        token,
        chatBody,
        (chunk) => {
          streamedContentRef.current += chunk;
          const content = streamedContentRef.current;
          setMessages((prev) => {
            const updated = [...prev];
            updated[updated.length - 1] = { role: "assistant", content };
            return updated;
          });
        },
        (status) => setStreamStatus(status),
      );

      const assistantMsg: Message = {
        role: "assistant",
        content: streamedContentRef.current,
        sources: stats.sources?.length ? stats.sources : undefined,
      };
      const updated = [...next, assistantMsg];
      setMessages(updated);
      setStreamStatus(null);
      setLoading(false); // toon antwoord direct, sla op op de achtergrond

      const title = activeId
        ? conversations.find((c) => c.id === activeId)?.title ?? "Gesprek"
        : text.slice(0, 50);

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
      } catch {
        // opslaan mislukt — antwoord al zichtbaar, niet kritiek
      }
      return;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Onbekende fout");
    } finally {
      setStreamStatus(null);
      setLoading(false);
    }
  };

  return (
    <div className={s.appLayout}>
      <ConversationSidebar
        conversations={conversations}
        projects={projects}
        gpts={gpts}
        activeId={activeId}
        activeProjectId={activeProjectId}
        activeGptId={activeGpt?.id ?? null}
        loading={sidebarLoading}
        userEmail={accounts[0]?.username ?? ""}
        onNew={handleNew}
        onSelect={handleSelect}
        onDelete={handleDelete}
        onSelectProject={handleSelectProject}
        onCreateProject={handleCreateProject}
        onDeleteProject={handleDeleteProject}
        onUpdateProject={handleUpdateProject}
        onUseGpt={handleUseGpt}
        onCreateGpt={handleCreateGpt}
        onUpdateGpt={handleUpdateGpt}
        onDeleteGpt={handleDeleteGpt}
        getToken={getToken}
      />

      <div className={s.layout}>
        <header
          className={s.header}
          style={activeProjectId ? { borderTop: `3px solid ${projects.find((p) => p.id === activeProjectId)?.color ?? "#2563eb"}` } : {}}
        >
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
              className={`${s.imageModeBtn} ${imageMode ? s.imageModeBtnActive : ""}`}
              onClick={() => setImageMode((v) => !v)}
              title="Afbeelding genereren"
            >
              🎨 Afbeelding
            </button>
            <button
              className={s.usageBtn}
              onClick={() => setShowUsage(true)}
              title="Tokenverbruik bekijken"
            >
              📊 Gebruik
            </button>
          </div>
        </header>

        {showUsage && <UsageModal getToken={getToken} onClose={() => setShowUsage(false)} />}

        <MessageList messages={messages} loading={loading} loadingStatus={streamStatus} onReply={setReplyingTo} />

        {error && <p className={s.error}>{error}</p>}

        <MessageInput
          onSend={handleSend}
          onAttach={handleAttach}
          attachment={attachment?.name ?? null}
          onRemoveAttachment={() => setAttachment(null)}
          replyingTo={replyingTo}
          onCancelReply={() => setReplyingTo(null)}
          disabled={loading}
        />
      </div>
    </div>
  );
}
