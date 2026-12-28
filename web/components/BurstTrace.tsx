const QUIET = [6, 8, 5, 9, 7, 6, 8, 5, 7, 6, 9, 5, 8, 6, 7];
const BURST = [14, 26, 44, 78, 96, 88, 62, 38, 22, 14];
const DECAY = [10, 8, 7, 9, 6, 8, 5, 7, 6, 5];

/** The signature EMG burst: quiet baseline, verdigris attack, honest
 * decay — one event across the strip, then silence. Deterministic. */
export function BurstTrace({
  bars = 72,
  noise = false,
}: {
  bars?: number;
  noise?: boolean;
}) {
  const cells = Array.from({ length: bars }, (_, i) => {
    if (noise) {
      return { h: ((i * 7 + 3) % 11) + 2, sig: false };
    }
    const quiet = () => QUIET[i % QUIET.length];
    if (i < QUIET.length) return { h: quiet(), sig: false };
    const j = i - QUIET.length;
    if (j < BURST.length) return { h: BURST[j], sig: true };
    const k = j - BURST.length;
    if (k < DECAY.length) return { h: DECAY[k], sig: false };
    return { h: quiet(), sig: false };
  });
  return (
    <div className="trace" role="img" aria-label="EMG signal burst trace">
      {cells.map((c, i) => (
        <i
          key={i}
          className={c.sig ? "sig" : noise ? "noise" : undefined}
          style={{ height: `${c.h}%` }}
        />
      ))}
    </div>
  );
}
