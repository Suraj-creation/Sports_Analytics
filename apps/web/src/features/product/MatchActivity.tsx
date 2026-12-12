import { Link } from "@tanstack/react-router";
import { ArrowRight, ChartNoAxesColumn, ChevronDown } from "lucide-react";
import { useState } from "react";
import { dateLabel } from "./model";
import type { Overview } from "./types";
import { Card, MatchLink, Stat } from "./ui";

const measures = {
  rallies: { label: "Rallies", unit: "rallies" },
  active_play_s: { label: "Active play", unit: "min" },
  avg_rally_shots: { label: "Rally length", unit: "shots per rally" },
};
type Measure = keyof typeof measures;
type Entry = Overview["progress"]["history"][number];

function reading(entry: Entry, key: Measure) {
  const value = entry[key];
  if (value == null || !Number.isFinite(value)) return null;
  return key === "active_play_s" ? value / 60 : value;
}

const number = (value: number | null) =>
  value?.toLocaleString(undefined, { maximumFractionDigits: 1 }) ?? "—";

function shortDate(date: string) {
  const value = new Date(date);
  return Number.isFinite(value.getTime())
    ? value.toLocaleDateString(undefined, { day: "numeric", month: "short" })
    : "—";
}

/** History is chronological. Keep totals for the full catalogue even in the compact view. */
export function MatchActivity({
  progress,
  compact = false,
}: {
  progress: Overview["progress"];
  compact?: boolean;
}) {
  const [metric, setMetric] = useState<Measure>(compact ? "rallies" : "avg_rally_shots");
  const [inspecting, setInspecting] = useState<string>();
  const history = compact ? progress.history.slice(-12) : progress.history;
  const values = history.map((entry) => reading(entry, metric));
  const peak = Math.max(0, ...values.map((value) => value ?? 0));
  const increment = peak > 20 ? 5 : peak > 4 ? 1 : 0.25;
  const step = Math.max(1, Math.ceil(peak / 4 / increment) * increment);
  const current = history.find((entry) => entry.session_id === inspecting) ?? history.at(-1);
  const value = current && reading(current, metric);
  const { unit, label } = measures[metric];
  return (
    <Card className="activity-card">
      <div className="rally-section-heading">
        <h2>Match activity</h2>
        <div className="activity-measure">
          <ChartNoAxesColumn size={16} aria-hidden />
          <select
            aria-label="Chart metric"
            value={metric}
            onChange={(e) => setMetric(e.target.value as Measure)}
          >
            {Object.entries(measures).map(([key, item]) => (
              <option value={key} key={key}>
                {item.label}
              </option>
            ))}
          </select>
          <ChevronDown size={14} aria-hidden />
        </div>
      </div>
      <section aria-label="Completed analysis totals" className="rally-stats activity-totals">
        <Stat value={progress.analysed_matches} label="Analysed matches" />
        <Stat value={progress.total_rallies} label="Counted rallies" />
        <Stat
          value={progress.analysed_matches ? progress.active_play_s / 60 : null}
          unit="min"
          label="Active play"
        />
      </section>
      {current && values.some((v) => v !== null) ? (
        <figure aria-label={`${label} by recording, oldest first`} className="activity-figure">
          <div className="activity-grid">
            <div className="activity-scale" aria-hidden>
              {[4, 3, 2, 1, 0].map((tick) => (
                <span key={tick}>{tick * step}</span>
              ))}
            </div>
            <div
              className="activity-plot"
              onMouseLeave={() => setInspecting(undefined)}
              onBlur={(event) => {
                if (!event.currentTarget.contains(event.relatedTarget)) setInspecting(undefined);
              }}
            >
              {history.map((entry, index) => {
                const measure = values[index] ?? null;
                const active = current === entry;
                return (
                  <div
                    key={entry.session_id}
                    className={active ? "is-inspected" : ""}
                    onMouseEnter={() => setInspecting(entry.session_id)}
                    onFocus={() => setInspecting(entry.session_id)}
                  >
                    <MatchLink id={entry.session_id} tab="rallies">
                      <span className="sr-only">
                        {dateLabel(entry.created_at)},{" "}
                        {measure == null ? `${label} unavailable` : `${number(measure)} ${unit}`}. Review
                        rallies
                      </span>
                      {measure == null || measure === 0 ? (
                        <span aria-hidden className="activity-missing">
                          {number(measure)}
                        </span>
                      ) : (
                        <span
                          aria-hidden
                          className="activity-bar"
                          style={{ height: `${(measure / (step * 4)) * 100}%` }}
                        />
                      )}
                      <small aria-hidden>{shortDate(entry.created_at)}</small>
                    </MatchLink>
                  </div>
                );
              })}
            </div>
          </div>
          <figcaption>
            <span>
              {dateLabel(current.created_at)}
              <strong>{value == null ? "Unavailable" : `${number(value)} ${unit}`}</strong>
            </span>
            {compact && (
              <Link to="/progress" className="rally-text-action">
                View progress <ArrowRight size={15} aria-hidden />
              </Link>
            )}
          </figcaption>
        </figure>
      ) : (
        <div>
          <p className="rally-muted">No completed recordings with {label.toLowerCase()} to compare yet.</p>
          {compact && (
            <Link to="/progress" className="rally-text-action">
              View progress <ArrowRight size={15} aria-hidden />
            </Link>
          )}
        </div>
      )}
      {compact && progress.history.length > history.length && (
        <p className="rally-caption">Chart shows the last 12 matches. Totals cover all completed analyses.</p>
      )}
    </Card>
  );
}
