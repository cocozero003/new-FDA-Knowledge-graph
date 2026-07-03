import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../lib/api";
import type { DashboardStats } from "../types/api";
import { ErrorBanner } from "../components/ErrorBanner";
import { Badge } from "../components/ui/Badge";
import { Card } from "../components/ui/Card";
import { Spinner } from "../components/ui/Spinner";

export function DashboardPage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .dashboard()
      .then(setStats)
      .catch((err) => setError(err instanceof Error ? err.message : "Unable to load dashboard."))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="flex items-center gap-2 text-sm text-muted-foreground">
        <Spinner />
        Loading dashboard
      </div>
    );
  }

  if (error) {
    return <ErrorBanner message={error} />;
  }

  if (!stats) {
    return null;
  }

  return (
    <section className="space-y-4">
      <div className="grid gap-3 md:grid-cols-3">
        <Metric label="Approved" value={stats.approved_notes} tone="green" />
        <Metric label="Draft" value={stats.draft_notes} tone="yellow" />
        <Metric label="Archived" value={stats.archived_notes} tone="red" />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Breakdown title="Notes by Owner Unit" data={stats.notes_by_owner_unit} />
        <Breakdown title="Notes by Access Level" data={stats.notes_by_access_level} />
      </div>

      <Card className="p-4">
        <h3 className="mb-3 text-sm font-semibold">Latest Updated Notes</h3>
        <div className="space-y-2">
          {stats.latest_updated_notes.map((note) => (
            <Link
              key={note.title}
              to={`/notes/${encodeURIComponent(note.title)}`}
              className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border px-3 py-2 text-sm transition hover:bg-muted"
            >
              <span className="font-medium">{note.title}</span>
              <div className="flex flex-wrap gap-2">
                <Badge>{note.approval_status}</Badge>
                <Badge tone="blue">{note.access_level}</Badge>
              </div>
            </Link>
          ))}
        </div>
      </Card>
    </section>
  );
}

function Metric({ label, value, tone }: { label: string; value: number; tone: "green" | "yellow" | "red" }) {
  return (
    <Card className="p-4">
      <div className="text-sm text-muted-foreground">{label}</div>
      <div className="mt-2 flex items-center justify-between">
        <div className="text-3xl font-semibold">{value}</div>
        <Badge tone={tone}>{label.toLowerCase()}</Badge>
      </div>
    </Card>
  );
}

function Breakdown({ title, data }: { title: string; data: Record<string, number> }) {
  return (
    <Card className="p-4">
      <h3 className="mb-3 text-sm font-semibold">{title}</h3>
      <div className="space-y-2">
        {Object.entries(data).map(([key, value]) => (
          <div key={key} className="flex items-center justify-between gap-3 text-sm">
            <span className="truncate text-muted-foreground">{key}</span>
            <Badge>{value}</Badge>
          </div>
        ))}
      </div>
    </Card>
  );
}
