"""Make the upstream Roman puzzle use Blackbox's existing FLAG variable."""

import ast
from pathlib import Path


path = Path('/app/app.py')
source = path.read_text()
home = next(node for node in ast.parse(source).body if isinstance(node, ast.FunctionDef) and node.name == 'home')
assignments = [
    node for node in home.body if isinstance(node, ast.Assign)
    and any(isinstance(target, ast.Name) and target.id == 'flag' for target in node.targets)
]
if len(assignments) != 1 or not isinstance(assignments[0].value, ast.Constant):
    raise RuntimeError('The upstream puzzle changed its flag assignment')

assignment = assignments[0]
lines = source.splitlines(keepends=True)
lines[assignment.lineno - 1:assignment.end_lineno] = ['    flag = os.environ["FLAG"]\n']
path.write_text('import os\n' + ''.join(lines))
