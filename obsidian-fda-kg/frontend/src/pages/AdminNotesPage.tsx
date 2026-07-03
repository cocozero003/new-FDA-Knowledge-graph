import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Check, RefreshCw, Upload } from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { ErrorBanner } from "../components/ErrorBanner";
import { MetadataBadges } from "../components/MetadataBadges";
import { api } from "../lib/api";
import type { AdminNoteSummary, AuditLogEntry } from "../types/api";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { Spinner } from "../components/ui/Spinner";

const filters = ["all", "draft", "approved", "archived"] as const;

export function AdminNotesPage() {
  const { user } = useAuth();
  const [notes, setNotes] = useState<AdminNoteSummary[]>([]);
  const [auditLog, setAuditLog] = useState<AuditLogEntry[]>([]);
  const [filter, setFilter] = useState<(typeof filters)[number]>("all");
  const [loading, setLoading] = useState(true);
  const [approving, setApproving] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void loadNotes();
  }, []);

  async function loadNotes() {
    setLoading(true);
    setError(null);
    try {
      setNotes(await api.listNotes());
      setAuditLog(await api.auditLog());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load admin notes.");
    } finally {
      setLoading(false);
    }
  }

  async function approve(title: string) {
    setApproving(title);
    setError(null);
    try {
      const updated = await api.approveNote(title);
      setNotes((current) => current.map((note) => (note.title === title ? updated : note)));
      setAuditLog(await api.auditLog());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to approve note.");
    } finally {
      setApproving(null);
    }
  }

  async function uploadNote() {
    if (!selectedFile) {
      setError("Choose a Markdown file first.");
      return;
    }
    setUploading(true);
    setError(null);
    try {
      const uploaded = await api.uploadNote(selectedFile);
      setNotes((current) => {
        const existing = current.some((note) => note.title === uploaded.title);
        return existing ? current.map((note) => (note.title === uploaded.title ? uploaded : note)) : [uploaded, ...current];
      });
      setAuditLog(await api.auditLog());
      setSelectedFile(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to upload note.");
    } finally {
      setUploading(false);
    }
  }

  const filteredNotes = useMemo(() => {
    if (filter === "all") return notes;
    return notes.filter((note) => note.approval_status === filter);
  }, [filter, notes]);

  return (
    <section className="space-y-4">
      <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
        <div className="flex flex-wrap gap-2">
          {filters.map((item) => (
            <button
              key={item}
              type="button"
              onClick={() => setFilter(item)}
              className={`h-9 rounded-md border px-3 text-sm font-medium transition ${
                filter === item
                  ? "border-primary bg-teal-50 text-primary"
                  : "border-border bg-white text-muted-foreground hover:bg-muted hover:text-foreground"
              }`}
            >
              {item}
            </button>
          ))}
        </div>
        <Button type="button" variant="secondary" onClick={loadNotes} disabled={loading}>
          {loading ? <Spinner /> : <RefreshCw className="h-4 w-4" aria-hidden="true" />}
          Refresh
        </Button>
      </div>

      {error ? <ErrorBanner message={error} /> : null}

      <Card className="p-4">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div>
            <h3 className="text-sm font-semibold">Upload Markdown Note</h3>
            <p className="mt-1 text-sm text-muted-foreground">Reviewer uploads are saved as drafts.</p>
          </div>
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <input
              type="file"
              accept=".md,text/markdown,text/plain"
              onChange={(event) => setSelectedFile(event.target.files?.[0] ?? null)}
              className="text-sm"
            />
            <Button type="button" onClick={uploadNote} disabled={uploading}>
              {uploading ? <Spinner /> : <Upload className="h-4 w-4" aria-hidden="true" />}
              Upload
            </Button>
          </div>
        </div>
      </Card>

      <div className="grid gap-3">
        {filteredNotes.map((note) => (
          <Card key={note.title} className="p-4">
            <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
              <div className="min-w-0 space-y-2">
                <div>
                  <Link to={`/notes/${encodeURIComponent(note.title)}`} className="font-semibold hover:text-primary">
                    {note.title}
                  </Link>
                  <p className="mt-1 break-all text-xs text-muted-foreground">{note.path}</p>
                </div>
                <MetadataBadges
                  metadata={note.metadata}
                  approvalStatus={note.approval_status}
                  accessLevel={note.access_level}
                />
                <div className="flex flex-wrap gap-2">
                  {Object.entries(note.metadata).map(([key, value]) => (
                    <Badge key={key}>{`${key}: ${String(value)}`}</Badge>
                  ))}
                </div>
              </div>
              {user?.role === "admin" && note.approval_status === "draft" ? (
                <Button type="button" onClick={() => approve(note.title)} disabled={approving === note.title}>
                  {approving === note.title ? <Spinner /> : <Check className="h-4 w-4" aria-hidden="true" />}
                  Approve
                </Button>
              ) : null}
            </div>
          </Card>
        ))}
        {!loading && !filteredNotes.length ? (
          <Card className="p-6 text-sm text-muted-foreground">No notes match this filter.</Card>
        ) : null}
      </div>

      <Card className="p-4">
        <h3 className="mb-3 text-sm font-semibold">Audit Log</h3>
        <div className="space-y-2">
          {auditLog.slice(0, 8).map((entry) => (
            <div key={entry.id} className="rounded-md border border-border px-3 py-2 text-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-medium">{entry.action}</span>
                <span className="text-xs text-muted-foreground">{new Date(entry.timestamp).toLocaleString()}</span>
              </div>
              <div className="mt-1 text-muted-foreground">
                {entry.user_email} - {entry.note_title}
              </div>
            </div>
          ))}
          {!auditLog.length ? <p className="text-sm text-muted-foreground">No audit entries yet.</p> : null}
        </div>
      </Card>
    </section>
  );
}
