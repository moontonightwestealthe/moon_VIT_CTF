export function Chip({ tone = 'neutral', icon: Icon, children, className = '', ...props }) {
  return (
    <span {...props} className={`ca-chip ${className}`.trim()} data-tone={tone}>
      {Icon && <Icon size={16} aria-hidden="true" />}
      {children}
    </span>
  );
}
