export function Select({ label, className = '', children, ...props }) {
  return (
    <label className={`ca-select-label ${className}`.trim()}>
      <span>{label}</span>
      <select {...props} className="ca-control ca-select">{children}</select>
    </label>
  );
}
