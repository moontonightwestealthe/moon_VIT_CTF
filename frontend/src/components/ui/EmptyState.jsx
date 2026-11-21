export function EmptyState({ title, icon: Icon, actions, dashed = false, children, className = '', ...props }) {
  return (
    <div {...props} className={`ca-empty ${className}`.trim()} data-dashed={dashed || undefined}>
      {Icon && <Icon size={16} aria-hidden="true" />}
      {title != null && <strong className="ca-empty-title">{title}</strong>}
      {children != null && <div>{children}</div>}
      {actions != null && <div className="ca-empty-actions">{actions}</div>}
    </div>
  );
}
