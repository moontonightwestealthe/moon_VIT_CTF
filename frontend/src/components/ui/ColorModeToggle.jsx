import { useId } from 'react';
import { Monitor, Moon, Sun } from 'lucide-react';
import { useColorMode } from '../../lib/colorMode';
import { Button } from './Button';

const options = [
  { value: 'system', label: 'System', icon: Monitor },
  { value: 'light', label: 'Light', icon: Sun },
  { value: 'dark', label: 'Dark', icon: Moon },
];

export function ColorModeToggle({ compact = false }) {
  const name = useId();
  const { preference, setPreference } = useColorMode();

  if (compact) {
    const index = options.findIndex((option) => option.value === preference);
    const { icon: Icon, label } = options[index];
    const next = options[(index + 1) % options.length];
    const text = `Color mode: ${label}. Switch to ${next.label}.`;

    return (
      <Button variant="icon" title={text} aria-label={text} onClick={() => setPreference(next.value)}>
        <Icon size={18} aria-hidden="true" />
      </Button>
    );
  }

  return (
    <fieldset className="ca-mode-toggle" role="radiogroup" aria-labelledby={`${name}-legend`}>
      <legend id={`${name}-legend`} className="sr-only">Color mode</legend>
      {options.map(({ value, label, icon: Icon }) => (
        <label key={value} className="ca-mode-option">
          <input
            className="sr-only"
            type="radio"
            name={name}
            value={value}
            checked={preference === value}
            onChange={() => setPreference(value)}
          />
          <span><Icon size={16} aria-hidden="true" />{label}</span>
        </label>
      ))}
    </fieldset>
  );
}
