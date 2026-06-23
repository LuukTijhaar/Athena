export type Role = "user" | "assistant" | "system" | "image";

export interface Source {
  title: string;
  url: string;
  content: string;
  score?: number;
}

export interface GeneratedFile {
  name: string;
  data: string;  // base64
  mime: string;
  size: number;
}

export interface AgentStep {
  tool: string;
  args: Record<string, unknown>;
  preview?: string;
}

export interface Message {
  role: Role;
  content: string;
  messageId?: string;            // UI-only — DB id, alleen na laden uit history
  attachmentName?: string;       // UI-only
  imageUrl?: string;             // UI-only
  replyTo?: { role: Role; content: string }; // UI-only
  sources?: Source[];            // UI-only — web/deep search bronnen
  searchQueries?: string[];      // UI-only — gebruikte zoekopdrachten
  files?: GeneratedFile[];       // UI-only — code interpreter gegenereerde bestanden
  options?: string[];            // UI-only — keuze-knoppen [[A | B | C]]
  feedback?: 1 | -1;             // UI-only — gegeven beoordeling
  agentSteps?: AgentStep[];      // UI-only — tool calls bij agent-modus
}

export interface ChatRequest {
  messages: Omit<Message, "attachmentName">[];
  model: string;
  use_rag?: boolean;
  rag_collection?: string;
  attachment_text?: string;
  attachment_name?: string;
  attachment_image?: string;  // base64
  attachment_mime?: string;
  project_id?: string;
  gpt_id?: string;
  use_web_search?: boolean;
  deep_search?: boolean;
  use_code_interpreter?: boolean;
}

export interface ChatResponse {
  message: Message;
  model: string;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
}

export type ModelId =
  | "gemini/gemini-2.0-flash"
  | "claude-sonnet-4-6"
  | "claude-opus-4-7"
  | "gpt-4o";

export interface Conversation {
  id: string;
  title: string;
  project_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface Project {
  id: string;
  name: string;
  color: string;
  context_prompt: string | null;
  created_at: string;
}

export interface ReportPlaceholder {
  key: string;
  label: string;
}

export interface Gpt {
  id: string;
  creator_email: string;
  name: string;
  description: string | null;
  instructions: string;
  model: string;
  color: string;
  is_shared: boolean;
  is_agent: boolean;
  report_placeholders: ReportPlaceholder[];
  report_template: string | null;
  report_template_name: string | null;
  created_at: string;
}

export interface ProjectFile {
  id: string;
  filename: string;
  created_at: string;
}

export interface WorkflowInputDef {
  key: string;
  label: string;
  type: "text" | "file";
}

export interface WorkflowStep {
  id?: string;
  name: string;
  system_prompt: string;
  tools: string[];
  context_files: { filename: string; content: string }[];
}

export interface Workflow {
  id: string;
  creator_email: string;
  name: string;
  description: string | null;
  color: string;
  is_shared: boolean;
  inputs: WorkflowInputDef[];
  steps?: WorkflowStep[];
  created_at: string;
}

export interface WorkflowPayload {
  name: string;
  description?: string;
  color: string;
  is_shared: boolean;
  inputs: WorkflowInputDef[];
  steps: WorkflowStep[];
}

export interface UserProfile {
  user_email: string;
  display_name: string | null;
  field_of_work: string | null;
  hobbies: string | null;
  preferences: string | null;
  writing_style: string | null;
  created_at: string;
  updated_at: string;
}
