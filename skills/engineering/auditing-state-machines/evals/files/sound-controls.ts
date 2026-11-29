export type Playback = "paused" | "playing";
export type PlaybackEvent = "play" | "pause";

export interface Preferences {
  muted: boolean;
  captionsEnabled: boolean;
}

export function transition(
  state: Playback,
  event: PlaybackEvent,
): Playback {
  switch (event) {
    case "play":
      return state === "paused" ? "playing" : state;
    case "pause":
      return state === "playing" ? "paused" : state;
  }
}

export function isPlaying(state: Playback): boolean {
  return state === "playing";
}
