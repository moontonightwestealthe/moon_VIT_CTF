export function Banner({
  tone = 'neutral',
  icon: Icon,
  title,
  actions,
  role = tone === 'danger' ? 'alert' : 'status',
  children,
  className = '',
  ...props
}) {
  return (
    <div {...props} className={`ca-banner ${className}`.trim()} data-tone={tone} role={role}>
      {Icon && <Icon className="ca-banner-icon" size={20} aria-hidden="true" />}
      <div className="ca-banner-content">
        {title != null && <strong className="ca-banner-title">{title}</strong>}
        {children}
      </div>
      {actions != null && <div className="ca-banner-actions">{actions}</div>}
    </div>
  );
}
