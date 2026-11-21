import { Search } from 'lucide-react';

export function SearchInput({ label = 'Search', className = '', ...props }) {
  return (
    <div className={`ca-search ${className}`.trim()}>
      <Search size={17} aria-hidden="true" />
      <input aria-label={label} {...props} className="ca-control ca-search-input" type="search" />
    </div>
  );
}
