import {useEffect, useRef, type ReactNode} from 'react';
import {X} from 'lucide-react';

export function Dialog({title, open, onClose, children, className = ''}: {title: string; open: boolean; onClose: () => void; children: ReactNode; className?: string}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => { if (open && !ref.current?.open) ref.current?.showModal(); else if (!open && ref.current?.open) ref.current?.close(); }, [open]);
  return <dialog ref={ref} className={`dialog ${className}`} aria-label={title} onCancel={event => {event.preventDefault(); onClose();}} onClick={event => {if (event.target === event.currentTarget) onClose();}}>
    <div className="dialog-shell"><header><h2>{title}</h2><button className="icon-button" onClick={onClose} aria-label={`Close ${title}`}><X size={21}/></button></header>{children}</div>
  </dialog>;
}
