export type Metadata = Record<string, string | number | boolean | null | undefined>;

export type SearchResult = {
  note_id?: string | null;
  title: string;
  path: string;
  chunk_id?: string | null;
  score: number;
  preview: string;
  metadata: Metadata;
  line_start?: number;
  line_end?: number;
  snippet?: string;
  retrieval_mode?: string | null;
};

export type Citation = {
  title: string;
  path: string;
  line_start: number;
  line_end: number;
  snippet: string;
};

export type AnswerMode = "extractive" | "generated";

export type AskResponse = {
  question: string;
  answer: string;
  answer_mode: AnswerMode;
  supporting_notes: SearchResult[];
  related_nodes: string[];
  citations: Citation[];
};

export type GraphResponse = {
  node: string;
  neighbors: string[];
  inbound: string[];
};

export type UserRole = "user" | "reviewer" | "admin";

export type AuthUser = {
  id: number;
  email: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
};

export type TokenResponse = {
  access_token: string;
  token_type: "bearer";
  user: AuthUser;
};

export type AdminNoteSummary = {
  id: string;
  title: string;
  path: string;
  approval_status: "draft" | "approved" | "archived" | string;
  access_level: "public" | "internal" | "restricted" | string;
  metadata: Metadata;
  updated_at?: string | null;
};

export type NoteDetail = AdminNoteSummary & {
  content: string;
  links: string[];
  outgoing_links: string[];
  incoming_links: string[];
};

export type NoteMetadataUpdate = {
  approval_status?: string;
  access_level?: string;
  owner_unit?: string;
  type?: string;
};

export type AuditLogEntry = {
  id: number;
  user_email: string;
  action: string;
  note_title: string;
  old_value?: string | null;
  new_value?: string | null;
  timestamp: string;
};

export type DashboardStats = {
  approved_notes: number;
  draft_notes: number;
  archived_notes: number;
  notes_by_owner_unit: Record<string, number>;
  notes_by_access_level: Record<string, number>;
  latest_updated_notes: AdminNoteSummary[];
};
