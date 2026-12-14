import { Button } from './ui';

export default function StopButton({ stopping, children = 'Stop instance', ...props }) {
  return (
    <Button {...props} disabled={props.disabled || stopping} aria-busy={stopping}>
      {stopping && <span className="ca-button-spinner" aria-hidden="true" />}
      {stopping ? 'Stopping...' : children}
    </Button>
  );
}
