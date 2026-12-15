import { useEffect, useRef, type ReactNode } from "react";
import { XIcon } from "lucide-react";

import { IconButton } from "../ds";

/**
 * Side drawer built on <dialog>: showModal() gives focus trapping, Escape to close and an
 * inert background; focus returns to the opener on close.
 */
export function Drawer({ title, open, onClose, children }: { title: string; open: boolean; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) {
      if (typeof d.showModal === "function") d.showModal();
      else d.setAttribute("open", "");
    } else if (!open && d.open) {
      if (typeof d.close === "function") d.close();
      else d.removeAttribute("open");
    }
  }, [open]);

  return (
    <dialog
      ref={ref}
      className="drawer"
      aria-labelledby="drawer-title"
      onClose={onClose}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
    >
      <header className="drawer__head">
        <h2 id="drawer-title">{title}</h2>
        <IconButton icon={XIcon} label="Close" onClick={onClose} />
      </header>
      <div className="drawer__body">{open ? children : null}</div>
    </dialog>
  );
}
