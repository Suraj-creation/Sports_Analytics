import { Activity, ListVideo, Play } from "lucide-react";
import { memo, useMemo, useState } from "react";
import { evidenceRallies } from "@/features/analytics/evidence";
import { playEventEvidence } from "@/features/player/clip";
import { clock, rallyLabel } from "@/lib/format";
import type { Session } from "@/lib/types";
import { usePlayback } from "@/stores/playback";
import { useSession } from "@/stores/session";
import { LiveFeed } from "./LiveFeed";

/** The index covers the recording. Only the feed is limited to events at the playhead. */
export const RallyNavigator = memo(function RallyNavigator({ session }: { session: Session }) {
  const [feed, setFeed] = useState(false);
  const [longest, setLongest] = useState(false);
  const events = useSession((s) => s.events);
  const version = useSession((s) => s.eventsVersion);
  const selection = usePlayback((s) => s.selection);
  // biome-ignore lint/correctness/useExhaustiveDependencies: event log updates in place.
  const rows = useMemo(
    () =>
      evidenceRallies(events).map((row, index) => ({
        ...row,
        ordinal: index + 1,
      })),
    [events, version],
  );
  const ordered = useMemo(
    () => (longest ? [...rows].sort((a, b) => (b.shotCount ?? -1) - (a.shotCount ?? -1)) : rows),
    [rows, longest],
  );
  const active = usePlayback((s) => rows.find((r) => r.start <= s.frame && r.end >= s.frame)?.id);
  const maximum = Math.max(1, ...rows.map((r) => r.shotCount ?? 0));

  return (
    <aside className="rally-navigator" aria-label="Recording events">
      <div className="navigator-switch">
        <button type="button" aria-pressed={!feed} onClick={() => setFeed(false)}>
          <ListVideo size={17} aria-hidden /> Rally index
        </button>
        <button type="button" aria-pressed={feed} onClick={() => setFeed(true)}>
          <Activity size={16} aria-hidden /> Live feed
        </button>
      </div>
      {feed ? (
        <div className="navigator-feed">
          <p>Events up to the playhead</p>
          <LiveFeed session={session} />
        </div>
      ) : rows.length ? (
        <>
          <div className="navigator-order">
            <span>
              {rows.length} {rows.length === 1 ? "exchange" : "exchanges"}
            </span>
            <select
              aria-label="Order exchanges"
              value={longest ? "shots" : "time"}
              onChange={(e) => setLongest(e.target.value === "shots")}
            >
              <option value="time">By time</option>
              <option value="shots">Most shots</option>
            </select>
          </div>
          <ol className="navigator-list" aria-label="Rally candidates">
            {ordered.map(({ id, event, ordinal, official, start, shotCount }) => {
              const label = rallyLabel(event.payload.rally_no, official, ordinal);
              return (
                <li key={id}>
                  <button
                    type="button"
                    aria-current={id === active ? "time" : undefined}
                    data-selected={id === selection?.eventId}
                    onClick={() => playEventEvidence(event, session.media, ordinal)}
                  >
                    <Play size={15} aria-hidden />
                    <span className="navigator-label">
                      <strong>{label}</strong>
                      <small>
                        {clock(start, session.media)} ·{" "}
                        {event.status === "human_verified" ? "Reviewed" : event.band}
                      </small>
                    </span>
                    <span className="navigator-length">
                      {shotCount == null
                        ? "Shots unknown"
                        : `${shotCount} ${shotCount === 1 ? "shot" : "shots"}`}
                      {shotCount != null && (
                        <span aria-hidden>
                          <i style={{ width: `${(100 * shotCount) / maximum}%` }} />
                        </span>
                      )}
                    </span>
                  </button>
                </li>
              );
            })}
          </ol>
        </>
      ) : (
        <p className="navigator-empty">
          No rally candidates yet. Recorded exchanges will appear here as events arrive.
        </p>
      )}
    </aside>
  );
});
