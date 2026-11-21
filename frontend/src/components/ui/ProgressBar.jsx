export function ProgressBar({
  value = 0,
  max = 100,
  label = 'Progress',
  className = '',
  ...props
}) {
  const upper = Number.isFinite(max) && max > 0 ? max : 100;
  const current = Number.isFinite(value) ? Math.min(Math.max(value, 0), upper) : 0;

  return (
    <div
      aria-label={label}
      {...props}
      className={`ca-progress ${className}`.trim()}
      role="progressbar"
      aria-valuemin={0}
      aria-valuemax={upper}
      aria-valuenow={current}
    >
      <div className="ca-progress-fill" style={{ width: `${current / upper * 100}%` }} />
    </div>
  );
}
