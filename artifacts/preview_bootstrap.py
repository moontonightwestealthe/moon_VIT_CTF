import runpy
import sys

from services.websocket import socketio

original_run = socketio.run

def run_on_container_interface(app, **kwargs):
    kwargs['host'] = '0.0.0.0'
    return original_run(app, **kwargs)

socketio.run = run_on_container_interface
sys.argv = ['scripts/preview_ui.py', '--arena']
runpy.run_path('scripts/preview_ui.py', run_name='__main__')
