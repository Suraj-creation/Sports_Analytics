import { Link } from "@tanstack/react-router";
import { ArrowRight, Check, Play } from "lucide-react";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { Thumb } from "@/features/library/Thumb";
import { clock } from "@/lib/format";
import type { Highlight } from "@/lib/types";
import { useOverview } from "./api";
import { dateLabel, matchNames, processingPercent, strokeLabel } from "./model";
import type { MatchSummary, Overview } from "./types";
import "./product.css";

export function Page({
  title,
  lead,
  actions,
  children,
  className = "",
}: {
  title: string;
  lead?: string;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    heading.current?.focus({ preventScroll: true });
  }, []);
  return (
    <div className={`rally-page ${className}`}>
      <header className="rally-page-heading">
        <div>
          <h1 ref={heading} tabIndex={-1}>
            {title}
          </h1>
          {lead && <p>{lead}</p>}
        </div>
        {actions && <div className="rally-page-actions">{actions}</div>}
      </header>
      {children}
    </div>
  );
}
export function Card({
  title,
  children,
  className = "",
}: {
  title?: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`rally-card ${className}`}>
      {title && <h2>{title}</h2>}
      {children}
    </section>
  );
}
export function Stat({
  value,
  label,
  unit,
  detail,
}: {
  value: number | string | null | undefined;
  label: string;
  unit?: string;
  detail?: string;
}) {
  return (
    <div className={`rally-stat ${value == null ? "rally-missing" : ""}`}>
      <p className="rally-stat-label">{label}</p>
      <p className="rally-figure">
        {typeof value === "number"
          ? value.toLocaleString(undefined, { maximumFractionDigits: 1 })
          : (value ?? "—")}{" "}
        {value != null && unit && <small>{unit}</small>}
      </p>
      {detail && <p className="rally-caption">{detail}</p>}
    </div>
  );
}
export function Empty({ title, children }: { title: string; children: ReactNode }) {
  return (
    <Card title={title} className="rally-empty">
      <div className="rally-muted">{children}</div>
    </Card>
  );
}
export function Catalogue({
  title,
  lead,
  actions,
  children,
}: {
  title: string;
  lead?: string;
  actions?: ReactNode;
  children: (data: Overview) => ReactNode;
}) {
  const query = useOverview();
  return (
    <Page title={title} lead={lead} actions={actions}>
      {query.isPending ? (
        <div className="rally-card rally-loading" role="status" aria-live="polite">
          <p>Loading your recordings…</p>
          <div className="rally-loading-lines" aria-hidden>
            <span />
            <span />
            <span />
          </div>
        </div>
      ) : query.isError && !query.data ? (
        <div className="rally-card" role="alert">
          <h2>We couldn’t load your analytics</h2>
          <p>{query.error.message}</p>
          <button type="button" className="rally-action" onClick={() => query.refetch()}>
            Try again
          </button>
        </div>
      ) : (
        <>
          {query.isRefetchError && (
            <p role="status">Updates are temporarily unavailable. Showing the last saved response.</p>
          )}
          {query.data.scope?.truncated && (
            <p className="rally-caption" role="status">
              Showing the latest {query.data.scope.returned_matches} recordings. Totals, people and progress
              apply to this selection.
            </p>
          )}
          {children(query.data)}
        </>
      )}
    </Page>
  );
}
export function MatchLink({
  id,
  tab = "overview",
  frame,
  children,
  className,
}: {
  id: string;
  tab?: string;
  frame?: number | null;
  children: ReactNode;
  className?: string;
}) {
  return (
    <Link
      to="/matches/$matchId"
      params={{ matchId: id }}
      search={{ tab, ...(frame != null ? { f: frame } : {}) }}
      className={className}
    >
      {children}
    </Link>
  );
}
export function Status({ match }: { match: MatchSummary }) {
  const { session } = match;
  const progress = processingPercent(session.analysed_frames, session.media?.n_frames ?? 0);
  const labels: Record<string, string> = {
    created: "Queued",
    ingesting: "Preparing video",
    ready_to_play: "Ready to analyse",
    analysing: "Analysing",
    analysed: "Analysed",
    failed: "Processing failed",
  };
  return (
    <span className="rally-status" data-status={session.status}>
      {session.status === "analysed" && <Check size={13} aria-hidden />}
      {labels[session.status] ?? session.status}
      {session.status === "analysing" && progress != null ? ` ${progress}%` : ""}
    </span>
  );
}
export function RecordingThumb({ match }: { match: MatchSummary }) {
  const { session } = match;
  const ref = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(() => typeof IntersectionObserver === "undefined");
  useEffect(() => {
    if (visible || !ref.current) return;
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry?.isIntersecting) setVisible(true);
      },
      { rootMargin: "320px" },
    );
    observer.observe(ref.current);
    return () => observer.disconnect();
  }, [visible]);
  return (
    <div ref={ref} className="recording-thumb">
      <Thumb
        sessionId={session.session_id}
        durationS={(session.media?.duration_us ?? 0) / 1e6}
        ready={visible && !!session.media}
      />
      {session.media && <time>{clock(session.media.n_frames, session.media)}</time>}
    </div>
  );
}

export function MatchCard({ match, hero = false }: { match: MatchSummary; hero?: boolean }) {
  const { session, analytics } = match;
  const lastPoint = analytics?.score_timeline.at(-1);
  const id = session.session_id;
  return (
    <Card className={hero ? "rally-match-hero" : "rally-match-card"}>
      <MatchLink id={id} className="rally-match-preview">
        <RecordingThumb match={match} />
        {hero && <span className="preview-label">Latest analysis</span>}
        <span className="preview-play">
          <Play size={18} fill="currentColor" aria-hidden />
          <span className="sr-only">Open recording · {session.title}</span>
        </span>
      </MatchLink>
      <div className="rally-match-content">
        <div className="product-card-heading">
          <div>
            <h2>
              <MatchLink id={id}>{session.title}</MatchLink>
            </h2>
            <p className="rally-muted rally-match-players">{matchNames(session)}</p>
          </div>
          <MatchLink id={id} className="rally-text-action">
            Review match <ArrowRight size={16} aria-hidden />
          </MatchLink>
        </div>
        <div className="rally-match-meta">
          <span>{dateLabel(session.created_at)}</span>
          <span>
            {session.roster?.match_format ? strokeLabel(session.roster.match_format) : "Format unconfirmed"}
          </span>
          <Status match={match} />
          {match.availability.partial && <span>Partial analysis</span>}
          {lastPoint && (
            <MatchLink id={id} frame={lastPoint.frame} tab="rallies" className="rally-inline-link">
              Game {lastPoint.game_no} · P1 {lastPoint.score.P1}–{lastPoint.score.P2} P2 · {lastPoint.winner}{" "}
              point · View evidence
            </MatchLink>
          )}
        </div>
        {analytics ? (
          <div className="rally-stats">
            <MatchLink id={id} tab="rallies">
              <Stat value={analytics.rallies} label="Rallies" />
            </MatchLink>
            <MatchLink id={id} tab="rallies">
              <Stat
                value={analytics.rallies ? analytics.longest_rally_shots : null}
                unit="shots"
                label="Longest"
              />
            </MatchLink>
            <MatchLink id={id} tab="rallies">
              <Stat value={analytics.avg_rally_shots} unit="shots" label="Average" />
            </MatchLink>
            <MatchLink id={id} tab="moments">
              <Stat value={match.highlights.length} label="Moments" />
            </MatchLink>
          </div>
        ) : (
          <p className="rally-muted mt-3">
            {match.availability.reason ||
              session.status_detail ||
              "Analytics will appear when processing is complete."}
          </p>
        )}
      </div>
    </Card>
  );
}

export function MomentRow({ match, highlight }: { match: MatchSummary; highlight: Highlight }) {
  const media = match.session.media;
  return (
    <MatchLink
      id={match.session.session_id}
      tab="moments"
      frame={highlight.frame_start}
      className="rally-moment"
    >
      <span className="rally-play">
        <Play size={18} aria-hidden />
      </span>
      <span>
        <strong>
          Rally {highlight.rally_no} · {highlight.categories.map(strokeLabel).join(" · ") || "Match moment"}
        </strong>
        <span className="rally-caption">
          {match.session.title}
          {media ? ` · ${clock(highlight.frame_start, media)}–${clock(highlight.frame_end, media)}` : ""}
        </span>
      </span>
      <ArrowRight size={16} aria-hidden />
    </MatchLink>
  );
}
