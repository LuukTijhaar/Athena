export type Role = "user" | "assistant" | "system" | "image";

export interface Source {
  title: string;
  url: string;
  content: string;
}

export interface Message {
  role: Role;
  content: string;
  attachmentName?: string;       // UI-only
  imageUrl?: string;             // UI-only
  replyTo?: { role: Role; content: string }; // UI-only
  sources?: Source[];            // UI-only — web/deep search bronnen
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

export interface Gpt {
  id: string;
  creator_email: string;
  name: string;
  description: string | null;
  instructions: string;
  model: string;
  color: string;
  is_shared: boolean;
  created_at: string;
}

export interface ProjectFile {
  id: string;
  filename: string;
  created_at: string;
}
