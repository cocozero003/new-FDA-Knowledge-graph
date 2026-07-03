import type {
  AdminNoteSummary,
  AnswerMode,
  AskResponse,
  AuditLogEntry,
  AuthUser,
  DashboardStats,
  GraphResponse,
  NoteDetail,
  NoteMetadataUpdate,
  SearchResult,
  TokenResponse,
} from "../types/api";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");
let accessToken = localStorage.getItem("fda_kg_access_token");

export function setAccessToken(token: string | null) {
  accessToken = token;
  if (token) {
    localStorage.setItem("fda_kg_access_token", token);
  } else {
    localStorage.removeItem("fda_kg_access_token");
  }
}

export function getAccessToken() {
  return accessToken;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const isFormData = init?.body instanceof FormData;
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: {
      ...(isFormData ? {} : { "Content-Type": "application/json" }),
      ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
      ...init?.headers,
    },
    ...init,
  });

  if (!response.ok) {
    let message = `Request failed with ${response.status}`;
    try {
      const payload = (await response.json()) as { detail?: string };
      if (payload.detail) {
        message = payload.detail;
      }
    } catch {
      const text = await response.text();
      if (text) {
        message = text;
      }
    }
    throw new Error(message);
  }

  return response.json() as Promise<T>;
}

export const api = {
  register(email: string, password: string) {
    return request<AuthUser>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
  },
  login(email: string, password: string) {
    return request<TokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
  },
  me() {
    return request<AuthUser>("/auth/me");
  },
  ask(question: string, includeDrafts = false, answerMode: AnswerMode = "extractive") {
    return request<AskResponse>("/ask", {
      method: "POST",
      body: JSON.stringify({ question, include_drafts: includeDrafts, answer_mode: answerMode }),
    });
  },
  search(query: string, includeDrafts = false) {
    const params = new URLSearchParams({ q: query });
    if (includeDrafts) {
      params.set("include_drafts", "true");
    }
    return request<SearchResult[]>(`/search?${params.toString()}`);
  },
  graph(noteTitle: string) {
    return request<GraphResponse>(`/graph/${encodeURIComponent(noteTitle)}`);
  },
  listNotes() {
    return request<AdminNoteSummary[]>("/notes");
  },
  getNote(title: string) {
    return request<NoteDetail>(`/notes/${encodeURIComponent(title)}`);
  },
  uploadNote(file: File) {
    const body = new FormData();
    body.append("file", file);
    return request<AdminNoteSummary>("/notes/upload", { method: "POST", body });
  },
  updateNoteMetadata(title: string, payload: NoteMetadataUpdate) {
    return request<AdminNoteSummary>(`/notes/${encodeURIComponent(title)}/metadata`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },
  approveNote(title: string) {
    return request<AdminNoteSummary>(`/admin/notes/${encodeURIComponent(title)}/approve`, { method: "POST" });
  },
  dashboard() {
    return request<DashboardStats>("/dashboard");
  },
  auditLog() {
    return request<AuditLogEntry[]>("/admin/audit-log");
  },
};
