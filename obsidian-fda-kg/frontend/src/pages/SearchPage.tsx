import { FormEvent, useState } from "react";
import { Link } from "react-router-dom";
import { Search } from "lucide-react";
import { ErrorBanner } from "../components/ErrorBanner";
import { MetadataBadges } from "../components/MetadataBadges";
import { api } from "../lib/api";
import type { SearchResult } from "../types/api";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { Input } from "../components/ui/Input";
import { Spinner } from "../components/ui/Spinner";

export function SearchPage() {
  const [query, setQuery] = useState("");
  const [includeDrafts, setIncludeDrafts] = useState(false);
  const [results, setResults] = useState<SearchResult[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const trimmed = query.trim();
    if (!trimmed) {
      setError("Enter a search query.");
      return;
    }

    setLoading(true);
    setError(null);
    try {
      setResults(await api.search(trimmed, includeDrafts));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to search notes.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="space-y-4">
      <form onSubmit={handleSubmit} className="flex flex-col gap-3 md:flex-row md:items-center">
        <Input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search notes" />
        <label className="flex min-w-36 items-center gap-2 text-sm text-muted-foreground">
          <input
            type="checkbox"
            className="h-4 w-4 rounded border-border"
            checked={includeDrafts}
            onChange={(event) => setIncludeDrafts(event.target.checked)}
          />
          Include drafts
        </label>
        <Button type="submit" disabled={loading} className="md:w-32">
          {loading ? <Spinner /> : <Search className="h-4 w-4" aria-hidden="true" />}
          Search
        </Button>
      </form>

      {error ? <ErrorBanner message={error} /> : null}

      <div className="space-y-3">
        {results.map((result) => (
          <Card key={`${result.title}-${result.path}`} className="p-4">
            <div className="mb-2 flex flex-wrap items-start justify-between gap-2">
              <div>
                <Link to={`/notes/${encodeURIComponent(result.title)}`} className="font-semibold hover:text-primary">
                  {result.title}
                </Link>
                <p className="mt-1 text-xs text-muted-foreground">{result.path}</p>
              </div>
              <div className="flex flex-wrap gap-2">
                {result.retrieval_mode ? <Badge>{result.retrieval_mode}</Badge> : null}
                <Badge tone="blue">score {result.score.toFixed(3)}</Badge>
              </div>
            </div>
            <MetadataBadges
              metadata={result.metadata}
              approvalStatus={String(result.metadata.approval_status ?? "")}
              accessLevel={String(result.metadata.access_level ?? "")}
            />
            <p className="mt-3 text-sm leading-6 text-slate-700">{result.preview}</p>
            {result.line_start && result.line_end ? (
              <div className="mt-3 rounded-md border border-border bg-muted px-3 py-2 text-sm">
                Lines {result.line_start}-{result.line_end}: {result.snippet ?? result.preview}
              </div>
            ) : null}
          </Card>
        ))}
        {!loading && !results.length ? (
          <Card className="p-6 text-sm text-muted-foreground">Search results will appear here.</Card>
        ) : null}
      </div>
    </section>
  );
}
