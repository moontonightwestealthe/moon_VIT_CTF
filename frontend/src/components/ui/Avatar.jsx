function getInitials(name) {
  const words = name.trim().split(/\s+/u).filter(Boolean);
  return words.slice(0, 2).map((word) => Array.from(word)[0]).join('').toUpperCase() || '?';
}

export function Avatar({ name = '', initials, 'aria-label': label, className = '', ...props }) {
  return (
    <span
      {...props}
      className={`ca-avatar ${className}`.trim()}
      role={label ? 'img' : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
    >
      {initials || getInitials(name || '')}
    </span>
  );
}
