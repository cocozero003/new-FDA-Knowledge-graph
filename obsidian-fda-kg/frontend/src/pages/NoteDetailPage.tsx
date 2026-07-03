import { FormEvent, useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import { Link, useParams } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { ErrorBanner } from "../components/ErrorBanner";
import { MetadataBadges } from "../components/MetadataBadges";
import { api } from "../lib/api";
import type { NoteDetail, NoteMetadataUpdate } from "../types/api";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { Input } from "../components/ui/Input";
import { Spinner } from "../components/ui/Spinner";

export function NoteDetailPage() {
  const { noteTitle = "" } = useParams();
  const { user } = useAuth();
  const [note, setNote] = useState<NoteDetail | null>(null);
  const [form, setForm] = useState<NoteMetadataUpdate>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const title = decodeURIComponent(noteTitle);
    setLoading(true);
    api
      .getNote(title)
      .then((data) => {
        setNote(data);
        setForm({
          approval_status: data.approval_status,
          access_level: data.access_level,
          owner_unit: String(data.metadata.owner_unit ?? ""),
          type: String(data.metadata.type ?? ""),
        });
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Unable to load note."))
      .finally(() => setLoading(false));
  }, [noteTitle]);

  async function saveMetadata(event: FormEvent) {
    event.preventDefault();
    if (!note) return;
    setSaving(true);
    setError(null);
    try {
      const updated = await api.updateNoteMetadata(note.title, form);
      setNote({ ...note, ...updated });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to update metadata.");
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return (
      <div className="flex items-center gap-2 text-sm text-muted-foreground">
        <Spinner />
        Loading note
      </div>
    );
  }

  if (error && !note) {
    return <ErrorBanner message={error} />;
  }

  if (!note) {
    return null;
  }

  return (
    <section className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_360px]">
      <div className="space-y-4">
        <Card className="p-4">
          <div className="mb-3 flex flex-wrap items-start justify-between gap-3">
            <div>
              <h2 className="text-xl font-semibold">{note.title}</h2>
              <p className="mt-1 break-all text-xs text-muted-foreground">{note.path}</p>
            </div>
            <MetadataBadges metadata={note.metadata} approvalStatus={note.approval_status} accessLevel={note.access_level} />
          </div>
          <div className="prose prose-sm max-w-none">
            <ReactMarkdown>{note.content}</ReactMarkdown>
          </div>
        </Card>
      </div>

      <aside className="space-y-4">
        {error ? <ErrorBanner message={error} /> : null}

        <Card className="p-4">
          <h3 className="mb-3 text-sm font-semibold">Metadata</h3>
          <div className="flex flex-wrap gap-2">
            {Object.entries(note.metadata).map(([key, value]) => (
              <Badge key={key}>{`${key}: ${String(value)}`}</Badge>
            ))}
          </div>
        </Card>

        <Card className="p-4">
          <h3 className="mb-3 text-sm font-semibold">Outgoing Wiki Links</h3>
          <LinkList links={note.outgoing_links} />
        </Card>

        <Card className="p-4">
          <h3 className="mb-3 text-sm font-semibold">Incoming Backlinks</h3>
          <LinkList links={note.incoming_links} />
        </Card>

        {user?.role === "admin" ? (
          <Card className="p-4">
            <h3 className="mb-3 text-sm font-semibold">Edit Metadata</h3>
            <form className="space-y-3" onSubmit={saveMetadata}>
              <select
                value={form.approval_status ?? ""}
                onChange={(event) => setForm((current) => ({ ...current, approval_status: event.target.value }))}
                className="h-10 w-full rounded-md border border-border bg-white px-3 text-sm"
              >
                <option value="draft">draft</option>
                <option value="approved">approved</option>
                <option value="archived">archived</option>
              </select>
              <select
                value={form.access_level ?? ""}
                onChange={(event) => setForm((current) => ({ ...current, access_level: event.target.value }))}
                className="h-10 w-full rounded-md border border-border bg-white px-3 text-sm"
              >
                <option value="public">public</option>
                <option value="internal">internal</option>
                <option value="restricted">restricted</option>
              </select>
              <Input
                value={form.owner_unit ?? ""}
                onChange={(event) => setForm((current) => ({ ...current, owner_unit: event.target.value }))}
                placeholder="Owner unit"
              />
              <Input
                value={form.type ?? ""}
                onChange={(event) => setForm((current) => ({ ...current, type: event.target.value }))}
                placeholder="Type"
              />
              <Button type="submit" disabled={saving}>
                {saving ? <Spinner /> : null}
                Save Metadata
              </Button>
            </form>
          </Card>
        ) : null}
      </aside>
    </section>
  );
}

function LinkList({ links }: { links: string[] }) {
  if (!links.length) {
    return <p className="text-sm text-muted-foreground">None</p>;
  }
  return (
    <div className="flex flex-wrap gap-2">
      {links.map((link) => (
        <Link key={link} to={`/notes/${encodeURIComponent(link)}`}>
          <Badge>{link}</Badge>
        </Link>
      ))}
    </div>
  );
}
