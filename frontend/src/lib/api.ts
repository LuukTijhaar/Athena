import type { ChatRequest, ChatResponse, Conversation, GeneratedFile, Gpt, Message, Project, ProjectFile, ReportPlaceholder, Source, UserProfile, Workflow, WorkflowPayload } from "@/types/chat";

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function fetchWithAuth<T>(
  path: string,
  token: string,
  init?: RequestInit,
): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
      ...init?.headers,
    },
  });

  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`${res.status}: ${detail}`);
  }

  return res.json() as Promise<T>;
}

export async function sendChat(
  token: string,
  body: ChatRequest,
): Promise<ChatResponse> {
  return fetchWithAuth<ChatResponse>("/chat", token, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function streamChat(
  token: string,
  body: ChatRequest,
  onChunk: (content: string) => void,
  onStatus?: (status: string | null) => void,
  onToolCall?: (code: string) => void,
  onToolResult?: (stdout: string, stderr: string, fileNames: string[]) => void,
  onSearchQueries?: (queries: string[]) => void,
  onAgentToolStart?: (tool: string, args: Record<string, unknown>) => void,
  onAgentToolDone?: (tool: string, preview: string) => void,
): Promise<{ model: string; input_tokens: number; output_tokens: number; cost_usd: number; sources: Source[]; files: GeneratedFile[] }> {
  const res = await fetch(`${BASE}/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify(body),
  });

  if (!res.ok) throw new Error(`${res.status}: ${await res.text()}`);
  if (!res.body) throw new Error("No response body");

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let finalStats = { model: body.model, input_tokens: 0, output_tokens: 0, cost_usd: 0, sources: [] as Source[], files: [] as GeneratedFile[] };

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";

    for (const line of lines) {
      const trimmed = line.trim();
      if (!trimmed.startsWith("data: ")) continue;
      try {
        const data = JSON.parse(trimmed.slice(6));
        if (data.error) throw new Error(data.error);
        if (data.done) {
          finalStats = { model: data.model, input_tokens: data.input_tokens, output_tokens: data.output_tokens, cost_usd: data.cost_usd, sources: data.sources ?? [], files: data.files ?? [] };
        } else if (data.search_queries) {
          onSearchQueries?.(data.search_queries);
        } else if (data.status) {
          onStatus?.(data.status);
        } else if (data.tool_call) {
          onToolCall?.(data.tool_call.code ?? "");
        } else if (data.tool_result) {
          onToolResult?.(data.tool_result.stdout ?? "", data.tool_result.stderr ?? "", data.tool_result.files ?? []);
        } else if (data.agent_tool_start) {
          onAgentToolStart?.(data.agent_tool_start, data.args ?? {});
        } else if (data.agent_tool_done) {
          onAgentToolDone?.(data.agent_tool_done, data.preview ?? "");
        } else if (data.content) {
          onStatus?.(null); // wis status zodra eerste token binnenkomt
          onChunk(data.content);
        }
      } catch (e) {
        if (e instanceof SyntaxError) continue;
        throw e;
      }
    }
  }

  return finalStats;
}

export async function listConversations(token: string, projectId?: string): Promise<Conversation[]> {
  const qs = projectId ? `?project_id=${projectId}` : "";
  return fetchWithAuth<Conversation[]>(`/conversations${qs}`, token);
}

export async function listProjects(token: string): Promise<Project[]> {
  return fetchWithAuth("/projects", token);
}

export async function createProject(token: string, name: string, color: string): Promise<Project> {
  return fetchWithAuth("/projects", token, {
    method: "POST",
    body: JSON.stringify({ name, color }),
  });
}

export async function updateProject(
  token: string,
  id: string,
  patch: { name?: string; color?: string; context_prompt?: string | null },
): Promise<Project> {
  return fetchWithAuth(`/projects/${id}`, token, {
    method: "PATCH",
    body: JSON.stringify(patch),
  });
}

export async function deleteProject(token: string, id: string): Promise<void> {
  await fetchWithAuth(`/projects/${id}`, token, { method: "DELETE" });
}

export async function listProjectFiles(token: string, projectId: string): Promise<ProjectFile[]> {
  return fetchWithAuth(`/projects/${projectId}/files`, token);
}

export async function uploadProjectFile(token: string, projectId: string, file: File): Promise<ProjectFile> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${BASE}/projects/${projectId}/files`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: form,
  });
  if (!res.ok) throw new Error(`${res.status}: ${await res.text()}`);
  return res.json();
}

export async function deleteProjectFile(token: string, projectId: string, fileId: string): Promise<void> {
  await fetchWithAuth(`/projects/${projectId}/files/${fileId}`, token, { method: "DELETE" });
}

export async function getConversation(
  token: string,
  id: string,
): Promise<{ id: string; title: string; messages: { id: string; role: string; content: string }[] }> {
  return fetchWithAuth(`/conversations/${id}`, token);
}

export async function generateConversationTitle(token: string, conversationId: string): Promise<Conversation> {
  return fetchWithAuth(`/conversations/${conversationId}/generate-title`, token, { method: "POST" });
}

export async function submitFeedback(
  token: string,
  conversationId: string,
  messageId: string,
  rating: 1 | -1,
): Promise<void> {
  await fetchWithAuth(`/conversations/${conversationId}/messages/${messageId}/feedback`, token, {
    method: "POST",
    body: JSON.stringify({ rating }),
  });
}

export async function saveConversation(
  token: string,
  body: {
    conversation_id?: string;
    title: string;
    messages: { role: string; content: string }[];
    model?: string;
    project_id?: string | null;
  },
): Promise<Conversation> {
  return fetchWithAuth<Conversation>("/conversations", token, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function deleteConversation(token: string, id: string): Promise<void> {
  await fetchWithAuth(`/conversations/${id}`, token, { method: "DELETE" });
}

export async function generateImage(
  token: string,
  prompt: string,
  contextMessages?: { role: string; content: string }[],
): Promise<{ url: string; prompt: string; revised_prompt: string; model: string }> {
  return fetchWithAuth("/image", token, {
    method: "POST",
    body: JSON.stringify({ prompt, model: "gpt-image-1", context_messages: contextMessages }),
  });
}

export async function extractDocument(
  token: string,
  file: File,
): Promise<{ filename: string; text: string }> {
  const form = new FormData();
  form.append("file", file);

  const res = await fetch(`${BASE}/documents/extract`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: form,
  });

  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`${res.status}: ${detail}`);
  }

  return res.json();
}

export async function uploadDocument(
  token: string,
  file: File,
  collection = "BindKennisbank",
): Promise<{ chunks_indexed: number; source: string; collection: string }> {
  const form = new FormData();
  form.append("file", file);
  form.append("collection", collection);

  const res = await fetch(`${BASE}/documents/upload`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: form,
  });

  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`${res.status}: ${detail}`);
  }

  return res.json();
}

export interface ModelStats {
  model: string;
  calls: number;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
}

export interface UsageSummary {
  period_start: string;
  period_end: string;
  total_calls: number;
  total_input_tokens: number;
  total_output_tokens: number;
  total_cost_usd: number;
  by_model: ModelStats[];
}

export async function listGpts(token: string): Promise<Gpt[]> {
  return fetchWithAuth("/gpts", token);
}

export async function createGpt(token: string, body: Omit<Gpt, "id" | "creator_email" | "created_at">): Promise<Gpt> {
  return fetchWithAuth("/gpts", token, { method: "POST", body: JSON.stringify(body) });
}

export async function updateGpt(token: string, id: string, body: Partial<Omit<Gpt, "id" | "creator_email" | "created_at">>): Promise<Gpt> {
  return fetchWithAuth(`/gpts/${id}`, token, { method: "PATCH", body: JSON.stringify(body) });
}

export async function deleteGpt(token: string, id: string): Promise<void> {
  await fetchWithAuth(`/gpts/${id}`, token, { method: "DELETE" });
}

export async function exportGptReport(
  token: string,
  gptId: string,
  messages: Message[],
  model: string,
): Promise<{ docx_base64: string; filename: string }> {
  const body = {
    messages: messages
      .filter((m) => m.role === "user" || m.role === "assistant")
      .map((m) => ({ role: m.role, content: m.content })),
    model,
  };
  return fetchWithAuth(`/gpts/${gptId}/export-report`, token, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function getMyUsage(token: string, period: "week" | "month" | "year" | "all" = "month"): Promise<UsageSummary> {
  return fetchWithAuth(`/usage/me?period=${period}`, token);
}

export async function getMyProfile(token: string): Promise<UserProfile> {
  return fetchWithAuth("/profile/me", token);
}

export async function updateMyProfile(
  token: string,
  body: Partial<Pick<UserProfile, "display_name" | "field_of_work" | "hobbies" | "preferences" | "writing_style">>,
): Promise<UserProfile> {
  return fetchWithAuth("/profile/me", token, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
}

// ── Admin ────────────────────────────────────────────────────────────────────

export interface AdminUserUsage {
  user_email: string;
  calls: number;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
  by_model: { model: string; calls: number; input_tokens: number; output_tokens: number; cost_usd: number }[];
}

export interface AdminUsageSummary {
  period: string;
  total_cost_usd: number;
  total_calls: number;
  users: AdminUserUsage[];
}

export interface AdminSettings {
  settings: Record<string, string>;
  defaults: Record<string, string>;
}

export interface AdminFeedbackStats {
  total: number;
  positive: number;
  negative: number;
  score_pct: number;
}

export interface AdminFeedbackItem {
  message_id: string;
  user_email: string;
  rating: number;
  content_snippet: string;
  created_at: string;
}

export interface AdminFeedbackSummary {
  stats: AdminFeedbackStats;
  recent_negative: AdminFeedbackItem[];
}

export async function getAdminFeedback(token: string, period = "month"): Promise<AdminFeedbackSummary> {
  return fetchWithAuth(`/admin/feedback?period=${period}`, token);
}

export async function getMyAdminRole(token: string): Promise<"gebruiker" | "management" | "admin"> {
  const r = await fetchWithAuth<{ role: string }>("/admin/me", token);
  return r.role as "gebruiker" | "management" | "admin";
}

export async function getAdminUsage(token: string, period = "month"): Promise<AdminUsageSummary> {
  return fetchWithAuth(`/admin/usage?period=${period}`, token);
}

export async function getAdminSettings(token: string): Promise<AdminSettings> {
  return fetchWithAuth("/admin/settings", token);
}

export async function updateAdminSettings(token: string, updates: Record<string, string>): Promise<AdminSettings> {
  return fetchWithAuth("/admin/settings", token, {
    method: "PATCH",
    body: JSON.stringify({ settings: updates }),
  });
}

export interface AdminUser {
  user_email: string;
  display_name: string | null;
  role: "gebruiker" | "management" | "admin";
}

export async function getAdminUsers(token: string): Promise<AdminUser[]> {
  return fetchWithAuth("/admin/users", token);
}

export async function setUserRole(token: string, email: string, role: string): Promise<AdminUser> {
  return fetchWithAuth(`/admin/users/${encodeURIComponent(email)}/role`, token, {
    method: "PATCH",
    body: JSON.stringify({ role }),
  });
}

// ── Workflows ─────────────────────────────────────────────────────────────────

export async function listWorkflows(token: string): Promise<Workflow[]> {
  return fetchWithAuth("/workflows", token);
}

export async function createWorkflow(token: string, body: WorkflowPayload): Promise<Workflow> {
  return fetchWithAuth("/workflows", token, { method: "POST", body: JSON.stringify(body) });
}

export async function getWorkflow(token: string, id: string): Promise<Workflow> {
  return fetchWithAuth(`/workflows/${id}`, token);
}

export async function updateWorkflow(token: string, id: string, body: WorkflowPayload): Promise<Workflow> {
  return fetchWithAuth(`/workflows/${id}`, token, { method: "PATCH", body: JSON.stringify(body) });
}

export async function deleteWorkflow(token: string, id: string): Promise<void> {
  await fetchWithAuth(`/workflows/${id}`, token, { method: "DELETE" });
}

export async function runWorkflow(
  token: string,
  workflowId: string,
  body: { inputs: Record<string, string>; model: string },
  onStepStart: (step: number, name: string, total: number) => void,
  onChunk: (content: string) => void,
  onStepDone: (step: number) => void,
): Promise<void> {
  const res = await fetch(`${BASE}/workflows/${workflowId}/run`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`${res.status}: ${await res.text()}`);
  if (!res.body) throw new Error("No response body");

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";

    for (const line of lines) {
      const trimmed = line.trim();
      if (!trimmed.startsWith("data: ")) continue;
      try {
        const data = JSON.parse(trimmed.slice(6));
        if (data.error) throw new Error(data.error);
        if (data.step_start !== undefined) onStepStart(data.step_start, data.name, data.total);
        else if (data.content) onChunk(data.content);
        else if (data.step_done !== undefined) onStepDone(data.step_done);
      } catch (e) {
        if (e instanceof SyntaxError) continue;
        throw e;
      }
    }
  }
}

export async function searchDocuments(
  token: string,
  query: string,
  collection = "BindKennisbank",
): Promise<{ results: Array<{ content: string; source: string; score: number }> }> {
  return fetchWithAuth("/documents/search", token, {
    method: "POST",
    body: JSON.stringify({ query, collection, limit: 5 }),
  });
}
