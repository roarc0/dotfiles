#!/usr/bin/env python3
"""Exercise prompts, privilege delegation and backups without root or real sudo."""
import json
import os
from pathlib import Path
import pty
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as directory:
    work = Path(directory).resolve()
    mock = work / 'bin'
    mock.mkdir()
    (work / 'home').mkdir()
    for name, body in {
        'id': '#!/bin/sh\necho "$TEST_UID"\n',
        'sudo': '''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
Path(os.environ['TEST_CALLS']).write_text(json.dumps(sys.argv[1:]))
sys.exit(17)
''',
    }.items():
        command = mock / name
        command.write_text(body)
        command.chmod(0o755)
    env = dict(os.environ, HOME=str(work / 'home'), PATH=f'{mock}:{os.environ["PATH"]}', TEST_UID='1000',
               TEST_CALLS=str(work / 'calls'), TEST_LIB=str(root / 'lib/shell.sh'))
    for shell in ['sh', 'bash', 'zsh']:
        if not shutil.which(shell):
            print(f'SKIP: {shell} safety checks (shell not installed)')
            continue
        def run(code, *args, input='', environment=env):
            return subprocess.run([shell, '-c', '. "$TEST_LIB"; . "${TEST_LIB%/*}/install.sh"; ' + code, shell, *map(str, args)],
                                  env=environment, input=input, text=True, capture_output=True, timeout=5)

        for answer, status in [('yes\n', 0), ('no\n', 1), ('invalid\ny\n', 0), ('', 1)]:
            result = run('ask Proceed', input=answer)
            assert result.returncode == status and 'identifier' not in result.stderr, result
        result = run('einfo "$1"', r'100% literal \n')
        assert result.returncode == 0 and result.stdout.endswith('100% literal \\n\n'), result
        assert run('echoc 31 "$1"', r'one\ntwo').stdout == '\033[31mone\ntwo\033[0m\n'
        assert run('has_command sh').returncode == 0
        assert run('has_command env_nonexistent_command').returncode == 1
        assert run('command -v is_distro').returncode != 0, 'Common library loaded Linux helpers'
        assert run('is_root').returncode == 1
        assert run('is_root', environment=dict(env, TEST_UID='0')).returncode == 0
        assert run('run_as_root').returncode == 1
        wrapper = work / 'delegate'
        wrapper.write_text('. "$TEST_LIB"\nrun_as_root "$@"\nexit 99\n')
        master, slave = pty.openpty()
        try:
            result = subprocess.run([shell, str(wrapper), 'two words', '', '*'], env=env,
                                    stdout=slave, stderr=subprocess.PIPE, timeout=5)
        finally:
            os.close(slave)
            os.close(master)
        assert result.returncode == 17, result.stderr
        assert json.loads((work / 'calls').read_text()) == [str(wrapper), 'two words', '', '*']

        source = work / f'{shell}-source'
        source.write_text('repository config')
        dest = work / f'{shell}-settings'
        old_backup = work / f'{shell}-settings.bak'
        old_backup.write_text('older backup')
        for original in ['first config', 'second config']:
            dest.unlink(missing_ok=True)
            dest.write_text(original)
            result = run('install_link "$1" "$2"', source, dest)
            assert result.returncode == 0 and dest.resolve() == source, result.stderr
        backups = list(work.glob(f'{shell}-settings.before-env.*/original'))
        assert {p.read_text() for p in backups} == {'first config', 'second config'}
        assert old_backup.read_text() == 'older backup'
        assert run('install_link "$1" "$2"', source, dest).returncode == 0
        assert len(list(work.glob(f'{shell}-settings.before-env.*'))) == 2
        dest.unlink()
        dest.mkdir()
        (dest / 'keep').write_text('directory contents')
        assert run('install_link "$1" "$2"', source, dest).returncode == 0
        assert any((p / 'keep').is_file() for p in work.glob(f'{shell}-settings.before-env.*/original'))
        dest.unlink()
        dest.symlink_to(work / 'missing-target')
        assert run('install_link "$1" "$2"', source, dest).returncode == 0
        assert any(p.is_symlink() for p in work.glob(f'{shell}-settings.before-env.*/original'))
        assert run('install_link "$1" "$2"', work / 'missing', dest).returncode != 0
        assert dest.resolve() == source

    failure = mock / 'mv'
    failure.write_text('#!/bin/sh\nexit 23\n')
    failure.chmod(0o755)
    dest = work / 'must-stay'
    dest.write_text('untouched')
    result = run('if install_link "$1" "$2"; then exit 99; else exit 1; fi', source, dest)
    assert result.returncode == 1 and dest.read_text() == 'untouched'

    release = work / 'os-release'
    release.write_text('ID=arch\nNAME="Arch Linux"\n')
    linux = work / 'linux.sh'
    linux.write_text((root / 'lib/linux.sh').read_text().replace('/etc/os-release', str(release)))
    uname = mock / 'uname'
    uname.write_text('#!/bin/sh\necho "$TEST_OS"\n')
    uname.chmod(0o755)
    for platform, distro, status in [('Linux', 'arch', 0), ('Linux', 'linux', 1), ('Darwin', 'arch', 1)]:
        result = run('. "$1"; is_distro "$2"', linux, distro, environment=dict(env, TEST_OS=platform))
        assert result.returncode == status, (platform, distro, result)
print('PASS: sh/Bash/Zsh prompts, root rejection, sudo argument/status preservation, unique backups and failed moves')
