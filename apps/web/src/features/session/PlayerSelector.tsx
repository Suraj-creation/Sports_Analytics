import { Circle, Square } from "lucide-react";
import { playerName } from "@/lib/format";
import type { PlayerId, Session } from "@/lib/types";

export function PlayerSelector({
  session,
  selected,
  onSelect,
}: {
  session: Session;
  selected: PlayerId;
  onSelect: (id: PlayerId) => void;
}) {
  const players = session.players.filter((p) => p.player_id === "P1" || p.player_id === "P2");
  const slotLabel = (pid: PlayerId) =>
    session.roster?.match_format === "singles" ? playerName(session, pid) : `Scoring slot ${pid}`;
  return (
    <div>
      <div className="match-people">
        <span className="mr-2 text-xs text-line-2">Showing numbers for</span>
        {players.map((p) => (
          <button
            type="button"
            key={p.player_id}
            className="match-person"
            aria-pressed={selected === p.player_id}
            aria-label={`Show ${slotLabel(p.player_id)} numbers`}
            onClick={() => onSelect(p.player_id)}
          >
            <span className={`match-person-glyph ${p.player_id === "P2" ? "other" : ""}`} aria-hidden>
              {p.player_id === "P1" ? (
                <Circle size={10} fill="currentColor" />
              ) : (
                <Square size={10} fill="currentColor" />
              )}
            </span>
            {slotLabel(p.player_id)}
          </button>
        ))}
      </div>
      <p className="mt-2 text-xs text-line-2">
        {session.roster?.match_format === "singles"
          ? "Estimates use the two scoring slots. Check the recording to confirm attribution."
          : "These estimates refer to scoring slots. In doubles they cannot identify the four individual players."}
      </p>
    </div>
  );
}
