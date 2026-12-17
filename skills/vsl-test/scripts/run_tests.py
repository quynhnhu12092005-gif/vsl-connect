"""Run VSL Connect checks from the repository root, without writing frontend/dist."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import time

import report

HERE = Path(__file__).resolve().parent
UI = ('test:review', 'test:rooms', 'captions', 'build')
CORE = 'tests/test_backend.py'
SAVES = CORE + '::test_guest_learning_and_account_owned_saves'
EXTRA = 'tests/test_regression.py'
ROOMS = ('tests/test_rooms.py', 'tests/test_friends.py')
ACCOUNT = (CORE, 'tests/test_account_security.py', EXTRA)
# None omits pytest. An empty tuple lets pytest discover all backend tests.
SUITES = {
    'full': (UI, ()),
    'frontend': (UI, None),
    'backend': ((), ()),
    'review': (('test:review', 'build'), (SAVES, EXTRA)),
    'learning': (('build',), (CORE + '::test_public_content_and_pagination', SAVES, EXTRA)),
    'rooms': (('test:rooms', 'captions', 'build'), ROOMS),
    'friends': (('build',), ROOMS),
    'gesture': (('build',), ('tests/test_gesture.py', EXTRA)),
    'account': (('build',), ACCOUNT),
    'admin': (('build',), ACCOUNT),
    'database': ((), ('tests/test_database_config.py', CORE, EXTRA)),
    'security': ((), ACCOUNT + ROOMS + ('tests/test_database_config.py',)),
    'performance': ((), None),
    'e2e': (('build',), None),
    'ai': ((), None),
}


def backend_python(root):
    exe = 'Scripts/python.exe' if os.name == 'nt' else 'bin/python'
    for base in (root / 'backend', root):
        candidate = base / '.venv' / exe
        if candidate.is_file():
            return str(candidate)
    return sys.executable


def environment():
    env = os.environ.copy()
    for key in list(env):
        if key.startswith(('MYSQL_', 'TIDB_', 'AUTH_', 'GOOGLE_', 'SMTP_', 'RTC_', 'VITE_',
                           'CLOUDFLARE_', 'CLOUDINARY_', 'GESTURE_', 'VSL_QA_')) or key in (
                               'DATABASE_URL', 'PYTEST_ADDOPTS', 'FORCE_COLOR'):
            del env[key]
    env.update(PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1', NO_COLOR='1')
    return env


def info(args):
    try:
        return subprocess.check_output(args, text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        return 'unknown'


def execute(task, cmd, cwd, env, data, xml=None):
    print(f'[{cwd.name}] {task}', flush=True)
    job = dict(task=task)
    data['jobs'].append(job)
    start = time.perf_counter()
    try:
        proc = subprocess.run(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, encoding='utf8', errors='replace')
    except OSError as exc:
        print(exc)
        job.update(status='Bị chặn')
        return False
    out = proc.stdout
    print(out, flush=True)
    job.update(seconds=round(time.perf_counter() - start, 2), exit_code=proc.returncode)
    if task not in ('build', 'ai'):
        job.update(report.counts(out, xml))
    if 'Some chunks are larger' in out:
        data['warnings'].append('Vite báo có tệp JavaScript sau nén gọn vượt 500 kB.')
    if 'DeprecationWarning' in out:
        data['warnings'].append(f'{task} có cảnh báo API thư viện sắp bị thay thế.')
    blocked = any(token in out for token in ('ModuleNotFoundError', 'Cannot find module',
                  "Executable doesn't exist", 'Access is denied', 'PermissionError'))
    ok = proc.returncode == 0 and not job.get('failed')
    if ok and task not in ('build', 'ai') and not job.get('passed'):
        ok = False
        blocked = True
        data['warnings'].append(f'{task} chưa xác nhận được ca nào đạt.')
    job['status'] = 'Đạt' if ok else ('Bị chặn' if blocked else 'Lỗi')
    return ok


def run(root, options, temp):
    suite = options.suite
    tasks, targets = SUITES[suite]
    python = backend_python(root)
    npm = shutil.which('npm.cmd' if os.name == 'nt' else 'npm') or 'npm'
    env = environment()
    env.update(VSL_QA_DIST=str(temp), VSL_QA_TIMES=str(temp / 'times.json'))
    data = dict(date=datetime.now().astimezone().isoformat(timespec='seconds'), suite=suite,
                jobs=[], warnings=[], command='python skills/vsl-test/scripts/run_tests.py ' + suite +
                (' --dataset <JSONL>' if options.dataset else ''))
    if not options.dry_run:
        data['git'] = info(['git', 'rev-parse', '--short', 'HEAD'])
        if info(['git', 'status', '--porcelain']):
            data['git'] += ' + thay đổi cục bộ'
        data['environment'] = ' · '.join([platform.system(), info([python, '--version']),
                                         'Node ' + info(['node', '--version'])])
    frontend, backend = root / 'frontend', root / 'backend'

    def launch(task, args, folder, xml=None):
        if options.dry_run:
            print(folder.name, subprocess.list2cmdline(args))
            return True
        return execute(task, args, folder, env, data, xml)

    def pytest_job(task, tests):
        xml = temp / (task + '.xml')
        launch(task, [python, '-m', 'pytest', '-q', *tests, '--tb=short', '--junitxml', str(xml)], backend, xml)

    built = False
    for task in tasks:
        if task == 'captions':
            args = ['node', '--experimental-strip-types', '--test', 'tests/captions.test.mjs']
        else:
            args = [npm, 'run', task]
        if task == 'build':
            manifest = json.loads((frontend / 'package.json').read_text(encoding='utf8'))
            if manifest['scripts'].get(task) != 'tsc -b && vite build':
                data['jobs'].append(dict(task=task, status='Bị chặn'))
                data['warnings'].append('Cần xác minh lại đường dẫn đầu ra của build.')
                print(data['warnings'][-1])
                continue
            args += ['--', '--outDir', temp.name]
            built = launch(task, args, frontend)
        else:
            launch(task, args, frontend)
    if targets is not None:
        pytest_job('pytest', targets)
    scenarios = str(HERE / 'scenarios.py')
    if suite in ('performance', 'full'):
        pytest_job('performance', [scenarios + '::test_baseline'])
        if not options.dry_run and (temp / 'times.json').exists():
            data['timings'] = json.loads((temp / 'times.json').read_text())
            print(data['timings'])
    if suite in ('e2e', 'full'):
        if built:
            data['browser'] = ('Chromium headless, kiểm tra từ điển ở 1366×768 và 375×812, '
                               'đăng nhập từ bài học và lưu tiến độ. Dùng bản build và API thật '
                               'trên localhost với SQLite tạm, chặn yêu cầu ra ngoài.')
            pytest_job('e2e', [scenarios + '::test_browser'])
        else:
            data['jobs'].append(dict(task='e2e', status='Bị chặn'))
            print('E2E blocked by build')
    if options.dataset:
        dest = temp / 'metrics.json'
        if launch('ai', [python, str(HERE / 'evaluate.py'), str(options.dataset.resolve()), str(dest)],
                  backend) and not options.dry_run:
            data['ai'] = json.loads(dest.read_text())
            print(json.dumps(data['ai']))
    if options.dry_run:
        return 0
    if options.report:
        report.save(options.report, data, temp)
    for job in data['jobs']:
        print(job)
    return int(any(job['status'] != 'Đạt' for job in data['jobs']))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('suite', choices=SUITES)
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--report', type=Path, metavar='DIRECTORY')
    parser.add_argument('--dataset', type=Path, metavar='JSONL')
    options = parser.parse_args()
    if options.suite == 'ai' and not options.dataset:
        parser.error('ai requires --dataset with independent labeled samples')
    if options.dataset and options.suite not in ('ai', 'full'):
        parser.error('--dataset applies to ai or full')
    root = Path.cwd()
    if not all((root / path).is_file() for path in ('frontend/package.json', 'backend/app/main.py',
                                                   'backend/tests/test_backend.py')):
        parser.error('Run from the VSL Connect repository root.')
    if options.dry_run:
        return run(root, options, root / 'frontend' / '.vsl-test-preview')
    # Keep all intermediate data local and outside tracked dist.
    with tempfile.TemporaryDirectory(dir=root / 'frontend', prefix='.vsl-test-') as work:
        return run(root, options, Path(work))


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf8')
    sys.exit(main())
