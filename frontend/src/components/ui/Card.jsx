export function Card({ as: Element = 'section', accent = false, title, actions, children, className = '', ...props }) {
  return (
    <Element {...props} className={`ca-card ${className}`.trim()} data-accent={accent || undefined}>
      {(title != null || actions != null) && (
        <header className="ca-card-header">
          {title != null && <h2 className="ca-card-title">{title}</h2>}
          {actions != null && <div className="ca-card-actions">{actions}</div>}
        </header>
      )}
      {children}
    </Element>
  );
}
