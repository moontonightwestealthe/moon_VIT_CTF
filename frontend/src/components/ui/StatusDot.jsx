export function StatusDot({ tone = 'neutral', children, className = '', ...props }) {
  return (
    <span {...props} className={`ca-status ${className}`.trim()} data-tone={tone}>
      <span className="ca-status-dot" aria-hidden="true" />
      {children}
    </span>
  );
}
