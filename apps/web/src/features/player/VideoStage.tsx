import * as Popover from "@radix-ui/react-popover";
import { clsx } from "clsx";
import {
  ChevronLeft,
  ChevronRight,
  Layers as LayersIcon,
  Maximize,
  Pause,
  Play,
  Volume2,
  VolumeX,
} from "lucide-react";
import { type CSSProperties, useEffect, useId, useRef, useState } from "react";
import { IconButton, Spinner } from "@/components/ui";
import { spriteStyle, useSprite } from "@/features/library/Thumb";
import { clock, fps as fpsOf, PLAYER_HEX, shortName } from "@/lib/format";
import { frameClock, timeToFrame } from "@/lib/frameClock";
import type { Session } from "@/lib/types";
import { type EvidenceSelection, type Layers, usePlayback } from "@/stores/playback";
import { useSession } from "@/stores/session";
import { normalizeClip } from "./clip";
import { drawOverlay, type OverlayCtx } from "./overlay";
import { ScoreBug } from "./ScoreBug";
import { StrokeToast } from "./StrokeToast";
import { useHls } from "./useHls";

/** Semantic events are final this far behind the analysis frontier (look-ahead + settle). */
export const SEMANTIC_LEAD_S = 3;
const RESUME_MARGIN_S = 2;

const LAYER_LABEL: Record<keyof Layers, string> = {
  shuttle: "Shuttle trail",
  players: "Player boxes",
  pose: "Pose skeletons",
  court: "Court lines",
  labels: "Name labels",
  scoreBug: "Score",
};

export function VideoStage({
  session,
  controlsVisible = true,
  suspended = false,
}: {
  session: Session;
  controlsVisible?: boolean;
  suspended?: boolean;
}) {
  const [video, setVideo] = useState<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const stageRef = useRef<HTMLDivElement>(null);
  const fps = fpsOf(session.media);
  const nFrames = session.media?.n_frames ?? 0;
  const hls = useHls(video, session.session_id, session.media != null);

  const tracks = useSession((s) => s.tracks);
  const events = useSession((s) => s.events);
  const calibration = useSession((s) => s.calibration);
  const connection = useSession((s) => s.connection);
  const tracksVersion = useSession((s) => s.tracksVersion);
  const eventsVersion = useSession((s) => s.eventsVersion);
  const liveSession = useSession((s) => (s.session?.session_id === session.session_id ? s.session : null));
  const frontier = liveSession?.frontier_frame ?? session.frontier_frame;
  const status = liveSession?.status ?? session.status;

  const layers = usePlayback((s) => s.layers);
  const waitForAnalysis = usePlayback((s) => s.waitForAnalysis);
  const bindVideo = usePlayback((s) => s.bindVideo);
  const setPlaying = usePlayback((s) => s.setPlaying);
  const setFrame = usePlayback((s) => s.setFrame);
  const [hidden, setHidden] = useState(false);
  const [gated, setGated] = useState(false);
  const [muted, setMuted] = useState(true);
  const [rate, setRate] = useState(1);
  const clip = usePlayback((s) => s.clip);
  const clearClip = usePlayback((s) => s.clearClip);
  const [clipLoop, setClipLoop] = useState(false);
  const pendingAutoplay = useRef(false);

  useEffect(() => {
    if (!suspended) return;
    // Collapsing is an explicit pause, so a later frontier update must not resume playback.
    setGated(false);
    pendingAutoplay.current = false;
    if (video && !video.paused) video.pause();
  }, [suspended, video]);

  useEffect(() => {
    const cue = (selection: EvidenceSelection) => {
      const { start, end } = selection;
      const range = normalizeClip(start, end, fps, nFrames);
      if (suspended || !range || !video || video.readyState < 1) return;
      usePlayback.getState().selectEvidence(selection, range);
      setClipLoop(false);
      setGated(false);
      // MediaInfo describes the canonical CFR proxy. Cue the actual event, not the lead-in.
      video.currentTime = (Math.min(nFrames - 1, Math.floor(start)) + 0.5) / fps;
      usePlayback.getState().setFrame(Math.floor(start));
      useSession.getState().socket?.seek(Math.floor(start));
      if (pendingAutoplay.current) void video.play().catch(() => {});
      pendingAutoplay.current = false;
    };
    const onClip = (event: Event) => {
      const selection = (event as CustomEvent<EvidenceSelection>).detail;
      usePlayback.setState({ selection, clip: null });
      pendingAutoplay.current = true;
      cue(selection);
    };
    const pending = () => {
      const selection = usePlayback.getState().selection;
      if (selection) cue(selection);
    };
    if (video?.readyState && usePlayback.getState().selection && !usePlayback.getState().clip) pending();
    video?.addEventListener("loadedmetadata", pending);
    window.addEventListener("bai:play-clip", onClip);
    return () => {
      video?.removeEventListener("loadedmetadata", pending);
      window.removeEventListener("bai:play-clip", onClip);
    };
  }, [fps, nFrames, video, suspended]);

  useEffect(() => {
    if (!video || !clip) return;
    const stopAtBoundary = () => {
      if (timeToFrame(video.currentTime, fps) < clip.to || video.paused) return;
      if (clipLoop) video.currentTime = (clip.from + 0.5) / fps;
      else {
        video.pause();
        video.currentTime = (clip.to + 0.5) / fps;
        setFrame(clip.to);
      }
    };
    const unsubscribe = frameClock.subscribe(stopAtBoundary);
    video.addEventListener("timeupdate", stopAtBoundary);
    return () => {
      unsubscribe();
      video.removeEventListener("timeupdate", stopAtBoundary);
    };
  }, [video, clip, clipLoop, fps, setFrame]);

  useEffect(() => {
    bindVideo(video);
    return () => bindVideo(null);
  }, [video, bindVideo]);

  // ---- presented-frame clock (requestVideoFrameCallback = the exact frame on screen)
  useEffect(() => {
    if (!video) return;
    let id = 0;
    let raf = 0;
    const publish = (t: number) => frameClock.publish(timeToFrame(t, fps));
    if ("requestVideoFrameCallback" in video) {
      const cb: VideoFrameRequestCallback = (_now, meta) => {
        publish(meta.mediaTime);
        id = video.requestVideoFrameCallback(cb);
      };
      id = video.requestVideoFrameCallback(cb);
    } else {
      const loop = () => {
        publish((video as HTMLVideoElement).currentTime);
        raf = requestAnimationFrame(loop);
      };
      raf = requestAnimationFrame(loop);
    }
    const onSeeked = () => publish(video.currentTime);
    video.addEventListener("seeked", onSeeked);
    return () => {
      if (id && "cancelVideoFrameCallback" in video) video.cancelVideoFrameCallback(id);
      cancelAnimationFrame(raf);
      video.removeEventListener("seeked", onSeeked);
    };
  }, [video, fps]);

  // ---- overlay: drawn for exactly the presented frame, outside React
  const overlay = useRef<OverlayCtx | null>(null);
  // biome-ignore lint/correctness/useExhaustiveDependencies: the versions signal buffer mutation → redraw
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!video || !canvas) return;
    const off = hidden
      ? { shuttle: false, players: false, pose: false, court: false, labels: false, scoreBug: false }
      : layers;
    overlay.current = {
      canvas,
      video,
      tracks,
      events,
      calibration,
      layers: off,
      colors: PLAYER_HEX,
      names: { P1: shortName(session, "P1"), P2: shortName(session, "P2") },
      participantNames: Object.fromEntries(
        (session.roster?.participants ?? []).map((person, index) => [
          person.participant_id,
          person.name || `Player ${index + 1}`,
        ]),
      ),
      fps,
      analysisWidth: session.media?.width,
      analysisHeight: session.media?.height,
    };
    frameClock.poke();
  }, [video, tracks, events, calibration, layers, hidden, session, tracksVersion, eventsVersion]);

  useEffect(
    () =>
      frameClock.subscribe((f) => {
        if (overlay.current) drawOverlay(overlay.current, f);
      }),
    [],
  );

  useEffect(() => {
    const el = stageRef.current;
    if (!el) return;
    const ro = new ResizeObserver(() => frameClock.poke());
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  // ---- throttled frame for React panels, playhead to the engine, track prefetch, gating
  useEffect(() => {
    if (!video) return;
    let lastUi = 0;
    let lastReq = 0;
    return frameClock.subscribe((f) => {
      const now = performance.now();
      if (now - lastUi > 120 || video.paused) {
        setFrame(f);
        lastUi = now;
      }
      const st = useSession.getState();
      st.socket?.playhead(f, !video.paused);
      const front = st.session?.frontier_frame ?? 0;
      const analysing = st.session?.status === "analysing";
      // keep ~4 s of analysed tracks ahead of the playhead in the buffer
      const ahead = f + Math.round(4 * fps);
      const need = !st.tracks.isCovered(f) ? f : !st.tracks.isCovered(ahead) ? ahead : -1;
      if (need >= 0 && need <= front && now - lastReq > 800) {
        st.socket?.requestTracks(
          Math.max(0, need - Math.round(fps)),
          Math.min(nFrames - 1, need + Math.round(20 * fps)),
        );
        lastReq = now;
      }
      // hold playback at the frontier so labels appear at their real moment
      if (!suspended && usePlayback.getState().waitForAnalysis && analysing && !video.paused) {
        if (f > front - SEMANTIC_LEAD_S * fps) {
          video.pause();
          setGated(true);
        }
      }
    });
  }, [video, fps, nFrames, setFrame, suspended]);

  useEffect(() => {
    if (!gated || !video || suspended) return;
    const ready =
      status !== "analysing" || frontier - SEMANTIC_LEAD_S * fps >= frameClock.frame + RESUME_MARGIN_S * fps;
    if (ready || !waitForAnalysis) {
      setGated(false);
      void video.play().catch(() => {});
    }
  }, [gated, frontier, status, fps, video, waitForAnalysis, suspended]);

  // ---- (re)connect → ask for the window around the playhead
  useEffect(() => {
    if (connection === "open") useSession.getState().socket?.seek(frameClock.frame);
  }, [connection]);

  useEffect(() => {
    if (!video) return;
    const onSeeking = () => useSession.getState().socket?.seek(timeToFrame(video.currentTime, fps));
    const onPlay = () => {
      if (suspended) {
        video.pause();
        setPlaying(false);
        return;
      }
      setPlaying(true);
    };
    const onPause = () => {
      setPlaying(false);
      // the last presented frame may have been throttled away from the UI copy
      setFrame(frameClock.frame);
      useSession.getState().socket?.flushPlayhead();
    };
    video.addEventListener("seeking", onSeeking);
    video.addEventListener("play", onPlay);
    video.addEventListener("pause", onPause);
    return () => {
      video.removeEventListener("seeking", onSeeking);
      video.removeEventListener("play", onPlay);
      video.removeEventListener("pause", onPause);
    };
  }, [video, fps, setPlaying, setFrame, suspended]);

  useEffect(() => {
    if (video) video.playbackRate = rate;
  }, [video, rate]);

  // "." toggles every overlay (keyboard map lives in SessionPage)
  useEffect(() => {
    const onToggle = () => setHidden((h) => !h);
    window.addEventListener("bai:toggle-overlays", onToggle);
    return () => window.removeEventListener("bai:toggle-overlays", onToggle);
  }, []);

  const playing = usePlayback((s) => s.playing);
  const togglePlay = () => {
    if (!video || suspended) return;
    if (video.paused) {
      setGated(false);
      void video.play().catch(() => {});
    } else {
      video.pause();
      setGated(false);
    }
  };

  const noTracksYet = status === "analysing" && frontier < 1;
  const failedWithoutMedia = status === "failed" && session.media == null;
  const waiting = !failedWithoutMedia && (hls === "loading" || hls === "waiting" || hls === "idle");
  const sprite = useSprite(session.session_id, waiting && !!session.media);
  const still = waiting && sprite.data ? spriteStyle(session.session_id, sprite.data, 0) : null;

  return (
    <div className="video-stage-shell">
      <div
        ref={stageRef}
        className="video-picture relative w-full bg-black"
        style={
          {
            aspectRatio: `${session.media?.width || 16} / ${session.media?.height || 9}`,
            "--source-aspect": (session.media?.width || 16) / (session.media?.height || 9),
          } as CSSProperties
        }
        data-testid="video-stage"
      >
        <video
          ref={setVideo}
          className="absolute inset-0 size-full object-contain"
          playsInline
          muted={muted}
          preload="metadata"
          aria-label={`Source recording: ${session.title}`}
          onClick={togglePlay}
          onDoubleClick={() => void stageRef.current?.requestFullscreen?.()}
        />
        <canvas ref={canvasRef} className="pointer-events-none absolute inset-0 size-full" aria-hidden />
        {clip && controlsVisible && (
          <div className="video-clip-controls absolute bottom-3 left-3 right-3 z-20 flex flex-wrap items-center gap-2 px-3 py-2 text-xs">
            <span className="mr-auto">{clip.label} · bounded clip</span>
            <button
              type="button"
              className="min-h-9 px-2"
              onClick={() => {
                if (video) {
                  video.currentTime = (clip.from + 0.5) / fps;
                  void video.play().catch(() => {});
                }
              }}
            >
              Again
            </button>
            <button
              type="button"
              className="min-h-9 px-2"
              aria-pressed={clipLoop}
              onClick={() => setClipLoop((v) => !v)}
            >
              Loop {clipLoop ? "on" : "off"}
            </button>
            <button
              type="button"
              className="min-h-9 px-2"
              onClick={() => {
                clearClip();
                if (video) void video.play().catch(() => {});
              }}
            >
              Watch on ›
            </button>
          </div>
        )}
        {layers.scoreBug && !hidden && <ScoreBug session={session} />}
        {!hidden && <StrokeToast session={session} />}

        {failedWithoutMedia && (
          <div
            className="absolute inset-0 grid place-items-center bg-mat-deep/90 px-6 text-center"
            role="status"
          >
            <div className="space-y-2">
              <p className="text-sm font-medium">Video unavailable</p>
              <p className="text-sm text-line-2">
                Analysis stopped. Retry analysis or add another recording.
              </p>
            </div>
          </div>
        )}
        {waiting && (
          <div className="video-loading" style={still ?? undefined}>
            <div role="status">
              <Spinner className="size-4" />
              {status === "ingesting" || status === "created"
                ? "Preparing the video"
                : still
                  ? "Recording preview · Waiting for video"
                  : "Loading video"}
            </div>
          </div>
        )}
        {!failedWithoutMedia && hls === "error" && (
          <div className="absolute inset-0 grid place-items-center bg-mat-deep/90 px-6 text-center">
            <p className="text-sm text-line-2">
              This browser can't play the stream. Try a current Chrome, Edge or Firefox.
            </p>
          </div>
        )}
        {gated && (
          <div className="absolute inset-x-0 bottom-4 flex justify-center">
            <div className="video-status-note flex items-center gap-2 px-4 py-2 text-sm" role="status">
              <span className="size-2 rounded-full bg-signal" aria-hidden />
              Analysis is catching up — playback resumes on its own
            </div>
          </div>
        )}
        {noTracksYet && hls === "ready" && !gated && (
          <div className="video-status-note absolute top-3 right-3 px-3 py-1 text-xs text-line-2">
            Warming up the models…
          </div>
        )}
      </div>

      {controlsVisible && (
        <Controls
          playing={playing}
          onToggle={togglePlay}
          fps={fps}
          session={session}
          muted={muted}
          onMute={() => setMuted((m) => !m)}
          rate={rate}
          onRate={setRate}
          onFullscreen={() => void stageRef.current?.requestFullscreen?.()}
          hasAudio={Boolean(session.media?.has_audio)}
        />
      )}
    </div>
  );
}

function Controls(props: {
  playing: boolean;
  onToggle: () => void;
  fps: number;
  session: Session;
  muted: boolean;
  onMute: () => void;
  rate: number;
  onRate: (r: number) => void;
  onFullscreen: () => void;
  hasAudio: boolean;
}) {
  const rateId = useId();
  const frame = usePlayback((s) => s.frame);
  const seekFrame = usePlayback((s) => s.seekFrame);
  const video = usePlayback((s) => s.video);
  const layers = usePlayback((s) => s.layers);
  const toggleLayer = usePlayback((s) => s.toggleLayer);
  const waitForAnalysis = usePlayback((s) => s.waitForAnalysis);
  const setWait = usePlayback((s) => s.setWaitForAnalysis);
  const n = props.session.media?.n_frames ?? 0;
  const step = (d: number) => {
    video?.pause();
    seekFrame(Math.max(0, Math.min(n - 1, frameClock.frame + d)), props.fps);
  };

  return (
    <fieldset className="video-controls" aria-label="Playback controls">
      <div className="video-controls-primary">
        <IconButton label={props.playing ? "Pause (Space)" : "Play (Space)"} onClick={props.onToggle}>
          {props.playing ? <Pause className="size-5" /> : <Play className="size-5" />}
        </IconButton>
        <IconButton label="Previous frame (←)" onClick={() => step(-1)}>
          <ChevronLeft className="size-5" />
        </IconButton>
        <IconButton label="Next frame (→)" onClick={() => step(1)}>
          <ChevronRight className="size-5" />
        </IconButton>
        <span className="video-controls-clock tabular">
          {clock(frame, props.session.media, true)}
          <span className="text-line-3"> / {clock(n, props.session.media)}</span>
        </span>
        <span className="video-controls-frame tabular">frame {frame.toLocaleString()}</span>
      </div>

      <div className="video-controls-secondary">
        <label className="sr-only" htmlFor={rateId}>
          Playback speed
        </label>
        <select
          id={rateId}
          value={props.rate}
          onChange={(e) => props.onRate(Number(e.target.value))}
          className="video-rate tabular"
        >
          {[0.25, 0.5, 1, 1.5, 2].map((r) => (
            <option key={r} value={r}>
              {r}×
            </option>
          ))}
        </select>
        {props.hasAudio && (
          <IconButton label={props.muted ? "Unmute" : "Mute"} onClick={props.onMute}>
            {props.muted ? <VolumeX className="size-5" /> : <Volume2 className="size-5" />}
          </IconButton>
        )}
        <Popover.Root>
          <Popover.Trigger asChild>
            <IconButton label="Overlay layers">
              <LayersIcon className="size-5" />
            </IconButton>
          </Popover.Trigger>
          <Popover.Portal>
            <Popover.Content
              side="top"
              align="end"
              sideOffset={8}
              className="video-theme video-layer-menu panel z-50 w-64 space-y-1 p-2"
              data-theme="dark"
            >
              <p className="px-2 pt-1 pb-2 text-xs text-line-3">
                Show on video · press <span className="text-line-2">.</span> to hide all
              </p>
              {(Object.keys(LAYER_LABEL) as (keyof Layers)[]).map((k) => (
                <Toggle key={k} label={LAYER_LABEL[k]} checked={layers[k]} onChange={() => toggleLayer(k)} />
              ))}
              <div className="my-1 border-t border-seam" />
              <Toggle
                label="Wait for analysis"
                hint="Pause at the analysis frontier so shots and points appear at their moment"
                checked={waitForAnalysis}
                onChange={() => setWait(!waitForAnalysis)}
              />
            </Popover.Content>
          </Popover.Portal>
        </Popover.Root>
        <IconButton label="Full screen" onClick={props.onFullscreen}>
          <Maximize className="size-5" />
        </IconButton>
      </div>
    </fieldset>
  );
}

function Toggle({
  label,
  hint,
  checked,
  onChange,
}: {
  label: string;
  hint?: string;
  checked: boolean;
  onChange: () => void;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      onClick={onChange}
      className="flex w-full items-start gap-3 rounded-lg px-2 py-1.5 text-left hover:bg-stand-raised"
    >
      <span
        className={clsx(
          "relative mt-0.5 h-4 w-7 shrink-0 rounded-full transition-colors",
          checked ? "bg-signal" : "bg-seam",
        )}
        aria-hidden
      >
        <span
          className={clsx(
            "absolute top-0.5 size-3 rounded-full bg-mat-deep transition-transform",
            checked ? "translate-x-3.5" : "translate-x-0.5",
          )}
        />
      </span>
      <span className="text-sm">
        {label}
        {hint && <span className="block text-xs text-line-3">{hint}</span>}
      </span>
    </button>
  );
}
