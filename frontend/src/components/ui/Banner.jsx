import { CircleAlert, Info } from 'lucide-react';

export function Banner({
  tone = 'neutral',
  icon,
  title,
  actions,
  role = tone === 'danger' ? 'alert' : 'status',
  children,
  className = '',
  ...props
}) {
  const isError = tone === 'danger';
  const Icon = icon || (isError ? CircleAlert : Info);

  return (
    <div {...props} className={`ca-banner ${className}`.trim()} data-tone={tone} role={role}>
      <Icon className="ca-banner-icon" size={16} aria-hidden="true" />
      <div className="ca-banner-content">
        {title != null
          ? <strong className="ca-banner-title">{isError && 'Error: '}{title}</strong>
          : isError && <strong>Error: </strong>}
        {children}
      </div>
      {actions != null && <div className="ca-banner-actions">{actions}</div>}
    </div>
  );
}
