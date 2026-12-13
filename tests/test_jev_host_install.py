"""Host installer lifecycle in a disposable home, never the operator's home."""
from argparse import Namespace
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import jev_host_install as installer


class HostInstallTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name).resolve()
        self.project = self.home/'project'; self.project.mkdir()
        self.args = Namespace(home=str(self.home), client=['claude', 'codex', 'cursor'],
                              datarim_project=[str(self.project)], replace_legacy_root=[], dry_run=False)
        self.sha = 'a'*40

    def install(self):
        def git(argv, **kwargs):
            return self.sha+'\n' if 'rev-parse' in argv else ''
        with patch.object(installer.subprocess, 'check_output', git), contextlib.redirect_stdout(io.StringIO()):
            installer.install(self.args)

    def test_private_key_idempotent_registration_and_standalone_dispatch(self):
        self.install()
        cfg = self.home/'.claude/settings.json'
        original = json.loads(cfg.read_text())
        self.install()
        self.assertEqual(json.loads(cfg.read_text()), original)
        key = self.home/'.config/jev/credentials/api-key'
        self.assertEqual(key.stat().st_mode & 0o777, 0o600)
        self.assertEqual(key.read_bytes(), b'')
        runtime = self.home/'.local/share/jev/releases'/self.sha
        self.assertFalse((runtime/'skills').exists())
        self.assertFalse((runtime/'AGENTS.md').exists())
        env = dict(os.environ, CODEX_BIN='/usr/bin/true')
        result = subprocess.run([sys.executable, str(runtime/'scripts/jev.py'), '--agent=codex', '--dry-run'],
                                cwd=self.project, env=env, capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['network_calls'], 0)
        self.assertFalse((self.project/'.datarim-runtime').exists())
        self.assertFalse((self.project/'datarim').exists())

    # -- a stable hook command ------------------------------------------------
    # Codex stores sha256 over each hook's normalized command as `trusted_hash`
    # and skips any hook whose hash has moved. These pin the property that
    # keeps an operator's trust across upgrades: the registered command string
    # is identical before and after a reinstall at a different revision.

    def _jev_commands(self, rel):
        data = json.loads((self.home/rel).read_text())
        out = []
        def walk(node):
            if isinstance(node, dict):
                if isinstance(node.get('command'), str) and 'jev' in node['command']:
                    out.append(node['command'])
                for value in node.values():
                    walk(value)
            elif isinstance(node, list):
                for value in node:
                    walk(value)
        walk(data.get('hooks', {}))
        return out

    def test_an_upgrade_leaves_every_registered_command_byte_identical(self):
        self.install()
        before = {rel: self._jev_commands(rel) for rel in
                  ('.claude/settings.json', '.codex/hooks.json', '.cursor/hooks.json')}
        self.sha = 'b'*40
        self.install()
        after = {rel: self._jev_commands(rel) for rel in before}
        self.assertEqual(after, before)
        self.assertEqual(len(before['.codex/hooks.json']), 3)
        pointer = json.loads((self.home/'.config/jev/installation.json').read_text())
        self.assertTrue(pointer['runtime'].endswith('b'*40))

    def test_no_registered_command_names_a_release_directory(self):
        """The negative half: a command naming releases/<sha> is the defect."""
        self.install()
        for rel in ('.claude/settings.json', '.codex/hooks.json', '.cursor/hooks.json'):
            for command in self._jev_commands(rel):
                self.assertNotIn('releases/', command)
                self.assertIn('/.local/share/jev/bin/jev-hook', command)

    def test_release_pinned_commands_from_an_older_install_are_replaced(self):
        target = self.home/'.codex/hooks.json'; target.parent.mkdir()
        old = str(self.home/'.local/share/jev/releases'/('c'*40)/'scripts/jev_hook.py')
        target.write_text(json.dumps({'hooks': {'UserPromptSubmit': [
            {'hooks': [{'type': 'command', 'command': '/opt/orca-hook', 'timeout': 10}]},
            {'hooks': [{'type': 'command', 'command': f'{sys.executable} {old} codex UserPromptSubmit',
                        'timeout': 9}]}]}}))
        self.install()
        commands = [h['command'] for g in json.loads(target.read_text())['hooks']['UserPromptSubmit']
                    for h in g['hooks']]
        self.assertIn('/opt/orca-hook', commands)
        self.assertEqual(sum('jev' in c for c in commands), 1)
        self.assertFalse(any('releases/' in c for c in commands))

    def test_the_entry_point_dispatches_to_the_active_release(self):
        self.install()
        entry = self.home/'.local/share/jev/bin/jev-hook'
        env = dict(os.environ, HOME=str(self.home))
        payload = json.dumps({'hook_event_name': 'PreToolUse', 'tool_name': 'Bash',
                              'tool_input': {'command': 'rm -rf /'}, 'cwd': str(self.project),
                              'session_id': 'entry-probe'})
        result = subprocess.run([sys.executable, str(entry), 'claude', 'PreToolUse'], input=payload,
                                env=env, cwd=self.project, capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        # The safety floor answers, which only the release's jev_hook.py can do.
        self.assertIn('"deny"', result.stdout)

    def test_the_host_config_does_not_carry_the_template_marker(self):
        self.install()
        self.assertNotIn('_comment', json.loads((self.home/'.config/jev/config.json').read_text()))

    def test_the_entry_point_is_executable_and_runs_directly(self):
        self.install()
        entry = self.home/'.local/share/jev/bin/jev-hook'
        self.assertEqual(entry.stat().st_mode & 0o777, 0o755)
        env = dict(os.environ, HOME=str(self.home))
        payload = json.dumps({'hook_event_name': 'PreToolUse', 'tool_name': 'Bash',
                              'tool_input': {'command': 'rm -rf /'}, 'cwd': str(self.project)})
        result = subprocess.run([str(entry), 'claude', 'PreToolUse'], input=payload, env=env,
                                cwd=self.project, capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"deny"', result.stdout)

    def test_the_entry_point_fails_open_on_a_broken_pointer(self):
        self.install()
        (self.home/'.config/jev/installation.json').write_text('{not json')
        env = dict(os.environ, HOME=str(self.home))
        result = subprocess.run([sys.executable, str(self.home/'.local/share/jev/bin/jev-hook'),
                                 'claude', 'UserPromptSubmit'], input='{}', env=env,
                                capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, '')
        self.assertIn('jev-hook:', result.stderr)

    def test_partial_registration_failure_restores_foreign_config(self):
        target = self.home/'.claude/settings.json'; target.parent.mkdir()
        before = b'{"env":{"FOREIGN":"preserve"}}\n'; target.write_bytes(before)
        write = installer.atomic_write
        def fail_codex(path, data):
            if path == self.home/'.codex/hooks.json':
                raise OSError('synthetic write failure')
            return write(path, data)
        with patch.object(installer, 'atomic_write', fail_codex):
            with self.assertRaises(OSError):
                self.install()
        self.assertEqual(target.read_bytes(), before)
        self.assertFalse((self.home/'.config/jev/config.json').exists())

    def test_install_backups_are_bounded_and_only_ours_are_deleted(self):
        state = self.home/'.local/state/jev'
        state.mkdir(parents=True)
        (state/'ledger.jsonl').write_text('foreign\n')
        (state/'install-backup-notes').mkdir()
        outside = self.home/'elsewhere'; outside.mkdir()
        (state/'install-backup-1').symlink_to(outside, target_is_directory=True)
        for stamp in range(100, 108):
            (state/f'install-backup-{stamp}').mkdir()
        self.install()
        names = sorted(p.name for p in state.iterdir())
        kept = [n for n in names if installer.BACKUP_NAME.fullmatch(n) and not (state/n).is_symlink()]
        self.assertEqual(len(kept), installer.DEFAULT_KEEP_INSTALL_BACKUPS)
        self.assertIn('install-backup-107', kept)
        self.assertNotIn('install-backup-100', kept)
        self.assertEqual((state/'ledger.jsonl').read_text(), 'foreign\n')
        self.assertTrue((state/'install-backup-notes').is_dir())
        self.assertTrue((state/'install-backup-1').is_symlink())
        self.assertTrue(outside.is_dir())
        self.args.keep_install_backups = 1
        self.install()
        kept = [p for p in state.iterdir() if installer.BACKUP_NAME.fullmatch(p.name) and not p.is_symlink()]
        self.assertEqual(len(kept), 1)

    def test_a_crafted_high_number_cannot_prune_this_runs_backup(self):
        state = self.home/'.local/state/jev'
        state.mkdir(parents=True)
        crafted = 'install-backup-'+'9'*30  # sorts above any time_ns stamp
        (state/crafted).mkdir()
        self.args.keep_install_backups = 1
        self.install()
        kept = [p.name for p in state.iterdir() if installer.BACKUP_NAME.fullmatch(p.name)]
        self.assertEqual(len(kept), 1)
        self.assertNotEqual(kept[0], crafted)
        self.assertTrue((state/kept[0]/'files.json').is_file())

    def test_pruning_skips_a_state_directory_that_is_a_symlink(self):
        real = self.home/'real-state'; real.mkdir()
        for stamp in range(100, 108):
            (real/f'install-backup-{stamp}').mkdir()
        link = self.home/'linked-state'; link.symlink_to(real, target_is_directory=True)
        installer.prune_install_backups(link, 1)
        self.assertEqual(len(list(real.iterdir())), 8)

    def test_update_preserves_omitted_allowlist_and_project_launcher_uses_host(self):
        self.install()
        self.args.datarim_project = None
        self.install()
        cfg = json.loads((self.home/'.config/jev/config.json').read_text())
        self.assertEqual(cfg['datarim_projects'], [str(self.project)])
        runtime = self.project/'.datarim-runtime'; runtime.mkdir()
        (runtime/'installation.json').write_text(json.dumps({'schema': 1,
            'project': str(self.project), 'host_jev': True, 'with_jev': True}))
        result = subprocess.run([sys.executable, str(ROOT/'scripts/jev.py'), '--agent=codex', '--dry-run'],
                                cwd=self.project, env=dict(os.environ, HOME=str(self.home), CODEX_BIN='/usr/bin/true'),
                                capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report['scope'], 'host')
        self.assertTrue(report['datarim_enabled'])

    def test_symlinked_registration_is_rejected_before_mutation(self):
        outside = self.home/'outside'; outside.write_text('unchanged')
        folder = self.home/'.codex'; folder.mkdir()
        (folder/'hooks.json').symlink_to(outside)
        with self.assertRaises(ValueError):
            self.install()
        self.assertEqual(outside.read_text(), 'unchanged')
        self.assertFalse((self.home/'.claude/settings.json').exists())

    def test_same_sha_cursor_install_unions_manifest_clients(self):
        """Claude then same-SHA Cursor: manifest lists both; Cursor hooks present."""
        self.args.client = ['claude']
        self.install()
        runtime = self.home/'.local/share/jev/releases'/self.sha
        self.assertEqual(json.loads((runtime/'host-installation.json').read_text())['clients'],
                         ['claude'])
        self.args.client = ['cursor']
        self.install()
        meta = json.loads((runtime/'host-installation.json').read_text())
        self.assertEqual(meta['clients'], ['claude', 'cursor'])
        cursor = json.loads((self.home/'.cursor/hooks.json').read_text())
        for event in ('beforeSubmitPrompt', 'beforeShellExecution', 'postToolUse'):
            self.assertTrue(any('jev-hook' in entry.get('command', '')
                                for entry in cursor['hooks'][event]), event)
        claude = json.loads((self.home/'.claude/settings.json').read_text())
        self.assertIn('UserPromptSubmit', claude['hooks'])

    def test_doctor_unions_live_cursor_hooks_missing_from_manifest(self):
        """Stale manifest clients=['claude'] with live Cursor hooks still doctor Cursor."""
        self.args.client = ['claude', 'cursor']
        self.install()
        runtime = self.home/'.local/share/jev/releases'/self.sha
        meta_path = runtime/'host-installation.json'
        meta = json.loads(meta_path.read_text())
        meta['clients'] = ['claude']
        meta_path.write_text(json.dumps(meta, indent=2) + '\n')
        env = dict(os.environ, HOME=str(self.home), CLAUDE_BIN='/usr/bin/true',
                   CODEX_BIN='/usr/bin/true', CURSOR_BIN='/usr/bin/true')
        run = subprocess.run([sys.executable, str(runtime/'scripts/jev.py'), 'doctor',
                              '--agent=cursor'], cwd=self.project, env=env,
                             capture_output=True, text=True, timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)
        report = json.loads(run.stdout)
        self.assertEqual(report['hook_clients'], ['claude', 'cursor'])
        self.assertEqual(report['findings'], [])
        path = self.home/'.cursor/hooks.json'
        data = json.loads(path.read_text())
        del data['hooks']['beforeSubmitPrompt']
        path.write_text(json.dumps(data, indent=2) + '\n')
        run = subprocess.run([sys.executable, str(runtime/'scripts/jev.py'), 'doctor',
                              '--agent=cursor'], cwd=self.project, env=env,
                             capture_output=True, text=True, timeout=30)
        report = json.loads(run.stdout)
        self.assertEqual(run.returncode, 1)
        self.assertIn('cursor', report['hook_clients'])
        self.assertTrue(any('cursor: Jev hook not registered for beforeSubmitPrompt' in f
                            for f in report['findings']), report['findings'])

    def test_foreign_orca_cursor_hooks_survive_merge(self):
        target = self.home/'.cursor/hooks.json'
        target.parent.mkdir()
        target.write_text(json.dumps({'version': 1, 'hooks': {
            'beforeShellExecution': [
                {'command': '/opt/orca/bin/orca-hook cursor beforeShellExecution', 'timeout': 10},
            ],
            'sessionStart': [
                {'command': '/opt/orca/bin/orca-session', 'timeout': 5},
            ],
        }}))
        self.args.client = ['cursor']
        self.install()
        data = json.loads(target.read_text())
        shell = [e['command'] for e in data['hooks']['beforeShellExecution']]
        self.assertIn('/opt/orca/bin/orca-hook cursor beforeShellExecution', shell)
        self.assertEqual(sum('jev-hook' in c for c in shell), 1)
        self.assertEqual(data['hooks']['sessionStart'][0]['command'], '/opt/orca/bin/orca-session')

    def test_antigravity_host_install_registers_gemini_hooks_and_launchers(self):
        self.args.client = ['antigravity']
        self.install()
        target = self.home/'.gemini/config/hooks.json'
        self.assertTrue(target.is_file())
        data = json.loads(target.read_text())
        self.assertIn('jev', data)
        self.assertEqual(len(data['jev']['PreInvocation']), 1)
        self.assertEqual(len(data['jev']['PreToolUse']), 1)
        self.assertEqual(len(data['jev']['PostToolUse']), 1)
        self.assertIn('jev-hook antigravity PreInvocation', data['jev']['PreInvocation'][0]['command'])
        self.assertIn('jev-hook antigravity PreToolUse', data['jev']['PreToolUse'][0]['hooks'][0]['command'])
        self.assertIn('jev-hook antigravity PostToolUse', data['jev']['PostToolUse'][0]['hooks'][0]['command'])
        for name in ('jevagy', 'jevantigravity'):
            launcher = self.home/'.local/bin'/name
            self.assertTrue(launcher.is_file(), name)
            self.assertIn("--agent=antigravity", launcher.read_text())



    def test_minimax_host_install_registers_hooks_and_launcher(self):
        self.args.client = ['minimax']
        self.install()
        target = self.home/'.minimax/hooks.json'
        self.assertTrue(target.is_file())
        data = json.loads(target.read_text())
        self.assertTrue(data.get('enabled'))
        self.assertIn('hooks', data)
        self.assertEqual(len(data['hooks']['UserPromptSubmit']), 1)
        self.assertEqual(len(data['hooks']['PreToolUse']), 1)
        self.assertEqual(len(data['hooks']['PostToolUse']), 1)
        self.assertEqual(data['hooks']['PreToolUse'][0]['matcher'], 'bash|write|edit')
        self.assertIn('jev-hook minimax UserPromptSubmit', data['hooks']['UserPromptSubmit'][0]['hooks'][0]['command'])
        self.assertIn('jev-hook minimax PreToolUse', data['hooks']['PreToolUse'][0]['hooks'][0]['command'])
        launcher = self.home/'.local/bin'/'jevminimax'
        self.assertTrue(launcher.is_file())
        self.assertIn('--agent=minimax', launcher.read_text())


    def test_minimax_host_and_reporting_hooks_coexist_in_both_orders(self):
        """The host Jev hook and the standalone reporting hook write the same
        ~/.minimax/hooks.json. Whichever writes last must keep the other's
        entries: a coexistence bug would silently disable the safety floor."""
        source = self.home / 'reporting-source'
        (source / 'references').mkdir(parents=True)
        (source / 'SKILL.md').write_text('---\nname: human-outcome-reporting\n---\nPolicy\n')
        (source / 'references' / 'profile.md').write_text('Profile\n')

        def reporting_install():
            out = subprocess.run(
                [sys.executable, str(ROOT / 'scripts/human_reporting_install.py'), 'install',
                 '--home', str(self.home), '--source', str(source), '--agents', 'minimax'],
                text=True, capture_output=True)
            self.assertEqual(out.returncode, 0, out.stderr + out.stdout)

        target = self.home / '.minimax/hooks.json'
        self.args.client = ['minimax']

        # Order 1: the host Jev hook first.
        self.install()
        reporting_install()
        data = json.loads(target.read_text())
        self.assertTrue(data.get('enabled'))
        self.assertIn('jev-hook minimax PreToolUse', data['hooks']['PreToolUse'][0]['hooks'][0]['command'])
        self.assertEqual(len(data['hooks']['SessionStart']), 1)
        self.assertIn('human-outcome-reporting', data['hooks']['SessionStart'][0]['hooks'][0]['command'])

        # Order 2: the standalone reporting hook first, in a second home.
        self.temp2 = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp2.cleanup)
        self.home = Path(self.temp2.name).resolve()
        self.project = self.home / 'project'
        self.project.mkdir()
        self.args.home = str(self.home)
        self.args.datarim_project = [str(self.project)]
        source = self.home / 'reporting-source'
        (source / 'references').mkdir(parents=True)
        (source / 'SKILL.md').write_text('---\nname: human-outcome-reporting\n---\nPolicy\n')
        (source / 'references' / 'profile.md').write_text('Profile\n')
        reporting_install()
        self.install()
        target = self.home / '.minimax/hooks.json'
        data = json.loads(target.read_text())
        self.assertTrue(data.get('enabled'))
        self.assertIn('jev-hook minimax PreToolUse', data['hooks']['PreToolUse'][0]['hooks'][0]['command'])
        self.assertEqual(len(data['hooks']['SessionStart']), 1)
        self.assertIn('human-outcome-reporting', data['hooks']['SessionStart'][0]['hooks'][0]['command'])

    def test_minimax_project_hook_state_merges_and_preserves_neighbors(self):
        import jev_host_install as jhi
        data_dir = self.home / 'mm-data'
        runtime = self.home / 'runtime'
        (runtime / 'scripts').mkdir(parents=True)
        (runtime / 'scripts' / 'jev_hook.py').write_text('# stub\n')
        foreign = {'version': 1, 'projects': {'/other': {'enabled': True, 'hooks': {'h_deadbeefdeadbeef': True}}}}
        state_path = data_dir / 'hook-settings' / 'state.json'
        state_path.parent.mkdir(parents=True)
        state_path.write_text(json.dumps(foreign))
        config = jhi.merge_hooks({}, 'minimax', runtime, [runtime])
        jhi.sync_minimax_project_hook_state(self.home / 'proj', config, data_dir=data_dir, enable=True)
        state = json.loads(state_path.read_text())
        self.assertEqual(state['projects']['/other'], foreign['projects']['/other'])
        project_key = str((self.home / 'proj').resolve())
        self.assertTrue(state['projects'][project_key]['enabled'])
        self.assertEqual(len(state['projects'][project_key]['hooks']), 3)
        # Compact JSON id form: no spaces after commas/colons.
        sample_id = next(iter(state['projects'][project_key]['hooks']))
        self.assertTrue(sample_id.startswith('h_'))
        self.assertEqual(len(sample_id), 18)
        jhi.sync_minimax_project_hook_state(self.home / 'proj', {}, data_dir=data_dir, enable=False)
        state = json.loads(state_path.read_text())
        self.assertNotIn(project_key, state['projects'])
        self.assertIn('/other', state['projects'])


class StableInterpreter(unittest.TestCase):
    """Hook commands must survive an interpreter upgrade: a versioned path
    (`.../python@3.14/bin/python3.14`) breaks every hook at the next one."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name).resolve()
        self.pinned = base/'opt/python@3.99/bin/python3.99'
        self.pinned.parent.mkdir(parents=True)
        self.pinned.write_text('#!/bin/sh\n')
        self.pinned.chmod(0o755)
        self.bin = base/'bin'
        self.bin.mkdir()

    def test_an_unversioned_name_for_the_same_interpreter_is_preferred(self):
        (self.bin/'python3').symlink_to(self.pinned)
        self.assertEqual(installer.hook_interpreter(str(self.pinned), str(self.bin)), str(self.bin/'python3'))

    def test_a_different_interpreter_on_path_is_not_substituted(self):
        other = self.bin/'python3'
        other.write_text('#!/bin/sh\n')
        other.chmod(0o755)
        self.assertEqual(installer.hook_interpreter(str(self.pinned), str(self.bin)), str(self.pinned))

    def test_an_unversioned_executable_is_kept(self):
        self.assertEqual(installer.hook_interpreter('/usr/bin/python3', str(self.bin)), '/usr/bin/python3')

    def test_registered_commands_use_it(self):
        (self.bin/'python3').symlink_to(self.pinned)
        with patch.object(installer.sys, 'executable', str(self.pinned)), \
                patch.dict(os.environ, {'PATH': str(self.bin)}):
            merged = installer.merge_hooks({}, 'codex', Path('/r'), [Path('/r')])
        commands = [h['command'] for groups in merged['hooks'].values() for g in groups for h in g['hooks']]
        self.assertTrue(commands)
        self.assertTrue(all(c.startswith(str(self.bin/'python3') + ' ') for c in commands), commands)
        self.assertFalse(any('3.99' in c for c in commands))


if __name__ == '__main__':
    unittest.main()
