import { useRef } from "react";

// Only the handle captures pointers. Scrolling the contents stays native.
export function useSheetDrag(onSnap, dialog = false) {
  const start = useRef(null);
  const dragged = useRef(false);
  function finish(e) {
    if (start.current?.id !== e.pointerId) return;
    const { panel, y } = start.current;
    start.current = null;
    panel.style.removeProperty("--pull");
    panel.removeAttribute("data-dragging");
    const dy = e.clientY - y;
    if (e.type === "pointerup" && Math.abs(dy) >= 32) onSnap(dy);
  }
  return {
    onPointerDown(e) {
      dragged.current = false;
      if (!e.isPrimary || e.button !== 0 || (dialog &&
          (!matchMedia("(max-width: 600px)").matches || e.target.closest("button")))) return;
      const panel = e.currentTarget.closest(dialog ? "dialog" : ".map-drawer, .planner.compact");
      start.current = { id: e.pointerId, y: e.clientY, panel };
      e.currentTarget.setPointerCapture(e.pointerId);
    },
    onPointerMove(e) {
      if (start.current?.id !== e.pointerId) return;
      const { panel, y } = start.current;
      const dy = e.clientY - y;
      if (Math.abs(dy) < 6 && !dragged.current) return;
      dragged.current = true;
      panel.dataset.dragging = "";
      const pull = dialog ? Math.max(0, dy) : Math.max(-180, Math.min(180, dy));
      panel.style.setProperty("--pull", pull + "px");
    },
    onPointerUp: finish,
    onLostPointerCapture: finish,
    onPointerCancel: finish,
    onClickCapture(e) {
      if (dragged.current && e.detail && !dialog) e.preventDefault();
    },
  };
}
