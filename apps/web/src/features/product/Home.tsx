import { Link } from "@tanstack/react-router";
import { ArrowRight, ChevronRight, Trophy } from "lucide-react";
import { MatchActivity } from "./MatchActivity";
import { dateLabel, strokeLabel } from "./model";
import { Card, Catalogue, Empty, MatchCard, MatchLink, MomentRow, RecordingThumb, Status } from "./ui";

export function HomePage() {
  return (
    <Catalogue title="Dashboard" lead="Review recent recordings and track your play.">
      {(data) => {
        const latest = data.matches.find((match) => match.analytics);
        const active = data.matches.find((match) =>
          ["created", "ingesting", "analysing"].includes(match.session.status),
        );
        return (
          <div className="rally-stack">
            {active && (
              <MatchLink id={active.session.session_id} className="rally-processing">
                <span>
                  <strong>{active.session.title}</strong>
                  <span className="rally-caption">Open the recording to follow the analysis.</span>
                  {active.session.status === "analysing" && !!active.session.media?.n_frames && (
                    <progress
                      className="processing-progress"
                      aria-label="Frames analysed"
                      max={active.session.media.n_frames}
                      value={active.session.analysed_frames}
                    />
                  )}
                </span>
                <Status match={active} />
                <ArrowRight size={16} aria-hidden />
              </MatchLink>
            )}
            {latest ? (
              <div className="dashboard-lead">
                <MatchActivity progress={data.progress} compact />
                <MatchCard match={latest} hero />
              </div>
            ) : !data.matches.length ? (
              <Empty title="Add your first recording">
                <p>
                  Upload a video or import a YouTube recording to review rallies and inspect the analysis.
                </p>
                <Link to="/library" className="rally-action rally-action-primary">
                  Add a recording <ArrowRight size={16} aria-hidden />
                </Link>
              </Empty>
            ) : (
              <p className="rally-muted">Match activity will appear after your first completed analysis.</p>
            )}
            {data.matches.length > 0 && (
              <div className="rally-home-columns">
                <div className="rally-stack">
                  <Card>
                    <div className="rally-section-heading">
                      <h2>Recent recordings</h2>
                      <Link to="/matches" className="rally-text-action">
                        View all <ArrowRight size={16} aria-hidden />
                      </Link>
                    </div>
                    <ul className="rally-list rally-recording-list">
                      {data.matches.slice(0, 5).map((match) => (
                        <li key={match.session.session_id}>
                          <MatchLink id={match.session.session_id}>
                            <RecordingThumb match={match} />
                            <span className="recording-title">
                              <strong>{match.session.title}</strong>
                              <span className="rally-caption">
                                {dateLabel(match.session.created_at)} ·{" "}
                                {match.session.roster
                                  ? strokeLabel(match.session.roster.match_format)
                                  : "Format unconfirmed"}
                              </span>
                            </span>
                            <span className="recording-count">{match.analytics?.rallies ?? "—"} rallies</span>
                            <Status match={match} />
                            <ChevronRight size={16} aria-hidden />
                          </MatchLink>
                        </li>
                      ))}
                    </ul>
                  </Card>
                </div>
                <div className="rally-stack">
                  {latest && latest.highlights.length > 0 && (
                    <Card>
                      <div className="rally-section-heading">
                        <h2>Latest moments</h2>
                        <Link to="/moments" className="rally-text-action">
                          View all <ArrowRight size={16} aria-hidden />
                        </Link>
                      </div>
                      {latest.highlights.slice(0, 3).map((highlight) => (
                        <MomentRow key={highlight.rally_id} match={latest} highlight={highlight} />
                      ))}
                    </Card>
                  )}
                  <Card title="Match records">
                    {data.progress.records?.length ? (
                      <ul className="rally-list">
                        {data.progress.records.slice(0, 4).map((record) => (
                          <li key={record.key}>
                            <MatchLink id={record.session_id} frame={record.frame}>
                              <span className="inline-flex items-center gap-2">
                                <Trophy size={15} aria-hidden />
                                {record.label}
                              </span>
                              <strong>
                                {record.value.toLocaleString()} {record.unit}
                              </strong>
                            </MatchLink>
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <p className="rally-muted">Records appear after a completed analysis.</p>
                    )}
                  </Card>
                  <Card>
                    <div className="rally-section-heading">
                      <h2>Named players</h2>
                      <Link to="/people" className="rally-text-action">
                        View all <ArrowRight size={16} aria-hidden />
                      </Link>
                    </div>
                    {data.people.length ? (
                      <ul className="rally-list">
                        {data.people.slice(0, 4).map((person) => (
                          <li key={person.person_id}>
                            <span>{person.name}</span>
                            <span>{person.matches} matches</span>
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <p className="rally-muted">Name players in a recording to build their match history.</p>
                    )}
                  </Card>
                </div>
              </div>
            )}
          </div>
        );
      }}
    </Catalogue>
  );
}
