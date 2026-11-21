import { useEffect, useId, useRef } from 'react';
import { Button } from './Button';

export function ConfirmDialog({
  open = false,
  title,
  children,
  confirmLabel = 'Confirm',
  cancelLabel = 'Cancel',
  confirmVariant = 'primary',
  onConfirm,
  onCancel,
}) {
  const titleId = useId();
  const descriptionId = useId();
  const dialogRef = useRef(null);

  useEffect(() => {
    if (!open) return;
    const dialog = dialogRef.current;
    dialog.showModal();
    // The browser focuses Cancel first and restores the opener when the dialog closes.
    return () => {
      if (dialog.open) dialog.close();
    };
  }, [open]);

  function close(callback) {
    dialogRef.current.close();
    callback?.();
  }

  return (
    <dialog
      ref={dialogRef}
      className="ca-dialog"
      aria-labelledby={titleId}
      aria-describedby={children != null ? descriptionId : undefined}
      onCancel={(event) => {
        event.preventDefault();
        close(onCancel);
      }}
    >
      <h2 id={titleId}>{title}</h2>
      {children != null && <div id={descriptionId} className="ca-dialog-description">{children}</div>}
      <div className="ca-dialog-actions">
        <Button variant="outline" onClick={() => close(onCancel)}>{cancelLabel}</Button>
        <Button variant={confirmVariant} onClick={() => close(onConfirm)}>{confirmLabel}</Button>
      </div>
    </dialog>
  );
}
