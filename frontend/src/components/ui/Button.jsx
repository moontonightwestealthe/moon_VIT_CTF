import { Link } from 'react-router-dom';

export function Button({
  variant = 'primary',
  size = 'md',
  className = '',
  href,
  to,
  type = 'button',
  disabled = false,
  children,
  ...props
}) {
  const classes = `ca-control ca-button ${className}`.trim();
  const styles = { className: classes, 'data-variant': variant, 'data-size': size };

  if (href != null || to != null) {
    if (disabled) {
      return <span {...styles} role="link" aria-disabled="true" aria-label={props['aria-label']}>{children}</span>;
    }
    return href != null
      ? <a {...props} {...styles} href={href}>{children}</a>
      : <Link {...props} {...styles} to={to}>{children}</Link>;
  }

  return <button {...props} {...styles} type={type} disabled={disabled}>{children}</button>;
}
