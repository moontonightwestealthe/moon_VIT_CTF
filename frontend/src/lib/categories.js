import { Cpu, Eye, Flag, Globe, Lock, Puzzle, Search, Terminal } from 'lucide-react';

const categoryIcons = new Map([
  ['crypto', Lock],
  ['web', Globe],
  ['pwn', Terminal],
  ['forensics', Search],
  ['reverse', Cpu],
  ['misc', Puzzle],
  ['osint', Eye],
]);

export function getCategoryIcon(category) {
  return categoryIcons.get(typeof category === 'string' ? category.trim().toLowerCase() : '') ?? Flag;
}
