#!/usr/bin/env python3
"""Exercise the Gentoo updater without running privileged or package commands."""
import json
import os
from pathlib import Path
import pty
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
script = root / 'os/gentoo/bin/usys'
mock = r'''#!/usr/bin/env python3
import json, os, signal, subprocess, sys
from pathlib import Path
name = Path(sys.argv[0]).name
args = sys.argv[1:]
with open(os.environ['USYS_CALLS'], 'a') as log:
    log.write(json.dumps([name, *args]) + '\n')
scenario = os.environ['USYS_SCENARIO']
if name == 'sudo':
    if args[0] == 'flatpak':
        sys.exit(0)
    if args == ['git', '-C', '/var/lib/repos/gentoo', 'rev-parse', '--show-toplevel']:
        if scenario == 'missing-tree':
            sys.exit(128)
        print('/var/lib/repos' if scenario == 'wrong-tree' else '/var/lib/repos/gentoo')
    elif args[0] == 'emerge' and '--keep-going' in args and scenario == 'world-failure':
        sys.exit(7)
    elif args[0] == 'emerge' and '--sync' in args and scenario == 'sync-failure':
        sys.exit(8)
    elif args[0] == 'dispatch-conf' and scenario == 'config-failure':
        sys.exit(9)
    elif args[0] == 'getuto' and scenario == 'key-update-failure':
        sys.exit(3)
    elif args[0] == 'chmod':
        assert args in [
            ['chmod', '755', '/etc/portage/gnupg'],
            ['chmod', 'a+r', '/etc/portage/gnupg/pubring.kbx', '/etc/portage/gnupg/trustdb.gpg'],
        ], args
        if scenario == 'key-permission-failure' and args[1] == '755':
            sys.exit(4)
        keyring = Path(os.environ['USYS_KEYRING'])
        targets = [str(keyring / Path(p).relative_to('/etc/portage/gnupg')) for p in args[2:]]
        subprocess.run([os.environ['USYS_CHMOD'], args[1], *targets], check=True)
    elif args[0] == 'chown':
        raise AssertionError('The updater must not recursively change key ownership')
    elif args[0] == 'python3':
        assert Path(args[1]).name == 'clean-failed-merges' and Path(args[1]).is_file(), args
        if scenario == 'merge-cleanup-failure':
            sys.exit(5)
    elif args[0] == 'pwck':
        assert args == ['pwck', '-r', '-q'], args
        if scenario in ['account-failure', 'multiple-failures']:
            sys.exit(2)
    elif args[0] == 'grpck':
        assert args == ['grpck', '-r'], args
        if scenario in ['group-failure', 'multiple-failures']:
            sys.exit(2)
    elif args[0] == 'emerge' and '--depclean' in args and scenario == 'interrupted':
        sys.exit(130)
    elif args[0] == 'emerge' and '--sync' in args and scenario == 'terminated':
        os.kill(os.getppid(), signal.SIGTERM)
elif name == 'flatpak':
    if args == ['--user', 'update'] and scenario == 'flatpak-failure':
        sys.exit(10)
else:
    raise AssertionError((name, args))
'''

assert os.geteuid() != 0, 'Run this test as a normal user, like usys.'
with tempfile.TemporaryDirectory() as directory:
    work = Path(directory)
    for name in ['sudo', 'flatpak', 'git', 'emerge', 'dispatch-conf', 'pwck',
                 'grpck', 'emaint', 'chown', 'chmod', 'getuto',
                 'update-ca-certificates', 'eclean-dist']:
        command = work / name
        command.write_text(mock)
        command.chmod(0o755)
    # Use the real helper: system Flatpak calls must use sudo, user calls must not.
    (work / 'flatpak-update').symlink_to(root / 'os/linux/bin/flatpak-update')
    calls = work / 'calls'
    keyring = work / 'gnupg'
    keyring.mkdir()
    private = keyring / 'private-keys-v1.d'
    private.mkdir(mode=0o700)
    for path in [keyring / 'pubring.kbx', keyring / 'trustdb.gpg', keyring / 'pass', private / 'test.key']:
        path.write_text('fixture only\n')
        path.chmod(0o600)
    env = dict(os.environ, PATH=f'{work}:/usr/bin:/bin',
               USYS_CALLS=str(calls), TERM='xterm-256color',
               USYS_KEYRING=str(keyring), USYS_CHMOD=shutil.which('chmod'))
    for scenario, code, failed_step in [
        ('success', 0, 'Update Flatpak applications'),
        ('missing-tree', 128, 'Verify Gentoo repository'),
        ('wrong-tree', 1, 'Verify Gentoo repository'),
        ('sync-failure', 8, 'Sync repositories'),
        ('world-failure', 7, 'Update world'),
        ('config-failure', 9, 'Review configuration'),
        ('account-failure', 2, 'Check user accounts'),
        ('group-failure', 2, 'Check groups'),
        ('multiple-failures', 2, 'Check user accounts'),
        ('key-update-failure', 3, 'Update Gentoo keys'),
        ('key-permission-failure', 4, 'Set Portage verification access'),
        ('merge-cleanup-failure', 5, 'Retire obsolete failed merges'),
        ('interrupted', 130, 'Remove unused packages'),
        ('terminated', 143, 'Sync repositories'),
        ('flatpak-failure', 10, 'Update Flatpak applications'),
    ]:
        calls.write_text('')
        keyring.chmod(0o700)
        (keyring / 'pubring.kbx').chmod(0o600)
        (keyring / 'trustdb.gpg').chmod(0o600)
        result = subprocess.run(['bash', str(script)], cwd=work,
                                env=dict(env, USYS_SCENARIO=scenario),
                                capture_output=True, text=True, timeout=10)
        interrupted = scenario in ['interrupted', 'terminated']
        status = code if interrupted else int(code != 0)
        assert result.returncode == status, (scenario, result)
        out = result.stdout + result.stderr
        assert '\x1b' not in out, out
        commands = [json.loads(line) for line in calls.read_text().splitlines()]
        if interrupted:
            assert f'STOPPED  {failed_step} (exit {code})' in out, out
            assert 'Remaining steps were not run' in out and 'DONE' not in out
            assert not any('flatpak' in call for call in commands), commands
            assert len(commands) == (16 if scenario == 'interrupted' else 4), commands
        else:
            failure_count = 2 if scenario == 'multiple-failures' else int(code != 0)
            skipped = 2 if scenario in ['missing-tree', 'wrong-tree'] else 0
            assert f'DONE  {17 - failure_count - skipped} succeeded, {failure_count} failed, {skipped} skipped' in out, out
            assert 'STOPPED' not in out
            assert '[17] Update Flatpak applications' in out, out
            if code:
                listed = out.split('Failures:\n', 1)[1]
                assert f'  - {failed_step} (exit {code})\n' in listed, out
                assert f'OK  {failed_step}' not in out, out
                if scenario == 'multiple-failures':
                    assert '  - Check groups (exit 2)\n' in listed, out
            else:
                assert 'Failures:' not in out, out
            assert any('eclean-dist' in call for call in commands), commands
            assert any('--depclean' in call for call in commands), commands
            trust = commands.index(['sudo', 'getuto'])
            access = commands.index(['sudo', 'chmod', '755', '/etc/portage/gnupg'])
            public = commands.index(['sudo', 'chmod', 'a+r', '/etc/portage/gnupg/pubring.kbx', '/etc/portage/gnupg/trustdb.gpg'])
            world = next(i for i, call in enumerate(commands) if '--keep-going' in call)
            metadata = commands.index(['sudo', 'emaint', 'all', '-f'])
            assert trust < access < public < world < metadata, commands
            cleanup = next(i for i, call in enumerate(commands) if call[1] == 'python3')
            assert world < cleanup < metadata, commands
            if scenario != 'key-permission-failure':
                assert keyring.stat().st_mode & 0o777 == 0o755
            for path in [keyring / 'pubring.kbx', keyring / 'trustdb.gpg']:
                assert path.stat().st_mode & 0o777 == 0o644, path
            assert private.stat().st_mode & 0o777 == 0o700
            for path in [keyring / 'pass', private / 'test.key']:
                assert path.stat().st_mode & 0o777 == 0o600, path
        if not interrupted and scenario != 'flatpak-failure':
            assert commands[-4:] == [
                ['sudo', 'flatpak', 'update'],
                ['sudo', 'flatpak', 'uninstall', '--unused'],
                ['flatpak', '--user', 'update'],
                ['flatpak', '--user', 'uninstall', '--unused'],
            ], commands
        if scenario in ['missing-tree', 'wrong-tree']:
            assert not any('reset' in call or 'clean' in call for call in commands), commands
            assert out.count('SKIP  Repository verification failed') == 2, out
        elif scenario == 'flatpak-failure':
            assert commands[-1] == ['flatpak', '--user', 'update'], commands

    for argument, status in [('--help', 0), ('--unknown', 2)]:
        calls.write_text('')
        result = subprocess.run(['bash', str(script), argument], env=env,
                                capture_output=True, text=True, timeout=5)
        assert result.returncode == status, result
        assert 'Usage: usys' in result.stdout + result.stderr
        assert not calls.read_text()

    for no_color in [False, True]:
        terminal_env = dict(env, USYS_SCENARIO='success')
        terminal_env.pop('NO_COLOR', None)
        if no_color:
            terminal_env['NO_COLOR'] = ''
        master, slave = pty.openpty()
        try:
            result = subprocess.run(['bash', str(script)], env=terminal_env,
                                    stdout=slave, stderr=subprocess.PIPE, timeout=10)
            assert result.returncode == 0, result.stderr
            output = os.read(master, 16384).decode()
            assert ('\x1b[' in output) == (not no_color), output
            assert '[1] Verify Gentoo repository' in output, output
            if not no_color:
                assert '\x1b[1;35m[1] Verify Gentoo repository\x1b[0m' in output, output
        finally:
            os.close(master)
            os.close(slave)

# Check the actual pwck distinction, using only disposable account files.
pwck = shutil.which('pwck')
if pwck:
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        passwd, shadow = work / 'passwd', work / 'shadow'
        entry = f'usyscheck:x:{os.getuid()}:{os.getgid()}:Test:{work}/missing:/bin/false\n'
        shadow_entry = 'usyscheck:!:1:0:99999:7:::\n'
        for scenario, contents, secret, options, status in [
            ('missing-home', entry, shadow_entry, ['-r'], 2),
            ('quiet-missing-home', entry, shadow_entry, ['-r', '-q'], 0),
            ('malformed', entry + 'invalid-entry\n', shadow_entry, ['-r', '-q'], 2),
            ('duplicate', entry + entry, shadow_entry, ['-r', '-q'], 2),
            ('missing-shadow', entry, '', ['-r', '-q'], 2),
        ]:
            passwd.write_text(contents)
            shadow.write_text(secret)
            result = subprocess.run([pwck, *options, str(passwd), str(shadow)],
                                    capture_output=True, text=True, timeout=5,
                                    env=dict(os.environ, LC_ALL='C'))
            assert result.returncode == status, (scenario, result)
            assert passwd.read_text() == contents and shadow.read_text() == secret
    print('PASS: real pwck ignores missing-home warnings but rejects database errors without edits')
else:
    print('SKIP: real pwck fixture checks (pwck is not installed)')

print('PASS: continued maintenance, keyring repair/order/private permissions, failure summary, repository guard, interrupts, Flatpak scope, help, purple headings')
