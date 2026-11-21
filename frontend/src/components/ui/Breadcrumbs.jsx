import { Link } from 'react-router-dom';

export function Breadcrumbs({ items, label = 'Breadcrumb', className = '', ...props }) {
  return (
    <nav aria-label={label} {...props} className={`ca-breadcrumbs ${className}`.trim()}>
      <ol role="list">
        {items.map((item, index) => {
          const current = index === items.length - 1;
          let content = <span aria-current={current ? 'page' : undefined}>{item.label}</span>;
          if (!current && item.to != null) content = <Link className="ca-control ca-link" to={item.to}>{item.label}</Link>;
          else if (!current && item.href != null) content = <a className="ca-control ca-link" href={item.href}>{item.label}</a>;

          return (
            <li key={item.to ?? item.href ?? item.label}>
              {index > 0 && <span aria-hidden="true">/</span>}
              {content}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
