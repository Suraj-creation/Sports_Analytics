import { Link } from "@tanstack/react-router";
import { useState } from "react";
import { filterMatches } from "./model";
import { Catalogue, Empty, MatchCard } from "./ui";

export function MatchesPage() {
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("all");
  const [format, setFormat] = useState("all");
  return (
    <Catalogue title="Matches" lead="Find a recording and return to its saved analysis.">
      {(data) => {
        const shown = filterMatches(data.matches, search, status).filter(
          ({ session }) => format === "all" || (session.roster?.match_format ?? "unknown") === format,
        );
        return (
          <div className="rally-stack">
            <div className="rally-filters">
              <label>
                Find a match
                <input
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                  placeholder="Search title or player"
                  type="search"
                />
              </label>
              <label>
                Match format
                <select value={format} onChange={(event) => setFormat(event.target.value)}>
                  <option value="all">All formats</option>
                  <option value="singles">Singles</option>
                  <option value="doubles">Doubles</option>
                  <option value="unknown">Unconfirmed</option>
                </select>
              </label>
              <label>
                Processing status
                <select value={status} onChange={(event) => setStatus(event.target.value)}>
                  <option value="all">All matches</option>
                  <option value="created">Queued</option>
                  <option value="ingesting">Preparing video</option>
                  <option value="analysed">Analysed</option>
                  <option value="analysing">Analysing</option>
                  <option value="ready_to_play">Ready to analyse</option>
                  <option value="failed">Failed</option>
                </select>
              </label>
            </div>
            <p className="rally-caption" role="status">
              {shown.length} of {data.matches.length} matches
            </p>
            <div className="rally-stack rally-match-list">
              {shown.map((match) => (
                <MatchCard key={match.session.session_id} match={match} />
              ))}
            </div>
            {!shown.length && (
              <Empty title={data.matches.length ? "No matching recordings" : "No recordings yet"}>
                {data.matches.length ? (
                  "Try a different search or processing status."
                ) : (
                  <>
                    <p>Add a recording to start analysing your play.</p>
                    <Link to="/library" className="rally-text-action">
                      Add a recording →
                    </Link>
                  </>
                )}
              </Empty>
            )}
          </div>
        );
      }}
    </Catalogue>
  );
}
