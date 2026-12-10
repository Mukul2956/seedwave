import type { Player } from "@/lib/player";
import { Sound } from "./icons";

export default function Volume({ player }: { player: Player }) {
  const heard = player.muted ? 0 : player.volume;
  const name = heard ? "Mute" : "Unmute";
  return (
    <div className="volume">
      <button className="icon-btn" onClick={() => player.toggleMute()} aria-label={name} title={`${name} (M)`}>
        <Sound level={heard} />
      </button>
      <input type="range" min={0} max={1} step={0.02} value={heard} aria-label="Volume"
        aria-valuetext={`${Math.round(heard * 100)}%`} onChange={(e) => player.setVolume(Number(e.target.value))} />
    </div>
  );
}
