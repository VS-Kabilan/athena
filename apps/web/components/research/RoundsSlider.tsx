"use client";
import { useEffect, useState } from "react";

export function RoundsSlider({
  onChange, disabled, max = 5, value,
}: { onChange: (n: number) => void; disabled?: boolean; max?: number; value?: number }) {
  const cap = Math.max(1, max);
  const [rounds, setRounds] = useState(Math.min(value ?? 2, cap));
  useEffect(() => {
    if (value == null) return;
    setRounds(Math.min(value, cap));
  }, [value, cap]);
  const shown = Math.min(rounds, cap);
  return (
    <div className="flex flex-col gap-2">
      <label className="text-sm" style={{ color: "var(--muted)" }} htmlFor="rounds">
        Research rounds: <span style={{ color: "var(--accent)" }}>{shown}</span>
      </label>
      <input id="rounds" type="range" min={1} max={cap} value={shown} disabled={disabled}
             onChange={(e) => { const n = Math.min(Number(e.target.value), cap); setRounds(n); onChange(n); }} />
    </div>
  );
}
