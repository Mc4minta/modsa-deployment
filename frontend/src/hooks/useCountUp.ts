import { useEffect, useState } from "react";
import { usePrefersReducedMotion } from "./usePrefersReducedMotion";

/** Animates 0 → target once `active` turns true. Jumps straight to target if rAF is unavailable or motion is reduced. */
export function useCountUp(target: number, active: boolean, duration = 850) {
  const [value, setValue] = useState(0);
  const reducedMotion = usePrefersReducedMotion();

  useEffect(() => {
    if (!active) return undefined;
    if (reducedMotion || typeof window === "undefined" || typeof window.requestAnimationFrame !== "function") {
      setValue(target);
      return undefined;
    }

    let frame: number;
    const start = typeof performance !== "undefined" ? performance.now() : Date.now();

    const tick = (now: number) => {
      const elapsed = now - start;
      const progress = Math.min(1, elapsed / duration);
      const eased = 1 - (1 - progress) ** 3;
      setValue(Math.round(target * eased));
      if (progress < 1) {
        frame = window.requestAnimationFrame(tick);
      }
    };

    frame = window.requestAnimationFrame(tick);
    return () => {
      if (typeof window.cancelAnimationFrame === "function") window.cancelAnimationFrame(frame);
    };
  }, [active, target, duration, reducedMotion]);

  return value;
}
