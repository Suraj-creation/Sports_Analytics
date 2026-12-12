import type { Session } from "@/lib/types";
import type { MatchSummary } from "./types";

/** Keep physical participants distinct from the two scoring slots. */
export function matchNames(session: Session) {
  const roster = session.roster;
  if (roster?.match_format === "doubles") {
    if (roster.participants.length !== 4) return "Doubles roster incomplete";
    const sides = roster.teams.map(({ team_id }) =>
      roster.participants.filter((p) => p.team_id === team_id).map((p) => p.name || "Unnamed player"),
    );
    if (
      new Set(roster.teams.map((team) => team.team_id)).size !== 2 ||
      sides.length !== 2 ||
      !sides.every((side) => side.length === 2)
    ) {
      return "Team assignments incomplete";
    }
    return sides.map((side) => side.join(" / ")).join(" vs ");
  }
  if (!roster)
    return (
      session.players
        .map((p) => p.name)
        .filter(Boolean)
        .join(" · ") || "Players not named"
    );
  if (!session.players.some((p) => p.name)) return "Players not named";
  return session.players.map((p) => p.name || p.player_id).join(" vs ");
}

export function processingPercent(frame: number, total: number): number | null {
  return total > 0 ? Math.round(Math.min(1, Math.max(0, frame / total)) * 100) : null;
}

export function filterMatches(matches: MatchSummary[], search: string, status: string): MatchSummary[] {
  const needle = search.trim().toLocaleLowerCase();
  return matches.filter(
    ({ session }) =>
      (status === "all" || session.status === status) &&
      (!needle ||
        [
          session.title,
          ...session.players.map((player) => player.name ?? ""),
          ...(session.roster?.participants.map((p) => p.name ?? "") ?? []),
        ].some((text) => text.toLocaleLowerCase().includes(needle))),
  );
}

export function dateLabel(date: string): string {
  const value = new Date(date);
  return Number.isFinite(value.getTime())
    ? value.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" })
    : "Date unavailable";
}

export function strokeLabel(stroke: string): string {
  return stroke.replaceAll("_", " ").replace(/^./, (letter) => letter.toUpperCase());
}
