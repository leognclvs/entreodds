"""Windows supervisor for live scores. Started by the user's scheduled task/login.

Uses a named mutex to avoid duplicate collectors, restarts exits and hung loops,
and writes daily logs under .collector. No administrator privileges required.
"""
import ctypes
from datetime import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import time

BACKEND = Path(__file__).resolve().parents[1]
STATE = BACKEND / '.collector'
HEARTBEAT = STATE / 'live-worker.heartbeat'
MAX_SILENCE_SECONDS = 180


def log(message):
    with (STATE / 'live-supervisor.log').open('a', encoding='utf-8') as target:
        target.write(f'{datetime.now().astimezone().isoformat()} {message}\n')


def main():
    STATE.mkdir(exist_ok=True)
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
    kernel.CreateMutexW.restype = ctypes.c_void_p
    mutex = kernel.CreateMutexW(None, False, 'Local\\EntreOdds.LiveScores.Supervisor')
    if not mutex:
        raise ctypes.WinError(ctypes.get_last_error())
    if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
        return
    python = Path(sys.executable).with_name('python.exe')
    child = None
    try:
        while True:
            try:
                HEARTBEAT.unlink(missing_ok=True)
                logfile = STATE / f'live-worker-{datetime.now():%Y-%m-%d}.log'
                with logfile.open('a', encoding='utf-8') as output:
                    child = subprocess.Popen(
                        [str(python), '-u', str(BACKEND / 'manage.py'), 'run_live_scores_worker',
                         '--heartbeat-file', str(HEARTBEAT)], cwd=BACKEND,
                        stdout=output, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW,
                        env={**os.environ, 'PYTHONUTF8': '1'},
                    )
                    launched = time.time()
                    (STATE / 'live-supervisor.json').write_text(json.dumps({
                        'supervisor_pid': os.getpid(), 'worker_pid': child.pid,
                        'started_at': datetime.now().astimezone().isoformat(),
                    }), encoding='utf-8')
                    log(f'worker_started pid={child.pid}')
                    while child.poll() is None:
                        last = HEARTBEAT.stat().st_mtime if HEARTBEAT.exists() else launched
                        if time.time() - last > MAX_SILENCE_SECONDS:
                            log(f'worker_unresponsive pid={child.pid}; restarting')
                            child.terminate()
                            child.wait(timeout=15)
                            break
                        time.sleep(5)
                    log(f'worker_exited pid={child.pid} code={child.returncode}; retry_in=5s')
            except Exception as exc:
                log(f'supervisor_error {type(exc).__name__}: {exc}')
                if child and child.poll() is None:
                    child.kill()
                    child.wait(timeout=15)
            time.sleep(5)
    finally:
        if child and child.poll() is None:
            child.terminate()
        kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        kernel.CloseHandle(mutex)


if __name__ == '__main__':
    main()
