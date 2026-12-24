import { useEffect, useState, type RefObject } from "react";

function readScroll(container: HTMLElement | null) {
  if (container) {
    const scrollable = container.scrollHeight - container.clientHeight;
    const scrollY = container.scrollTop;
    const progress = scrollable > 0 ? Math.min(1, Math.max(0, scrollY / scrollable)) : 0;
    return { scrollY, progress };
  }
  const doc = document.documentElement;
  const scrollY = window.scrollY ?? doc.scrollTop ?? 0;
  const scrollable = doc.scrollHeight - doc.clientHeight;
  const progress = scrollable > 0 ? Math.min(1, Math.max(0, scrollY / scrollable)) : 0;
  return { scrollY, progress };
}

/**
 * Scroll position and 0-1 scroll progress, updated at most once per animation frame.
 * Pass `containerRef` when the page scrolls inside an element rather than the window
 * (MOD-SA's page shell gives each route its own scrollable container).
 */
export function useScrollProgress(containerRef?: RefObject<HTMLElement | null>) {
  const [state, setState] = useState(() => ({ scrollY: 0, progress: 0 }));

  useEffect(() => {
    if (typeof window === "undefined") return undefined;
    const target: HTMLElement | Window = containerRef?.current ?? window;
    const hasRaf = typeof window.requestAnimationFrame === "function";
    let ticking = false;
    let frame: number | undefined;

    const commit = () => {
      setState(readScroll(containerRef?.current ?? null));
      ticking = false;
    };

    const onScroll = () => {
      if (ticking) return;
      ticking = true;
      if (hasRaf) {
        frame = window.requestAnimationFrame(commit);
      } else {
        commit();
      }
    };

    setState(readScroll(containerRef?.current ?? null));
    target.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll, { passive: true });
    return () => {
      target.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      if (frame !== undefined && typeof window.cancelAnimationFrame === "function") {
        window.cancelAnimationFrame(frame);
      }
    };
  }, [containerRef]);

  return state;
}
