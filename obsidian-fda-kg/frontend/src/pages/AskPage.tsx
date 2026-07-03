import { FormEvent, useState } from "react";
import { Send } from "lucide-react";
import { api } from "../lib/api";
import type { AnswerMode, AskResponse } from "../types/api";
import { ErrorBanner } from "../components/ErrorBanner";
import { MetadataBadges } from "../components/MetadataBadges";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { Spinner } from "../components/ui/Spinner";
import { Textarea } from "../components/ui/Textarea";

export function AskPage() {
  const [question, setQuestion] = useState("");
  const [includeDrafts, setIncludeDrafts] = useState(false);
  const [answerMode, setAnswerMode] = useState<AnswerMode>("extractive");
  const [response, setResponse] = useState<AskResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const trimmed = question.trim();
    if (!trimmed) {
      setError("Enter a question before asking.");
      return;
    }

    setLoading(true);
    setError(null);
    try {
      setResponse(await api.ask(trimmed, includeDrafts, answerMode));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to ask the backend.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_360px]">
      <section className="space-y-4">
        <form onSubmit={handleSubmit} className="space-y-3">
          <Textarea
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder="Ask about FDA services, required documents, SOPs, or regulatory procedures"
          />
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-3">
              <div className="inline-flex rounded-md border border-border bg-white p-1">
                {(["extractive", "generated"] as const).map((mode) => (
                  <button
                    key={mode}
                    type="button"
                    onClick={() => setAnswerMode(mode)}
                    className={`h-8 rounded px-3 text-sm font-medium transition ${
                      answerMode === mode ? "bg-teal-50 text-primary" : "text-muted-foreground hover:bg-muted"
                    }`}
                  >
                    {mode === "extractive" ? "Extractive" : "Generated"}
                  </button>
                ))}
              </div>
              <label className="flex items-center gap-2 text-sm text-muted-foreground">
                <input
                  type="checkbox"
                  className="h-4 w-4 rounded border-border text-primary"
                  checked={includeDrafts}
                  onChange={(event) => setIncludeDrafts(event.target.checked)}
                />
                Include drafts
              </label>
            </div>
            <Button type="submit" disabled={loading}>
              {loading ? <Spinner /> : <Send className="h-4 w-4" aria-hidden="true" />}
              Ask
            </Button>
          </div>
        </form>

        {error ? <ErrorBanner message={error} /> : null}

        {response ? (
          <Card className="p-4">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-base font-semibold">Answer</h3>
              <div className="flex flex-wrap gap-2">
                <Badge>{response.answer_mode}</Badge>
                <Badge tone="blue">{response.supporting_notes.length} supporting notes</Badge>
              </div>
            </div>
            <pre className="whitespace-pre-wrap break-words text-sm leading-6 text-slate-700">{response.answer}</pre>
          </Card>
        ) : (
          <Card className="p-6 text-sm text-muted-foreground">Ask a question to see a grounded answer with citations.</Card>
        )}
      </section>

      <aside className="space-y-4">
        <Card className="p-4">
          <h3 className="mb-3 text-sm font-semibold">Citations</h3>
          <div className="space-y-3">
            {response?.citations.length ? (
              response.citations.map((citation) => (
                <div key={`${citation.title}-${citation.line_start}`} className="rounded-md border border-border p-3">
                  <div className="mb-1 text-sm font-medium">{citation.title}</div>
                  <div className="mb-2 text-xs text-muted-foreground">
                    Lines {citation.line_start}-{citation.line_end}
                  </div>
                  <p className="text-sm leading-5 text-slate-700">{citation.snippet}</p>
                </div>
              ))
            ) : (
              <p className="text-sm text-muted-foreground">No citations yet.</p>
            )}
          </div>
        </Card>

        <Card className="p-4">
          <h3 className="mb-3 text-sm font-semibold">Related Graph Neighbors</h3>
          <div className="flex flex-wrap gap-2">
            {response?.related_nodes.length ? (
              response.related_nodes.map((node) => <Badge key={node}>{node}</Badge>)
            ) : (
              <p className="text-sm text-muted-foreground">Related notes will appear after an answer.</p>
            )}
          </div>
        </Card>

        <Card className="p-4">
          <h3 className="mb-3 text-sm font-semibold">Supporting Notes</h3>
          <div className="space-y-3">
            {response?.supporting_notes.length ? (
              response.supporting_notes.map((note) => (
                <div key={note.title} className="rounded-md border border-border p-3">
                  <div className="mb-2 flex items-center justify-between gap-2">
                    <div className="text-sm font-medium">{note.title}</div>
                    <Badge>{note.score.toFixed(3)}</Badge>
                  </div>
                  <MetadataBadges metadata={note.metadata} />
                  <div className="mt-2 text-xs text-muted-foreground">
                    {note.chunk_id ? `${note.chunk_id} · ` : null}
                    {note.line_start && note.line_end ? `lines ${note.line_start}-${note.line_end}` : null}
                  </div>
                  <p className="mt-2 text-sm leading-5 text-slate-700">{note.preview}</p>
                </div>
              ))
            ) : (
              <p className="text-sm text-muted-foreground">No supporting notes yet.</p>
            )}
          </div>
        </Card>
      </aside>
    </div>
  );
}
