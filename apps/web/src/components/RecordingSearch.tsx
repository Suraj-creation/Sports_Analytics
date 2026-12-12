import * as Dialog from "@radix-ui/react-dialog";
import { Link } from "@tanstack/react-router";
import { ArrowUpRight, Search, X } from "lucide-react";
import { useEffect, useState } from "react";
import { useOverview } from "@/features/product/api";
import { dateLabel, filterMatches } from "@/features/product/model";

export function RecordingSearch() {
  const [open, setOpen] = useState(false);
  useEffect(() => {
    function shortcut(event: KeyboardEvent) {
      if (!(event.ctrlKey || event.metaKey) || event.key.toLowerCase() !== "k") return;
      if (document.querySelector('[role="dialog"]')) return;
      event.preventDefault();
      setOpen(true);
    }
    window.addEventListener("keydown", shortcut);
    return () => window.removeEventListener("keydown", shortcut);
  }, []);
  return (
    <Dialog.Root open={open} onOpenChange={setOpen}>
      <Dialog.Trigger
        className="rally-search-trigger"
        aria-label="Search recordings"
        aria-keyshortcuts="Control+k Meta+k"
      >
        <Search size={16} aria-hidden />
        <span>Search recordings</span>
        <kbd>{navigator.platform.includes("Mac") ? "⌘ K" : "Ctrl K"}</kbd>
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-black/40" />
        <Dialog.Content className="recording-search" aria-describedby={undefined}>
          <Dialog.Title className="sr-only">Search recordings</Dialog.Title>
          <RecordingResults close={() => setOpen(false)} />
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

function RecordingResults({ close }: { close: () => void }) {
  const { data, isPending, error, refetch } = useOverview();
  const [search, setSearch] = useState("");
  const results = filterMatches(data?.matches ?? [], search, "all");
  return (
    <>
      <div className="recording-search-field">
        <Search size={18} aria-hidden />
        <input
          aria-label="Search by title or player"
          type="search"
          placeholder="Search by title or player"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
        <Dialog.Close aria-label="Close search">
          <X size={18} aria-hidden />
        </Dialog.Close>
      </div>
      <div className="recording-results">
        {isPending ? (
          <p role="status">Loading recordings…</p>
        ) : error && !data ? (
          <button type="button" className="rally-action" onClick={() => void refetch()}>
            Retry search
          </button>
        ) : (
          <>
            <p role="status">
              {results.length
                ? search.trim()
                  ? `${results.length} results`
                  : "Recent recordings"
                : "No recordings found"}
              {data?.scope?.truncated && ` · Searching the latest ${data.scope.returned_matches} recordings`}
            </p>
            {results.slice(0, search.trim() ? results.length : 6).map(({ session }) => (
              <Link
                key={session.session_id}
                to="/matches/$matchId"
                params={{ matchId: session.session_id }}
                onClick={close}
              >
                <span>
                  {session.title}
                  <small>{dateLabel(session.created_at)}</small>
                </span>
                <ArrowUpRight size={16} aria-hidden />
              </Link>
            ))}
          </>
        )}
      </div>
    </>
  );
}
