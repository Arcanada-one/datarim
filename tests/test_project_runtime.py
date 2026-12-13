"""Project isolation, lossless installation and CLI boundary regression tests."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from argparse import Namespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from project_scope import ScopeError, project_root
import project_install


def scripted_install(command, **kwargs):
    """Run the installer the way a script or CI must: once, then again with the
    answers token that refusal printed. There is no switch that skips it."""
    import re
    first = subprocess.run(command, capture_output=True, text=True, **kwargs)
    match = re.search(r'--answers ([0-9a-f]+) <flags>', first.stderr)
    if first.returncode == 2 and match:
        return subprocess.run([*command, '--answers', match.group(1)], capture_output=True, text=True, **kwargs)
    return first


def issue_token_for_fresh_installs(test):
    """Patch the answers gate so each fresh, fully answered install in `test`
    carries a token issued the way a refusal issues one; the real gate still
    validates and consumes it."""
    real_gate = project_install.answers_gate
    def gate(args, root, **kwargs):
        if not project_install.missing_answers(args) and not (root/'.datarim-runtime/installation.json').is_file():
            args.answers = project_install.issue_answers_token(root)
        return real_gate(args, root, **kwargs)
    for patcher in (patch.object(project_install, 'answers_gate', gate),
                    patch.dict(os.environ, {'XDG_STATE_HOME': str(Path(test.tmp.name)/'state')})):
        patcher.start()
        test.addCleanup(patcher.stop)


class ProjectScopeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()/'project'
        self.root.mkdir()

    def mark(self):
        runtime = self.root/'.datarim-runtime'
        runtime.mkdir()
        (runtime/'installation.json').write_text(json.dumps({'schema': 1, 'project': str(self.root)}))

    def test_no_home_or_neighbor_fallback(self):
        self.mark()
        sibling = self.root.parent/'project-elsewhere'
        sibling.mkdir()
        with self.assertRaises(ScopeError):
            project_root(sibling)

    def test_nested_repository_requires_explicit_context(self):
        self.mark()
        nested = self.root/'child'
        nested.mkdir()
        (nested/'.git').mkdir()
        with self.assertRaises(ScopeError):
            project_root(nested)
        manifest = self.root/'.datarim-runtime/installation.json'
        data = json.loads(manifest.read_text())
        data['contexts'] = ['child']
        manifest.write_text(json.dumps(data))
        self.assertEqual(project_root(nested), self.root)

    def test_scope_rejects_copied_installation(self):
        self.mark()
        moved = self.root.with_name('moved')
        self.root.rename(moved)
        with self.assertRaises(ScopeError):
            project_root(moved)

    def test_symlink_escape_cannot_write_credentials(self):
        outside = self.root.parent/'outside'
        outside.mkdir()
        (self.root/'config').symlink_to(outside)
        with self.assertRaises(ValueError):
            project_install.safe_path(self.root, 'config/credentials/jev/api-key')

    def test_rule_merge_preserves_foreign_instructions(self):
        original = '# Client rules\nKeep every production boundary.\n'
        once = project_install.replace_block(original, project_install.BEGIN+'\nnew\n'+project_install.END)
        twice = project_install.replace_block(once, project_install.BEGIN+'\nupdated\n'+project_install.END)
        self.assertIn('Keep every production boundary.', twice)
        self.assertEqual(twice.count(project_install.BEGIN), 1)
        self.assertNotIn('\nnew\n', twice)

    def test_no_task_state_in_product(self):
        self.assertFalse((ROOT/'datarim').exists())
        self.assertTrue((ROOT/'AGENTS.md').is_file())
        self.assertFalse((ROOT/'AGENTS.md').is_symlink())
        self.assertFalse((ROOT/'CLAUDE.md').exists())

    def source_paths(self):
        source = Path(self.tmp.name).resolve() / 'source'
        nested = source / 'nested'
        nested.mkdir(parents=True)
        return source, nested

    def test_product_source_and_ancestor_are_not_consumer_projects(self):
        source, _ = self.source_paths()
        with patch.object(project_install, 'SOURCE', source):
            for target in (source, source.parent):
                with self.subTest(target=target), self.assertRaisesRegex(ValueError, 'product source'):
                    project_install.project_directory(target)

    def test_nested_source_directory_is_not_a_consumer_project(self):
        source, nested = self.source_paths()
        with patch.object(project_install, 'SOURCE', source):
            with self.assertRaisesRegex(ValueError, 'product source'):
                project_install.project_directory(nested)

    def test_symlink_into_source_is_not_a_consumer_project(self):
        source, nested = self.source_paths()
        alias = Path(self.tmp.name) / 'source-alias'
        alias.symlink_to(nested, target_is_directory=True)
        with patch.object(project_install, 'SOURCE', source):
            with self.assertRaisesRegex(ValueError, 'product source'):
                project_install.project_directory(alias)

    def test_distinct_sibling_project_with_shared_prefix_is_allowed(self):
        source, _ = self.source_paths()
        sibling = source.with_name('source-consumer')
        sibling.mkdir()
        with patch.object(project_install, 'SOURCE', source):
            self.assertEqual(project_install.project_directory(sibling), sibling.resolve())

    def test_source_descendant_refusal_precedes_install_and_uninstall_effects(self):
        source, nested = self.source_paths()
        args = Namespace(project=str(nested), dry_run=False)
        with patch.object(project_install, 'SOURCE', source), \
             patch.object(project_install, 'answers_gate') as answers, \
             patch.object(project_install, 'project_lock') as lock, \
             patch.object(project_install, '_install') as install, \
             patch.object(project_install, '_uninstall') as uninstall:
            for entrypoint in (project_install.install, project_install.uninstall):
                with self.subTest(entrypoint=entrypoint.__name__):
                    with self.assertRaisesRegex(ValueError, 'product source'):
                        entrypoint(args)
            answers.assert_not_called()
            lock.assert_not_called()
            install.assert_not_called()
            uninstall.assert_not_called()

    #: History that records what earlier releases did; not instructions.
    DOC_HISTORY = ('CHANGELOG.md', 'JEV-V2-NOTES.md', 'JEV-INTEGRATION-REPORT.md',
                   'documentation/archive/', 'documentation/plans/', 'documentation/evolution/',
                   'documentation/how-to/evolution-log.md')

    @staticmethod
    def pre_answered_install_commands(text):
        """Fresh-install commands in `text` that already carry an answer.

        A summarizing fetch keeps complete command lines and drops every "ask
        the user first" sentence around them: an agent copied one with
        --without-jev and never asked. Continuation lines are joined, inline
        code spans may wrap, and a trailing comment does not count. Update and
        uninstall commands, and lines marked `not a user install`, are exempt.
        """
        import re
        joined = re.sub(r'\\\n\s*', ' ', text)
        candidates = joined.splitlines() + [' '.join(m.split()) for m in re.findall(r'`([^`]+)`', joined)]
        found = []
        for line in candidates:
            if not re.search(r'(install\.sh|project_install\.py)\s', line) or '--project' not in line:
                continue
            if '--uninstall' in line or 'not a user install' in line or re.search(r'#\s*update\b', line):
                continue
            command = line.split(' #', 1)[0]
            if re.search(r'--with-jev|--without-jev|--client\b', command):
                found.append(line.strip())
        return found

    def test_no_doc_shows_a_fresh_install_command_with_the_answers(self):
        found = {}
        listed = subprocess.run(['git', '-C', str(ROOT), 'ls-files', '*.md'], capture_output=True, text=True)
        names = listed.stdout.split() or [str(p.relative_to(ROOT)) for p in ROOT.rglob('*.md')]
        for name in names:
            if name.startswith(self.DOC_HISTORY):
                continue
            hits = self.pre_answered_install_commands((ROOT/name).read_text(errors='replace'))
            if hits:
                found[name] = hits
        self.assertEqual(found, {})

    def test_no_doc_carries_an_answers_token_or_the_rerun_line(self):
        """Both exist only in the installer's refusal output."""
        import re
        listed = subprocess.run(['git', '-C', str(ROOT), 'ls-files', '*.md'], capture_output=True, text=True)
        found = []
        for name in listed.stdout.split():
            if name.startswith(self.DOC_HISTORY):
                continue
            text = (ROOT/name).read_text(errors='replace')
            if re.search(r'--answers[ =][0-9a-f]{6,}', text) or "Rerun with the user's answers" in text:
                found.append(name)
        self.assertEqual(found, [])

    def test_the_doc_scan_catches_the_shapes_that_leaked(self):
        leaked = ('./install.sh --project "$PROJECT" --init --without-jev',
                  'python3 scripts/project_install.py --project /p \\\n  --init --with-jev --host-jev',
                  'Run `./install.sh --project /p\n--with-jev` for this project',
                  './install.sh --project P --client claude')
        for text in leaked:
            self.assertTrue(self.pre_answered_install_commands(text), text)
        allowed = ('./install.sh --project "$PROJECT"   # prints the questions; flags: --with-jev',
                   './install.sh --project "$PROJECT" --uninstall',
                   './update.sh --project "$PROJECT" --without-jev',
                   './install.sh --project P --client all   # scratch test project, not a user install')
        for text in allowed:
            self.assertFalse(self.pre_answered_install_commands(text), text)

    def test_installer_rejects_global_flags(self):
        run = subprocess.run([str(ROOT/'install.sh'), '--with-claude'], capture_output=True, text=True)
        self.assertEqual(run.returncode, 2)
        self.assertIn('--project', run.stderr)


class InstallationLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name).resolve()
        self.source, self.project = base/'source', base/'project'
        self.source.mkdir()
        self.project.mkdir()
        for name in ('agents', 'skills', 'commands'):
            (self.source/name).mkdir()
        (self.source/'skills/testing').mkdir()
        (self.source/'skills/testing/SKILL.md').write_text('---\nname: testing\n---\nTest behavior.\n')
        (self.source/'commands/dr-do.md').write_text('Run the task.\n')
        (self.source/'AGENTS.md').write_text('# Framework\n')
        (self.source/'VERSION').write_text('test\n')
        (self.project/'AGENTS.md').write_text('# Original project rules\n')
        (self.project/'.gitignore').write_text('/build/\n')
        self.args = Namespace(project=str(self.project), with_jev=False, permissions='ask',
                              client=project_install.CLIENTS, context=[], dry_run=False, init=True,
                              host_jev=False)
        self.source_patch = patch.object(project_install, 'SOURCE', self.source)
        self.source_patch.start()
        self.addCleanup(self.source_patch.stop)
        # Scripted installs: no terminal, and the answers token a refusal would print.
        patcher = patch.object(project_install, 'is_interactive', return_value=False)
        patcher.start()
        self.addCleanup(patcher.stop)
        # Keep MiniMax project hook-state writes inside the temp tree.
        self.minimax_data = base / 'minimax-data'
        self.minimax_data.mkdir()
        env_patch = patch.dict(os.environ, {'MINIMAX_DATA_DIR': str(self.minimax_data)})
        env_patch.start()
        self.addCleanup(env_patch.stop)
        issue_token_for_fresh_installs(self)

    def test_install_update_uninstall_leaves_shared_files_alone(self):
        project_install.install(self.args)
        self.assertEqual((self.project/'AGENTS.md').read_text(), '# Original project rules\n')
        self.assertEqual((self.project/'.gitignore').read_text(), '/build/\n')
        # Only the commands are entry points; framework skills load on demand.
        self.assertFalse((self.project/'.agents/skills/testing').exists())
        for name in ('.agents/skills/dr-do/SKILL.md', '.cursor/skills/dr-do/SKILL.md',
                     '.claude/commands/dr-do.md'):
            self.assertTrue((self.project/name).is_file(), name)
        self.assertFalse((self.project/'.claude/skills/dr-do').exists())
        manifest = self.project/'.datarim-runtime/installation.json'
        before = manifest.stat().st_mtime_ns
        project_install.install(self.args)
        self.assertEqual(manifest.stat().st_mtime_ns, before)
        (self.source/'VERSION').write_text('new version\n')
        project_install.install(self.args)
        project_install.uninstall(self.args)
        self.assertEqual((self.project/'AGENTS.md').read_text(), '# Original project rules\n')
        self.assertEqual((self.project/'.gitignore').read_text(), '/build/\n')
        self.assertFalse((self.project/'.agents/skills/dr-do/SKILL.md').exists())
        self.assertTrue((self.project/'datarim/tasks.md').is_file())
        self.assertEqual((self.project/'.datarim-uninstalled').stat().st_mode & 0o077, 0)

    def test_every_command_carries_the_runtime_and_keeps_its_frontmatter_first(self):
        (self.source/'commands/dr-plan.md').write_text('---\nname: dr-plan\ndescription: Plan.\n---\n\n# Plan\n')
        project_install.install(self.args)
        runtime = str(self.project/'.datarim-runtime')
        plan = (self.project/'.claude/commands/dr-plan.md').read_text()
        self.assertTrue(plan.startswith('---\nname: dr-plan\ndescription: Plan.\n---\n'))
        self.assertIn(f'`{runtime}/AGENTS.md`', plan)
        self.assertIn('# Plan', plan)
        do = (self.project/'.claude/commands/dr-do.md').read_text()
        self.assertTrue(do.startswith('> **Datarim**'))
        stub = (self.project/'.agents/skills/dr-do/SKILL.md').read_text()
        self.assertIn(f'`{runtime}/commands/dr-do.md`', stub)

    def test_expose_skills_is_opt_in_and_sticky(self):
        project_install.install(Namespace(**{**vars(self.args), 'expose_skills': True}))
        self.assertTrue((self.project/'.claude/skills/testing/SKILL.md').is_file())
        (self.source/'VERSION').write_text('next\n')
        project_install.install(self.args)
        self.assertTrue((self.project/'.claude/skills/testing/SKILL.md').is_file())

    def test_retiring_exposed_skills_leaves_no_empty_directories(self):
        """Measured on a real project: withdrawing the skills left 105 empty
        `.claude/skills/<name>/` directories behind."""
        project_install.install(Namespace(**{**vars(self.args), 'expose_skills': True}))
        manifest = json.loads((self.project/'.datarim-runtime/installation.json').read_text())
        manifest['expose_skills'] = False  # as recorded by a release before the flag
        (self.project/'.datarim-runtime/installation.json').write_text(json.dumps(manifest))
        (self.project/'.claude/skills/mine').mkdir()
        (self.source/'VERSION').write_text('next\n')
        project_install.install(self.args)
        self.assertFalse((self.project/'.claude/skills/testing').exists())
        self.assertTrue((self.project/'.claude/skills/mine').is_dir(), 'a directory we did not empty stays')
        self.assertTrue((self.project/'.claude').is_dir(), 'the client directory itself stays')

    def test_uninstall_leaves_no_empty_directories_it_created(self):
        project_install.install(self.args)
        project_install.uninstall(self.args)
        empty = [str(d.relative_to(self.project)) for d in self.project.rglob('*')
                 if d.is_dir() and d.parent != self.project and not any(d.iterdir())
                 and '.datarim-uninstalled' not in d.parts]  # the backup is kept whole
        self.assertEqual(empty, [])

    def test_an_older_install_releases_agents_md_and_gitignore_without_deleting_them(self):
        """Earlier releases managed both files; files that leave management are
        otherwise deleted. These two are the project's own and must survive."""
        project_install.install(self.args)
        runtime = self.project/'.datarim-runtime'
        agents = '# Original project rules\n\n' + project_install.BEGIN + '\nold block\n' + project_install.END + '\n'
        ignore = project_install.private_ignores('/build/\n')
        (self.project/'AGENTS.md').write_text(agents + 'Later operator line\n')
        (self.project/'.gitignore').write_text(ignore)
        manifest = json.loads((runtime/'installation.json').read_text())
        manifest['files']['AGENTS.md'] = project_install.digest((agents + 'Later operator line\n').encode())
        manifest['files']['.gitignore'] = project_install.digest(ignore.encode())
        (runtime/'installation.json').write_text(json.dumps(manifest))
        originals = json.loads((runtime/'original-files.json').read_text())
        originals.update({'AGENTS.md': '# Original project rules\n', '.gitignore': '/build/\n'})
        (runtime/'original-files.json').write_text(json.dumps(originals))
        (self.source/'VERSION').write_text('release\n')
        project_install.install(self.args)
        self.assertEqual((self.project/'AGENTS.md').read_text(),
                         '# Original project rules\n\nLater operator line\n')
        self.assertEqual((self.project/'.gitignore').read_text(), '/build/\n')
        after = json.loads((runtime/'installation.json').read_text())['files']
        self.assertNotIn('AGENTS.md', after)
        self.assertNotIn('.gitignore', after)
        # Released means released: a later edit survives an uninstall.
        (self.project/'AGENTS.md').write_text('# Rewritten by the operator\n')
        project_install.uninstall(self.args)
        self.assertEqual((self.project/'AGENTS.md').read_text(), '# Rewritten by the operator\n')

    def test_a_git_project_shows_nothing_in_status(self):
        subprocess.run(['git', 'init', '-q', str(self.project)], check=True)
        subprocess.run(['git', '-C', str(self.project), 'add', '-A'], check=True)
        subprocess.run(['git', '-C', str(self.project), '-c', 'user.email=t@t', '-c', 'user.name=t',
                        'commit', '-qm', 'init'], check=True)
        project_install.install(self.args)
        status = subprocess.run(['git', '-C', str(self.project), 'status', '--porcelain'],
                                capture_output=True, text=True, check=True).stdout
        self.assertEqual(status, '')
        project_install.uninstall(self.args)
        status = subprocess.run(['git', '-C', str(self.project), 'status', '--porcelain'],
                                capture_output=True, text=True, check=True).stdout
        # Keys, task state and the recovery bundle stay, and stay hidden.
        self.assertEqual(status, '')
        exclude = (self.project/'.git/info/exclude').read_text()
        self.assertIn('/datarim/', exclude)
        self.assertNotIn('/.claude/commands/dr-do.md', exclude)

    def test_a_project_inside_a_larger_repository_gets_prefixed_rules(self):
        repo = self.project.parent/'monorepo'
        sub = repo/'apps/site'
        sub.mkdir(parents=True)
        subprocess.run(['git', 'init', '-q', str(repo)], check=True)
        project_install.install(Namespace(**{**vars(self.args), 'project': str(sub)}))
        exclude = (repo/'.git/info/exclude').read_text()
        self.assertIn('/apps/site/.datarim-runtime/', exclude)
        self.assertIn('/apps/site/.claude/commands/dr-do.md', exclude)
        status = subprocess.run(['git', '-C', str(repo), 'status', '--porcelain'],
                                capture_output=True, text=True, check=True).stdout
        self.assertEqual(status, '')

    def test_an_existing_claude_md_is_left_alone(self):
        (self.project/'CLAUDE.md').write_text('Always answer in French.\n')
        project_install.install(self.args)
        self.assertEqual((self.project/'CLAUDE.md').read_text(), 'Always answer in French.\n')

    # -- choosing clients ----------------------------------------------------

    def with_args(self, **changes):
        if changes.get('with_jev'):
            config = self.source/'plugins/dr-jev-control/config/jev-control.json'
            config.parent.mkdir(parents=True, exist_ok=True)
            config.write_text('{"telemetry": {}}\n')
        return Namespace(**{**vars(self.args), **changes})

    def test_client_selection_writes_only_that_clients_files_and_hooks(self):
        project_install.install(self.with_args(client=('codex',), with_jev=True))
        self.assertTrue((self.project/'.agents/skills/dr-do/SKILL.md').is_file())
        self.assertTrue((self.project/'.codex/hooks.json').is_file())
        for name in ('.claude/commands/dr-do.md', '.cursor/skills/dr-do/SKILL.md',
                     '.claude/settings.local.json', '.cursor/hooks.json'):
            self.assertFalse((self.project/name).exists(), name)
        manifest = json.loads((self.project/'.datarim-runtime/installation.json').read_text())
        self.assertEqual(manifest['clients'], ['codex'])

    def test_an_update_without_the_option_keeps_the_recorded_clients(self):
        project_install.install(self.with_args(client=('claude', 'cursor')))
        (self.source/'VERSION').write_text('next\n')
        project_install.install(self.with_args(client=None))
        self.assertTrue((self.project/'.claude/commands/dr-do.md').is_file())
        self.assertTrue((self.project/'.cursor/skills/dr-do/SKILL.md').is_file())
        self.assertFalse((self.project/'.agents/skills/dr-do/SKILL.md').exists())

    def test_an_install_recorded_before_the_option_means_all_clients(self):
        project_install.install(self.args)
        manifest_path = self.project/'.datarim-runtime/installation.json'
        manifest = json.loads(manifest_path.read_text())
        del manifest['clients']
        manifest_path.write_text(json.dumps(manifest))
        (self.source/'VERSION').write_text('next\n')
        project_install.install(self.args)
        for name in ('.claude/commands/dr-do.md', '.agents/skills/dr-do/SKILL.md', '.cursor/skills/dr-do/SKILL.md'):
            self.assertTrue((self.project/name).is_file(), name)

    def test_removing_a_client_removes_its_files_and_only_its_hooks(self):
        cursor_hooks = self.project/'.cursor/hooks.json'
        cursor_hooks.parent.mkdir()
        cursor_hooks.write_text(json.dumps({'version': 1, 'hooks': {'beforeShellExecution': [
            {'command': 'foreign-guard'}]}}))
        project_install.install(self.with_args(with_jev=True))
        self.assertIn('jev_hook.py', (self.project/'.claude/settings.local.json').read_text())
        project_install.install(self.with_args(with_jev=True, client=('codex',)))
        # Created by the install and holding only Jev entries: removed.
        self.assertFalse((self.project/'.claude/settings.local.json').exists())
        self.assertFalse((self.project/'.claude/commands/dr-do.md').exists())
        self.assertFalse((self.project/'.cursor/skills/dr-do/SKILL.md').exists())
        # The project's own file: Jev's entries leave, the foreign one stays.
        kept = json.loads(cursor_hooks.read_text())
        self.assertEqual(kept['hooks']['beforeShellExecution'], [{'command': 'foreign-guard'}])
        self.assertNotIn('jev_hook.py', cursor_hooks.read_text())
        self.assertIn('jev_hook.py', (self.project/'.codex/hooks.json').read_text())
        project_install.uninstall(self.args)
        self.assertEqual(json.loads(cursor_hooks.read_text())['hooks']['beforeShellExecution'],
                         [{'command': 'foreign-guard'}])

    def test_a_file_created_where_a_retired_one_was_survives_uninstall(self):
        project_install.install(self.args)
        project_install.install(self.with_args(client=('codex',)))
        mine = self.project/'.claude/commands/dr-do.md'
        mine.parent.mkdir(parents=True, exist_ok=True)
        mine.write_text('# My own command\n')
        project_install.uninstall(self.args)
        self.assertEqual(mine.read_text(), '# My own command\n')

    # -- remembered choices ---------------------------------------------------
    # An update without --with-jev used to withdraw the project's Jev hooks and
    # its jev-config.json; one without --context withdrew nested repositories.

    def update(self, **changes):
        (self.source/'VERSION').write_text(f'update {changes}\n')
        base = {k: v for k, v in vars(self.args).items() if k not in ('with_jev', 'context')}
        project_install.install(Namespace(**{**base, **changes}))

    def manifest(self):
        return json.loads((self.project/'.datarim-runtime/installation.json').read_text())

    def test_an_update_without_the_flag_keeps_jev(self):
        project_install.install(self.with_args(with_jev=True))
        self.update()
        self.assertTrue(self.manifest()['with_jev'])
        self.assertTrue((self.project/'.datarim-runtime/jev-config.json').is_file())
        for name in project_install.HOOK_CONFIGS:
            self.assertIn('jev_hook.py', (self.project/name).read_text(), name)

    def test_without_jev_withdraws_the_hooks_and_keeps_the_key(self):
        project_install.install(self.with_args(with_jev=True))
        key = self.project/'config/credentials/jev/api-key'
        self.assertTrue(key.is_file())
        self.update(with_jev=False)
        self.assertFalse(self.manifest()['with_jev'])
        self.assertFalse((self.project/'.datarim-runtime/jev-config.json').exists())
        for name in project_install.HOOK_CONFIGS:
            self.assertFalse((self.project/name).exists(), name)
        self.assertTrue(key.is_file())
        self.update()
        self.assertFalse(self.manifest()['with_jev'], 'turning Jev off is remembered too')

    def test_without_jev_keeps_foreign_hooks_in_a_shared_file(self):
        hooks = self.project/'.cursor/hooks.json'
        hooks.parent.mkdir()
        hooks.write_text(json.dumps({'version': 1, 'hooks': {'beforeShellExecution': [{'command': 'foreign-guard'}]}}))
        project_install.install(self.with_args(with_jev=True))
        self.update(with_jev=False)
        self.assertEqual(json.loads(hooks.read_text())['hooks']['beforeShellExecution'], [{'command': 'foreign-guard'}])

    def test_contexts_are_remembered_until_withdrawn(self):
        nested = self.project/'child'
        (nested/'.git').mkdir(parents=True)
        project_install.install(self.with_args(context=['child']))
        self.update()
        self.assertEqual(self.manifest()['contexts'], ['child'])
        self.update(no_context=True)
        self.assertEqual(self.manifest()['contexts'], [])

    def test_host_jev_needs_jev_even_when_remembered(self):
        with self.assertRaisesRegex(ValueError, 'requires --with-jev'):
            project_install.remembered_choices(Namespace(with_jev=None, host_jev=True, context=None), {})
        self.assertEqual(project_install.remembered_choices(
            Namespace(with_jev=None, host_jev=None, context=None),
            {'with_jev': True, 'host_jev': True, 'contexts': ['a']}), (True, True, ['a']))
        self.assertEqual(project_install.remembered_choices(
            Namespace(with_jev=False, host_jev=None, context=None),
            {'with_jev': True, 'host_jev': True}), (False, False, []))

    def test_the_command_line_remembers_jev_through_update_sh(self):
        project_install.install(self.with_args(with_jev=True))
        with patch.object(sys, 'argv', ['project_install.py', '--project', str(self.project)]):
            (self.source/'VERSION').write_text('cli\n')
            self.assertEqual(project_install.main(), 0)
        self.assertTrue(self.manifest()['with_jev'])
        with patch.object(sys, 'argv', ['project_install.py', '--project', str(self.project), '--without-jev']):
            self.assertEqual(project_install.main(), 0)
        self.assertFalse(self.manifest()['with_jev'])

    # -- a fresh install needs an explicit Jev choice --------------------------

    def fresh(self, **changes):
        base = {k: v for k, v in vars(self.args).items() if k != 'with_jev'}
        return Namespace(**{**base, **changes})

    def test_a_fresh_install_without_a_choice_is_refused_before_any_write(self):
        with self.assertRaisesRegex(project_install.ChoiceRequired, 'Ask the user these questions'):
            project_install.install(self.fresh())
        self.assertEqual(sorted(p.name for p in self.project.iterdir()), ['.gitignore', 'AGENTS.md'])
        self.assertFalse((self.project/'.datarim-runtime').exists())
        self.assertFalse((self.project/'datarim').exists())

    def test_a_dry_run_without_a_choice_is_refused_and_prints_no_plan(self):
        """An agent that copied a quick line read the printed plan as leave to
        install; a dry run must not stand in for the user's answer."""
        import contextlib, io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            with self.assertRaises(project_install.ChoiceRequired):
                project_install.install(self.fresh(dry_run=True))
        self.assertEqual(out.getvalue(), '')
        self.assertFalse((self.project/'.datarim-runtime').exists())

    def test_the_printed_questions_match_install_md(self):
        text = project_install.CHOICE_QUESTIONS
        text = project_install.refusal_text(self.project, 'feedc0de')
        for needle in ('STOP. Nothing was installed. Ask the user these questions and wait for the answers. '
                       'Do not choose for them.', 'works WITHOUT any key', '"no key" is not a reason',
                       '--without-jev', '--with-jev', '--host-jev', '--client',
                       '--permissions ask', '--permissions full', '--init', '--expose-skills', 'release tag',
                       'main', f"Rerun with the user's answers: ./install.sh --project {self.project} "
                               '--answers feedc0de <flags>'):
            self.assertIn(needle, text)
        self.assertIn('a new token replaces any earlier one', text)
        lines = text.splitlines()
        self.assertIn('preserving all choices and defaults; do not recommend an answer', lines[1])
        self.assertIn('still ask every question below that they have not answered', lines[1])
        self.assertIn('explicit reply-language request or the resolved reply preference', lines[1])
        self.assertIn('English (en) fallback', lines[1])
        self.assertIn('do not infer language from the latest message', lines[1])
        self.assertIn('preserving each installation question, choice and default', lines[1])
        self.assertNotIn("Reply in the user's language", lines[1])
        self.assertIn(project_install.CHOICE_QUESTIONS.strip(), text)
        self.assertIn("The user's answers must cover all six questions.", lines)
        self.assertGreater(lines.index("The user's answers must cover all six questions."),
                           next(i for i, l in enumerate(lines) if l.startswith('6. ')))
        self.assertNotIn('NONINTERACTIVE', text)
        self.assertNotIn('NONINTERACTIVE', (ROOT/'scripts/project_install.py').read_text())

    def test_the_refusal_never_mentions_claude_md_or_the_retired_flag(self):
        for has_agents in (True, False):
            if not has_agents:
                (self.project/'AGENTS.md').unlink()
            text = project_install.refusal_text(self.project, 'feedc0de', self.with_args(claude_import=True))
            self.assertNotIn('CLAUDE.md', text)
            self.assertNotIn('claude-import', text)

    def test_no_source_constant_carries_the_rerun_line_or_a_token(self):
        for name in ('CHOICE_QUESTIONS', 'FLAG_TABLE'):
            value = getattr(project_install, name)
            self.assertNotIn('--answers', value, name)
            self.assertNotIn('Rerun', value, name)
        source = (ROOT/'scripts/project_install.py').read_text()
        self.assertIn('An agent reading\n# it here has not been given the user\'s answers', source)

    def test_every_question_states_its_default_and_install_md_agrees(self):
        import re
        text = project_install.CHOICE_QUESTIONS
        table = {}
        for line in (ROOT/'INSTALL.md').read_text().splitlines():
            cells = [c.strip() for c in line.strip().strip('|').split('|')]
            if len(cells) == 3 and re.fullmatch(r'\d+a?', cells[0]):
                table[cells[0]] = cells[2].replace('`', '')
        rows = {'jev': '1', 'clients': '2', 'permission': '3', 'init': '4',
                'expose_skills': '5', 'release': '6'}
        self.assertEqual(set(rows), set(project_install.QUESTION_DEFAULTS))
        for key, default in project_install.QUESTION_DEFAULTS.items():
            self.assertIn(f'Default: {default}', text, key)
            self.assertIn(default, table[rows[key]], key)

    def test_defaults_come_after_the_questions_and_only_when_the_user_said_so(self):
        text = project_install.refusal_text(self.project, 'feedc0de')
        self.assertNotIn('"defaults"', project_install.FLAG_TABLE)
        line = next(l for l in text.splitlines() if l.startswith("Only when the user said 'defaults':"))
        for flag in ('--without-jev', '--client', '--init', '--permissions ask'):
            self.assertIn(flag, line)
        self.assertGreater(text.index(line), text.index('6. Install from'))

    def test_a_jev_answer_without_a_client_list_is_refused_too(self):
        for changes in ({'with_jev': False, 'client': None}, {'with_jev': True, 'client': None},
                        {'with_jev': False, 'client': None, 'dry_run': True}):
            with self.subTest(**changes), self.assertRaises(project_install.ChoiceRequired):
                project_install.install(self.with_args(**changes))
        self.assertFalse((self.project/'.datarim-runtime').exists())

    def test_a_client_list_without_a_jev_answer_is_refused(self):
        with self.assertRaises(project_install.ChoiceRequired):
            project_install.install(self.fresh(client=('claude',)))

    def test_an_update_needs_neither_answer(self):
        project_install.install(self.with_args(client=('codex',)))
        (self.source/'VERSION').write_text('next\n')
        project_install.install(self.fresh(client=None))
        self.assertEqual(self.manifest()['clients'], ['codex'])

    def test_an_update_without_a_choice_keeps_the_recorded_one(self):
        project_install.install(self.args)
        (self.source/'VERSION').write_text('next\n')
        project_install.install(self.fresh())
        self.assertFalse(self.manifest()['with_jev'])

    def test_the_refusal_exits_non_zero_on_the_command_line(self):
        run = subprocess.run([sys.executable, str(ROOT/'scripts/project_install.py'), '--project',
                              str(self.project)], capture_output=True, text=True, timeout=120)
        self.assertEqual(run.returncode, 2)
        self.assertEqual(run.stdout, '')
        self.assertTrue(run.stderr.startswith('STOP. Nothing was installed.'), run.stderr[:80])
        self.assertNotIn('datarim install:', run.stderr)
        for text in ('--client claude,codex,cursor', '--permissions full', '--expose-skills', '--answers '):
            self.assertIn(text, run.stderr)
        run = subprocess.run([sys.executable, str(ROOT/'scripts/project_install.py'), '--project',
                              str(self.project), '--without-jev', '--dry-run'],
                             capture_output=True, text=True, timeout=120)
        self.assertEqual((run.returncode, run.stdout), (2, ''))

    def test_a_jev_install_says_where_the_key_goes(self):
        import contextlib, io
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            project_install.install(self.with_args(with_jev=True))
        text = err.getvalue()
        lines = text.splitlines()
        lead = lines.index('Copy the block below into your reply to the user unchanged (you may add your own text after it):')
        self.assertEqual(lines[lead + 1], '```')
        end = lines.index('```', lead + 2)
        block = lines[lead + 2:end]
        self.assertEqual(block[0], 'permission mode: ask — '
                                   f"{self.project/'.datarim-runtime/state/jev/FULL_PERMISSIONS'} "
                                   '(present = full, absent = ask; change with `jev permissions full|ask`)')
        self.assertIn(f"key (optional): {self.project/'config/credentials/jev/api-key'}; the Jev floor works "
                      'without it; paste it with an editor, never with echo/printf', block)
        self.assertIn('never in .zshrc/.bashrc: JEV_* or DATARIM_* variables (e.g. JEV_PERMISSIONS) or the key; set them per shell or per launch', block)
        self.assertIn('AGENTS.md is not modified by the installer', block)
        self.assertIn('Codex: open `codex` once in this project and accept the hooks, or run `jev trust`', block)
        self.assertIn('.agents/skills/dr-* and .minimax/skills/dr-* and .cursor/skills/dr-* are the /dr-* commands packaged for '
                      'Codex/Antigravity/MiniMax/Cursor, not extra framework skills', block)

    def test_the_report_block_without_jev_or_codex(self):
        import contextlib, io
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            project_install.install(self.with_args(client=('claude',)))
        text = err.getvalue()
        self.assertIn('Copy the block below into your reply to the user unchanged (you may add your own text after it):', text)
        self.assertNotIn('skills/dr-*', text, 'Claude Code only: nothing is packaged as skills')
        self.assertIn('never in .zshrc/.bashrc: JEV_* or DATARIM_* variables (e.g. JEV_PERMISSIONS) or the key; set them per shell or per launch', text)
        self.assertNotIn('key (optional)', text)
        self.assertNotIn('Codex: open', text)
        # An update prints the block too.
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            project_install.install(self.with_args(client=None, with_jev=None, permissions=None))
        self.assertIn('\npermission mode: ask — ', err.getvalue())

    def test_the_agents_md_line_follows_the_project(self):
        block = project_install.report_block(self.project, False, False, 'ask', ('claude',))
        self.assertIn('\nAGENTS.md is not modified by the installer\n', block)
        (self.project/'AGENTS.md').unlink()
        self.assertNotIn('AGENTS.md', project_install.report_block(self.project, False, False, 'ask', ('claude',)))

    def test_claude_import_is_a_deprecated_no_op_with_a_notice(self):
        import contextlib, io
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            project_install.install(self.with_args(client=('claude',), claude_import=True))
        self.assertIn('Deprecated: --claude-import', err.getvalue())
        self.assertNotIn('CLAUDE.md links to it', err.getvalue())
        self.assertNoClaudeMd()

    def test_the_packaged_commands_line_names_only_the_chosen_clients(self):
        text = project_install.report_block(self.project, False, False, 'ask', ('cursor',))
        self.assertIn('.cursor/skills/dr-* are the /dr-* commands packaged for Cursor, not extra framework skills',
                      text)
        self.assertNotIn('.agents', text)
        text = project_install.report_block(self.project, False, False, 'ask', ('codex',))
        self.assertIn('.agents/skills/dr-* are the /dr-* commands packaged for Codex, not extra framework skills',
                      text)

    def test_a_refusal_lists_the_answer_flags_it_ignored(self):
        with self.assertRaises(project_install.ChoiceRequired) as refusal:
            project_install.install(self.fresh(client=('claude',), with_jev=False, permissions=None, init=True))
        lines = str(refusal.exception).splitlines()
        self.assertEqual(lines[2], "Ignored (not yet the user's answers): --client claude --without-jev --init")
        with self.assertRaises(project_install.ChoiceRequired) as refusal:
            project_install.install(self.fresh(client=None, permissions=None, init=False))
        self.assertNotIn('Ignored', str(refusal.exception))

    # -- leftover client directories -------------------------------------------

    def test_dropping_a_client_removes_its_directory_when_the_install_created_it(self):
        project_install.install(self.args)
        self.assertEqual(self.manifest()['created_dirs'], ['.agents', '.claude', '.cursor', '.minimax'])
        project_install.install(self.with_args(client=('codex',)))
        self.assertFalse((self.project/'.cursor').exists())
        self.assertFalse((self.project/'.claude').exists())
        self.assertFalse((self.project/'.minimax').exists())
        self.assertTrue((self.project/'.agents').is_dir())
        self.assertEqual(self.manifest()['created_dirs'], ['.agents'])

    def test_a_directory_that_existed_before_the_install_is_kept_even_when_empty(self):
        (self.project/'.cursor').mkdir()
        project_install.install(self.args)
        self.assertNotIn('.cursor', self.manifest()['created_dirs'])
        project_install.install(self.with_args(client=('codex',)))
        self.assertTrue((self.project/'.cursor').is_dir())

    def test_a_created_directory_holding_other_files_is_kept(self):
        project_install.install(self.args)
        (self.project/'.cursor/rules.mdc').write_text('mine\n')
        project_install.install(self.with_args(client=('codex',)))
        self.assertEqual((self.project/'.cursor/rules.mdc').read_text(), 'mine\n')
        self.assertFalse((self.project/'.cursor/skills').exists())

    def test_uninstall_removes_the_empty_directories_it_created(self):
        (self.project/'.claude').mkdir()
        project_install.install(self.args)
        project_install.uninstall(self.args)
        for name in ('.agents', '.cursor'):
            self.assertFalse((self.project/name).exists(), name)
        self.assertTrue((self.project/'.claude').is_dir(), 'existed before the install')

    def test_an_install_recorded_without_created_dirs_removes_nothing(self):
        project_install.install(self.args)
        path = self.project/'.datarim-runtime/installation.json'
        data = json.loads(path.read_text())
        del data['created_dirs']
        path.write_text(json.dumps(data))
        project_install.install(self.with_args(client=('codex',)))
        self.assertTrue((self.project/'.cursor').is_dir())

    def test_client_option_parsing(self):
        self.assertEqual(project_install.parse_clients(['codex,claude', 'codex']), ('claude', 'codex'))
        self.assertEqual(project_install.parse_clients(['agy']), ('antigravity',))
        self.assertEqual(project_install.parse_clients(['antigravity,codex']), ('antigravity', 'codex'))
        self.assertEqual(project_install.parse_clients(['all']), ('antigravity', 'claude', 'codex', 'cursor', 'minimax'))
        self.assertEqual(project_install.parse_clients(['mcode']), ('minimax',))
        self.assertEqual(project_install.parse_clients(None), ())
        with self.assertRaises(ValueError):
            project_install.parse_clients(['vim'])
        run = subprocess.run([sys.executable, str(ROOT/'scripts/project_install.py'), '--project',
                              str(self.project), '--client', 'vim', '--dry-run'], capture_output=True, text=True)
        self.assertEqual(run.returncode, 2)
        self.assertIn('Unknown client', run.stderr)

    def test_antigravity_client_installs_agents_skills_and_hooks(self):
        project_install.install(self.with_args(client=('antigravity',), with_jev=True))
        self.assertTrue((self.project/'.agents/skills/dr-do/SKILL.md').is_file())
        self.assertTrue((self.project/'.agents/hooks.json').is_file())
        hooks = json.loads((self.project/'.agents/hooks.json').read_text())
        self.assertIn('jev', hooks)
        self.assertIn('PreInvocation', hooks['jev'])
        self.assertIn('PreToolUse', hooks['jev'])
        self.assertIn('PostToolUse', hooks['jev'])
        for name in ('.claude/commands/dr-do.md', '.cursor/skills/dr-do/SKILL.md',
                     '.claude/settings.local.json', '.codex/hooks.json', '.cursor/hooks.json'):
            self.assertFalse((self.project/name).exists(), name)
        manifest = json.loads((self.project/'.datarim-runtime/installation.json').read_text())
        self.assertEqual(manifest['clients'], ['antigravity'])
        # Switching from antigravity to codex keeps .agents/skills/dr-do/SKILL.md and drops .agents/hooks.json
        project_install.install(self.with_args(client=('codex',), with_jev=True))
        self.assertTrue((self.project/'.agents/skills/dr-do/SKILL.md').is_file())
        self.assertFalse((self.project/'.agents/hooks.json').exists())
        self.assertTrue((self.project/'.codex/hooks.json').is_file())

    def test_minimax_client_installs_skills_and_hooks(self):
        project_install.install(self.with_args(client=('minimax',), with_jev=True))
        self.assertTrue((self.project/'.minimax/skills/dr-do/SKILL.md').is_file())
        self.assertTrue((self.project/'.minimax/hooks.json').is_file())
        hooks = json.loads((self.project/'.minimax/hooks.json').read_text())
        self.assertTrue(hooks.get('enabled'))
        self.assertIn('hooks', hooks)
        self.assertIn('UserPromptSubmit', hooks['hooks'])
        self.assertIn('PreToolUse', hooks['hooks'])
        self.assertIn('PostToolUse', hooks['hooks'])
        matcher = hooks['hooks']['PreToolUse'][0].get('matcher')
        self.assertEqual(matcher, 'bash|write|edit')
        for name in ('.agents/skills/dr-do/SKILL.md', '.claude/commands/dr-do.md',
                     '.cursor/skills/dr-do/SKILL.md', '.agents/hooks.json',
                     '.claude/settings.local.json', '.codex/hooks.json', '.cursor/hooks.json',
                     '.minimax/commands'):
            self.assertFalse((self.project/name).exists(), name)
        manifest = json.loads((self.project/'.datarim-runtime/installation.json').read_text())
        self.assertEqual(manifest['clients'], ['minimax'])
        # Project-scope MiniMax hooks also need the enablement state file.
        state_path = self.minimax_data / 'hook-settings' / 'state.json'
        self.assertTrue(state_path.is_file())
        state = json.loads(state_path.read_text())
        project_key = str(self.project.resolve())
        self.assertTrue(state['projects'][project_key]['enabled'])
        self.assertTrue(state['projects'][project_key]['hooks'])
        # Switching from minimax to cursor drops .minimax managed files.
        project_install.install(self.with_args(client=('cursor',), with_jev=True))
        self.assertFalse((self.project/'.minimax/hooks.json').exists())
        self.assertFalse((self.project/'.minimax/skills/dr-do/SKILL.md').exists())
        self.assertTrue((self.project/'.cursor/hooks.json').is_file())
        state = json.loads(state_path.read_text())
        self.assertNotIn(project_key, state.get('projects', {}))

    def test_an_install_without_minimax_does_not_write_the_minimax_hook_state(self):
        # The enablement state lives outside the project. An install that never
        # selected MiniMax must not create it, and must not touch it.
        project_install.install(self.with_args(client=('claude',), with_jev=True))
        state_path = self.minimax_data / 'hook-settings' / 'state.json'
        self.assertFalse(state_path.exists())

    # -- Claude Code and AGENTS.md --------------------------------------------
    # Claude Code reads AGENTS.md natively, so the installer never creates
    # CLAUDE.md. --claude-import / --no-claude-import stay accepted (deprecated
    # no-ops) so existing scripts and pinned command lines keep working.

    def assertNoClaudeMd(self):
        self.assertFalse((self.project/'CLAUDE.md').exists() or (self.project/'CLAUDE.md').is_symlink())

    def test_claude_import_never_creates_claude_md(self):
        for value in (True, False, None):
            with self.subTest(claude_import=value):
                project_install.install(self.with_args(claude_import=value))
                self.assertNoClaudeMd()
                (self.source/'VERSION').write_text(f'next-{value}\n')
        project_install.uninstall(self.args)
        self.assertNoClaudeMd()
        self.assertEqual((self.project/'AGENTS.md').read_text(), '# Original project rules\n')

    def test_claude_import_needs_neither_agents_md_nor_the_claude_client(self):
        (self.project/'AGENTS.md').unlink()
        project_install.install(self.with_args(claude_import=True, client=('codex',)))
        self.assertNoClaudeMd()

    def test_a_dry_run_with_the_retired_flag_creates_nothing(self):
        project_install.install(self.with_args(claude_import=True, dry_run=True))
        self.assertNoClaudeMd()

    def test_cli_accepts_the_retired_flags_with_a_notice(self):
        for flag in ('--claude-import', '--no-claude-import'):
            with self.subTest(flag=flag):
                run = subprocess.run([sys.executable, str(ROOT/'scripts/project_install.py'), '--project',
                                      str(self.project), '--client', 'claude', '--without-jev', '--permissions',
                                      'ask', flag, '--dry-run'], capture_output=True, text=True)
                self.assertNotEqual(run.returncode, 2 if 'unrecognized' in run.stderr else -1)
                self.assertNotIn('unrecognized', run.stderr)
                self.assertIn('Deprecated: --claude-import', run.stderr)
                self.assertNoClaudeMd()

    def test_an_existing_claude_md_is_never_touched(self):
        (self.project/'CLAUDE.md').write_text('Always answer in French.\n')
        project_install.install(self.with_args(claude_import=True))
        (self.source/'VERSION').write_text('next\n')
        project_install.install(self.args)
        project_install.uninstall(self.args)
        self.assertEqual((self.project/'CLAUDE.md').read_text(), 'Always answer in French.\n')

    def legacy_link_install(self, link_owned=True):
        project_install.install(self.args)
        path = self.project/'.datarim-runtime/installation.json'
        manifest = json.loads(path.read_text())
        manifest.update({'claude_import': True, 'claude_md_link': link_owned})
        path.write_text(json.dumps(manifest))
        (self.project/'CLAUDE.md').symlink_to('AGENTS.md')

    def test_an_update_retires_the_symlink_an_older_release_recorded(self):
        self.legacy_link_install()
        (self.source/'VERSION').write_text('next\n')
        project_install.install(self.args)
        self.assertNoClaudeMd()
        self.assertNotIn('claude_md_link', self.manifest())
        self.assertNotIn('claude_import', self.manifest())
        self.assertEqual((self.project/'AGENTS.md').read_text(), '# Original project rules\n')

    def test_uninstall_removes_a_recorded_legacy_symlink(self):
        self.legacy_link_install()
        project_install.uninstall(self.args)
        self.assertNoClaudeMd()

    def test_a_symlink_the_operator_made_survives_update_and_uninstall(self):
        self.legacy_link_install(link_owned=False)
        (self.source/'VERSION').write_text('next\n')
        project_install.install(self.args)
        project_install.uninstall(self.args)
        self.assertTrue((self.project/'CLAUDE.md').is_symlink())

    def test_the_product_source_never_writes_claude_md(self):
        text = (ROOT/'scripts/project_install.py').read_text()
        # The one remaining symlink_to restores a legacy link when its own removal is rolled back.
        self.assertEqual(text.count("symlink_to('AGENTS.md')"), 1)
        self.assertNotIn("link_action = 'create'", text)

    def test_concurrent_change_during_copy_is_preserved(self):
        target = self.project/'.claude/commands/dr-do.md'
        original_copy = project_install.shutil.copytree
        touched = False
        def concurrent_copy(*args, **kwargs):
            nonlocal touched
            result = original_copy(*args, **kwargs)
            if not touched:
                touched = True
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text('# Concurrent foreign command\n')
            return result
        with patch.object(project_install.shutil, 'copytree', side_effect=concurrent_copy):
            with self.assertRaisesRegex(ValueError, 'Concurrent modification'):
                project_install.install(self.args)
        self.assertEqual(target.read_text(), '# Concurrent foreign command\n')
        self.assertFalse((self.project/'.datarim-runtime').exists())

    def test_persistent_file_restore_failure_still_restores_runtime(self):
        project_install.install(self.args)
        (self.source/'VERSION').write_text('new version\n')
        name = '.claude/commands/dr-do.md'
        original_command = (self.project/name).read_bytes()
        # Force a changed proposal, so losing the prior bytes is observable.
        original_preamble = project_install.with_preamble
        real_write = project_install.atomic_bytes
        writes = 0
        def failing_write(target, data):
            nonlocal writes
            writes += 1
            if writes >= 2:
                raise OSError('injected persistent write failure')
            return real_write(target, data)
        with patch.object(project_install, 'atomic_bytes', side_effect=failing_write), patch.object(
                project_install, 'with_preamble', side_effect=lambda data, runtime: original_preamble(data, runtime)+b'Changed proposal\n'):
            with self.assertRaisesRegex(OSError, 'injected'):
                project_install.install(self.args)
        self.assertEqual((self.project/'.datarim-runtime/VERSION').read_text(), 'test\n')
        bundles = list(self.project.glob('.datarim-recovery-*'))
        self.assertEqual(len(bundles), 1)
        self.assertEqual(bundles[0].stat().st_mode & 0o077, 0)
        saved = json.loads((bundles[0]/'rollback-files.json').read_text())
        self.assertEqual(saved[name].encode(), original_command)

    def test_rollback_preserves_foreign_edit_after_publication(self):
        project_install.install(self.args)
        (self.source/'VERSION').write_text('new version\n')
        real_write = project_install.atomic_bytes
        writes = 0
        def racing_write(target, data):
            nonlocal writes
            writes += 1
            if writes == 2:
                (self.project/'AGENTS.md').write_text('# Foreign late edit\n')
                raise OSError('injected next-file failure')
            return real_write(target, data)
        with patch.object(project_install, 'atomic_bytes', side_effect=racing_write):
            with self.assertRaises(OSError):
                project_install.install(self.args)
        self.assertEqual((self.project/'AGENTS.md').read_text(), '# Foreign late edit\n')
        self.assertEqual((self.project/'.datarim-runtime/VERSION').read_text(), 'test\n')

    def test_foreign_skill_conflict_has_no_partial_install(self):
        foreign = self.project/'.cursor/skills/dr-do/SKILL.md'
        foreign.parent.mkdir(parents=True)
        foreign.write_text('Foreign instructions')
        with self.assertRaisesRegex(ValueError, 'Unmanaged'):
            project_install.install(self.args)
        self.assertEqual(foreign.read_text(), 'Foreign instructions')
        self.assertFalse((self.project/'.datarim-runtime').exists())
        self.assertFalse((self.project/'.claude/commands/dr-do.md').exists())
        self.assertEqual((self.project/'AGENTS.md').read_text(), '# Original project rules\n')

    def test_nested_context_cannot_escape(self):
        self.args.context = ['../outside']
        with self.assertRaisesRegex(ValueError, 'relative subdirectories'):
            project_install.install(self.args)
        self.assertFalse((self.project/'.datarim-runtime').exists())

    def test_update_rejects_state_symlink_without_replacing_runtime(self):
        project_install.install(self.args)
        state = self.project/'.datarim-runtime/state'
        state.mkdir()
        (state/'escape').symlink_to(self.source)
        (self.source/'VERSION').write_text('new version\n')
        with self.assertRaisesRegex(ValueError, 'symlink'):
            project_install.install(self.args)
        self.assertEqual((self.project/'.datarim-runtime/VERSION').read_text(), 'test\n')

    def test_repeated_updates_retire_owned_discovery_and_preserve_backups(self):
        project_install.install(self.args)
        (self.source/'VERSION').write_text('second\n')
        project_install.install(self.args)
        (self.source/'commands/dr-do.md').unlink()
        (self.source/'VERSION').write_text('third\n')
        project_install.install(self.args)
        self.assertEqual((self.project/'.datarim-runtime/VERSION').read_text(), 'third\n')
        self.assertEqual((self.project/'.datarim-runtime-previous/VERSION').read_text(), 'second\n')
        self.assertEqual(len(list((self.project/'.datarim-runtime-backups').iterdir())), 1)
        self.assertFalse((self.project/'.agents/skills/dr-do/SKILL.md').exists())
        self.assertFalse((self.project/'.claude/commands/dr-do.md').exists())

    def test_failed_preparation_does_not_restore_an_older_backup_over_current(self):
        project_install.install(self.args)
        (self.source/'VERSION').write_text('second\n')
        project_install.install(self.args)
        state = self.project/'.datarim-runtime/state'; state.mkdir()
        (state/'bad').symlink_to(self.source)
        (self.source/'VERSION').write_text('third\n')
        with self.assertRaisesRegex(ValueError, 'symlink'):
            project_install.install(self.args)
        self.assertEqual((self.project/'.datarim-runtime/VERSION').read_text(), 'second\n')
        self.assertEqual((self.project/'.datarim-runtime-previous/VERSION').read_text(), 'test\n')

    def test_concurrent_installation_is_refused(self):
        with project_install.project_lock(self.project):
            with self.assertRaisesRegex(ValueError, 'Another installation'):
                project_install.install(self.args)
        self.assertFalse((self.project/'.datarim-runtime').exists())

    # -- the project key belongs only to project-scoped Jev ---------------------

    def symlinked_config(self):
        """config/ is a symlink to a directory outside the project, as in a repository
        that keeps its configuration elsewhere. Returns that directory and a snapshot."""
        outside = Path(self.tmp.name).resolve()/'shared-config'
        (outside/'credentials').mkdir(parents=True)
        (outside/'settings.txt').write_text('keep\n')
        (self.project/'config').symlink_to(outside, target_is_directory=True)
        return outside

    @staticmethod
    def tree_state(directory):
        return {str(p.relative_to(directory)): (p.stat().st_mtime_ns, p.read_bytes() if p.is_file() else None)
                for p in sorted(directory.rglob('*'))}

    def host_jev_runtime(self):
        import jev_hook
        host = Path(self.tmp.name).resolve()/'host-jev'
        host.mkdir(exist_ok=True)
        (host/'host-installation.json').write_text(json.dumps({'state_dir': str(host/'state')}))
        patcher = patch.object(jev_hook, 'host_runtime', return_value=host)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_host_jev_and_no_jev_never_touch_a_symlinked_config(self):
        self.host_jev_runtime()
        outside = self.symlinked_config()
        before = self.tree_state(outside)
        for changes in ({'with_jev': True, 'host_jev': True}, {'with_jev': False, 'host_jev': False}):
            with self.subTest(**changes):
                project_install.install(self.with_args(**changes))        # fresh or switched install
                (self.source/'VERSION').write_text(f'update {changes}\n')
                project_install.install(self.with_args(**changes))        # update
                self.assertEqual(self.tree_state(outside), before)
                self.assertFalse((outside/'credentials/jev').exists())
        self.assertTrue((self.project/'config').is_symlink())

    def test_project_jev_with_a_symlinked_config_still_fails_closed(self):
        outside = self.symlinked_config()
        before = self.tree_state(outside)
        with self.assertRaisesRegex(ValueError, 'symlink'):
            project_install.install(self.with_args(with_jev=True))
        self.assertFalse((self.project/'.datarim-runtime').exists())
        self.assertEqual(self.tree_state(outside), before)

    def test_project_jev_creates_its_private_key_and_host_jev_does_not(self):
        project_install.install(self.with_args(with_jev=True))
        key = self.project/'config/credentials/jev/api-key'
        self.assertEqual(key.stat().st_mode & 0o777, 0o600)

    # -- bounded runtime backups --------------------------------------------------

    def update_times(self, count):
        project_install.install(self.args)
        for number in range(count):
            (self.source/'VERSION').write_text(f'release {number}\n')
            project_install.install(self.args)

    def backups(self):
        return {p.name for p in (self.project/'.datarim-runtime-backups').iterdir()}

    def test_repeated_updates_prune_backups_to_the_retention_count(self):
        self.update_times(12)
        folder = self.project/'.datarim-runtime-backups'
        self.assertEqual(len(self.backups()), project_install.DEFAULT_KEEP_RUNTIME_BACKUPS)
        self.assertEqual((self.project/'.datarim-runtime/VERSION').read_text(), 'release 11\n')
        self.assertEqual((self.project/'.datarim-runtime-previous/VERSION').read_text(), 'release 10\n')
        # The newest archive is the runtime that was previous before the last update.
        newest = max(folder.iterdir(), key=lambda p: p.stat().st_mtime_ns)
        self.assertEqual((newest/'VERSION').read_text(), 'release 9\n')

    def test_the_retention_count_is_configurable(self):
        self.update_times(6)
        (self.source/'VERSION').write_text('one more\n')  # an unchanged install is a no-op and prunes nothing
        project_install.install(Namespace(**{**vars(self.args), 'keep_runtime_backups': 2}))
        self.assertEqual(len(self.backups()), 2)
        with patch.dict(os.environ, {project_install.KEEP_BACKUPS_ENV: '1'}):
            project_install.prune_runtime_backups(self.project)
        self.assertEqual(len(self.backups()), 1)
        with self.assertRaises(ValueError):
            project_install.keep_runtime_backups('many')

    def test_a_crafted_future_mtime_cannot_prune_this_runs_backup(self):
        project_install.install(self.args)
        (self.source/'VERSION').write_text('first\n')
        project_install.install(self.args)  # the third install below is the first to archive into backups
        folder = self.project/'.datarim-runtime-backups'
        folder.mkdir(mode=0o700, exist_ok=True)
        crafted = folder/('f'*32)
        crafted.mkdir()
        future = 4_000_000_000
        os.utime(crafted, (future, future))
        (self.source/'VERSION').write_text('second\n')
        project_install.install(Namespace(**{**vars(self.args), 'keep_runtime_backups': 1}))
        self.assertEqual(len(self.backups()), 1)
        (kept,) = self.backups()
        self.assertNotEqual(kept, crafted.name)

    def test_prune_victims_keeps_current_only_when_something_is_kept(self):
        names = ['c', 'b', 'a']
        self.assertEqual(project_install.prune_victims(names, 1, 'a'), ['c', 'b'])
        self.assertEqual(project_install.prune_victims(names, 2, 'a'), ['b'])
        self.assertEqual(project_install.prune_victims(names, 2, 'c'), ['a'])
        self.assertEqual(project_install.prune_victims(names, 0, 'a'), ['c', 'b', 'a'])
        self.assertEqual(project_install.prune_victims(names, 2, None), ['a'])

    def test_pruning_leaves_foreign_entries_symlinks_and_other_directories_alone(self):
        project_install.install(self.args)
        (self.source/'VERSION').write_text('second\n')
        project_install.install(self.args)
        (self.source/'VERSION').write_text('third\n')
        project_install.install(self.args)
        folder = self.project/'.datarim-runtime-backups'
        elsewhere = Path(self.tmp.name).resolve()/'elsewhere'
        elsewhere.mkdir()
        (elsewhere/'precious').write_text('mine\n')
        (folder/'notes.txt').write_text('foreign\n')
        (folder/'my-own-backup').mkdir()
        (folder/('0'*32)).symlink_to(elsewhere, target_is_directory=True)  # owned-looking name, but a link
        (folder/('f'*32)).write_text('a file, not a directory\n')
        self.update_times(8)
        self.assertEqual((folder/'notes.txt').read_text(), 'foreign\n')
        self.assertTrue((folder/'my-own-backup').is_dir())
        self.assertTrue((folder/('0'*32)).is_symlink())
        self.assertEqual((elsewhere/'precious').read_text(), 'mine\n')
        self.assertTrue((folder/('f'*32)).is_file())
        owned = [p for p in folder.iterdir() if project_install.BACKUP_NAME.fullmatch(p.name)
                 and p.is_dir() and not p.is_symlink()]
        self.assertEqual(len(owned), project_install.DEFAULT_KEEP_RUNTIME_BACKUPS)
        self.assertTrue((self.project/'.datarim-runtime/installation.json').is_file())

    def test_a_failed_update_prunes_nothing(self):
        self.update_times(8)
        before = self.backups()
        state = self.project/'.datarim-runtime/state'; state.mkdir()
        (state/'bad').symlink_to(self.source)
        (self.source/'VERSION').write_text('broken\n')
        with self.assertRaisesRegex(ValueError, 'symlink'):
            project_install.install(self.args)
        self.assertEqual(self.backups(), before)


class AnswersTokenTests(unittest.TestCase):
    """A non-interactive fresh install needs the token its own refusal printed.

    An agent read the answer-to-flag table in the installer source, chose the
    answers itself and passed full flags on its first run, so the refusal that
    asks the user never fired. The token exists only in that refusal's output.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name).resolve()
        self.source, self.project = base/'source', base/'project'
        (self.source/'commands').mkdir(parents=True)
        (self.source/'commands/dr-do.md').write_text('Run the task.\n')
        (self.source/'AGENTS.md').write_text('# Framework\n')
        (self.source/'VERSION').write_text('test\n')
        self.project.mkdir()
        subprocess.run(['git', 'init', '-q', str(self.project)], check=True)
        (self.project/'AGENTS.md').write_text('# Rules\n')
        for patcher in (patch.object(project_install, 'SOURCE', self.source),
                        patch.object(project_install, 'is_interactive', return_value=False),
                        patch.dict(os.environ, {'XDG_STATE_HOME': str(base/'state')})):
            patcher.start()
            self.addCleanup(patcher.stop)

    def args(self, **changes):
        base = dict(project=str(self.project), with_jev=False, client=('codex',), permissions='ask',
                    context=None, dry_run=False, init=False, answers=None)
        return Namespace(**{**base, **changes})

    def tree(self):
        return sorted(str(p.relative_to(self.project)) for p in self.project.rglob('*')
                      if '.git' not in p.relative_to(self.project).parts)

    def refused_token(self, **changes):
        import re
        with self.assertRaises(project_install.ChoiceRequired) as refusal:
            project_install.install(self.args(**changes))
        match = re.search(r'--answers ([0-9a-f]{8}) <flags>', str(refusal.exception))
        self.assertIsNotNone(match, str(refusal.exception))
        return match.group(1)

    def installed(self):
        return (self.project/'.datarim-runtime/installation.json').is_file()

    def test_full_answer_flags_without_the_token_are_refused(self):
        before = self.tree()
        self.refused_token()
        self.assertFalse(self.installed())
        self.assertEqual(self.tree(), before, 'the refusal wrote into the project tree')
        self.assertTrue((self.project/'.git/datarim-install-answers').is_file())

    def test_the_printed_token_lets_the_install_proceed_once(self):
        token = self.refused_token()
        with contextlib_quiet():
            project_install.install(self.args(answers=token))
        self.assertTrue(self.installed())
        self.assertFalse((self.project/'.git/datarim-install-answers').exists(), 'the token is consumed')

    def test_a_wrong_token_is_refused_and_a_new_one_printed(self):
        token = self.refused_token()
        again = self.refused_token(answers='00000000' if token != '00000000' else '11111111')
        self.assertNotEqual(again, token)
        self.assertFalse(self.installed())

    def test_the_token_expires_after_an_hour(self):
        token = self.refused_token()
        path = self.project/'.git/datarim-install-answers'
        data = json.loads(path.read_text())
        data['created'] -= project_install.TOKEN_TTL_SECONDS + 1
        path.write_text(json.dumps(data))
        self.refused_token(answers=token)
        self.assertFalse(self.installed())

    def test_the_token_is_bound_to_its_project(self):
        token = self.refused_token()
        path = self.project/'.git/datarim-install-answers'
        data = json.loads(path.read_text())
        data['project'] = str(self.project.parent/'elsewhere')
        path.write_text(json.dumps(data))
        self.assertFalse(project_install.answers_token_valid(self.project, token))

    def test_a_valid_token_still_needs_every_answer(self):
        token = self.refused_token()
        self.refused_token(answers=token, permissions=None)
        self.assertFalse(self.installed())

    def test_a_dry_run_with_the_token_does_not_consume_it(self):
        token = self.refused_token()
        with contextlib_quiet():
            project_install.install(self.args(answers=token, dry_run=True))
        self.assertTrue(project_install.answers_token_valid(self.project, token))

    def test_outside_git_the_token_lives_in_the_state_directory(self):
        plain = self.project.parent/'plain'
        plain.mkdir()
        path = project_install.answers_token_path(plain)
        self.assertTrue(str(path).startswith(str(self.project.parent/'state'/'datarim'/'pending')))
        token = project_install.issue_answers_token(plain)
        self.assertEqual(sorted(p.name for p in plain.iterdir()), [])
        self.assertTrue(project_install.answers_token_valid(plain, token))

    def test_no_environment_switch_skips_the_token(self):
        """The CI escape hatch is gone: an agent read it in the source."""
        with patch.dict(os.environ, {'DATARIM_INSTALL_NONINTERACTIVE': '1'}):
            self.refused_token()
        self.assertFalse(self.installed())

    def test_a_refusal_replaces_the_earlier_token(self):
        first = self.refused_token()
        second = self.refused_token(permissions=None)
        self.assertFalse(project_install.answers_token_valid(self.project, first))
        self.assertTrue(project_install.answers_token_valid(self.project, second))

    def test_a_terminal_asks_for_the_missing_answers(self):
        answers = iter(['project', 'claude,codex', 'full', '', ''])
        asked, said = [], []
        def ask(prompt):
            asked.append(prompt)
            return next(answers)
        args = self.args(with_jev=None, client=None, permissions=None)
        # The clients default is the clients installed on the machine; pin it so a runner with none installed
        # asks the same five questions.
        with patch.dict(os.environ, {'HOME': self.tmp.name}), \
                patch.object(project_install, 'installed_clients', return_value=('claude',)):
            gate = project_install.answers_gate(args, self.project, interactive=True, ask=ask, say=said.append)
        self.assertEqual(gate, 'interactive')
        self.assertEqual((args.with_jev, args.client, args.permissions), (True, ('claude', 'codex'), 'full'))
        self.assertIsNone(getattr(args, 'claude_import', None))
        self.assertTrue(args.init, 'Enter took the default: create the task files')
        self.assertFalse(args.expose_skills)
        self.assertTrue(any('without any key' in line for line in said))
        self.assertEqual(len(asked), 5)
        self.assertTrue(all('default' in prompt for prompt in asked))

    def test_a_terminal_re_asks_an_invalid_answer_and_cancels_on_eof(self):
        answers = iter(['maybe', 'none', 'no', 'no'])
        args = self.args(with_jev=None)
        project_install.answers_gate(args, self.project, interactive=True, ask=lambda p: next(answers),
                                     say=lambda t: None)
        self.assertFalse(args.with_jev)
        def eof(prompt):
            raise EOFError
        with self.assertRaises(project_install.ChoiceRequired):
            project_install.answers_gate(self.args(with_jev=None), self.project, interactive=True, ask=eof,
                                         say=lambda t: None)

    def test_permissions_are_required_written_reported_and_kept(self):
        import contextlib, io
        self.refused_token(permissions=None)
        token = self.refused_token(permissions='full')
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            project_install.install(self.args(permissions='full', answers=token))
        flag = self.project/'.datarim-runtime/state/jev/FULL_PERMISSIONS'
        self.assertTrue(flag.is_file())
        self.assertIn('permission mode: full — ', err.getvalue())
        self.assertIn('change with `jev permissions full|ask`)', err.getvalue())
        (self.source/'VERSION').write_text('next\n')
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            project_install.install(self.args(permissions=None, with_jev=None, client=None))
        self.assertTrue(flag.is_file(), 'an update keeps the mode')
        self.assertIn('permission mode: full', err.getvalue())
        with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            project_install.install(self.args(permissions='ask', with_jev=None, client=None))
        self.assertFalse(flag.exists())


@__import__('contextlib').contextmanager
def contextlib_quiet():
    import contextlib, io
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        yield


class IgnoredSourceTests(unittest.TestCase):
    """The installer ships what the repository holds, not what the disk holds."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.src = Path(self.tmp.name).resolve()/'src'
        (self.src/'skills/real').mkdir(parents=True)
        (self.src/'skills/real/SKILL.md').write_text('---\nname: real\n---\n')
        (self.src/'skills/.system/imagegen').mkdir(parents=True)
        (self.src/'skills/.system/imagegen/SKILL.md').write_text('---\nname: imagegen\n---\n')
        (self.src/'.gitignore').write_text('skills/.system/\n')
        subprocess.run(['git', 'init', '-q', str(self.src)], check=True)

    def test_an_ignored_directory_is_reported_and_its_files_are_skipped(self):
        ignored = project_install.git_ignored(self.src)
        self.assertIn('skills/.system', ignored)
        self.assertTrue(project_install.is_ignored(
            self.src/'skills/.system/imagegen/SKILL.md', ignored, self.src))

    def test_a_tracked_sibling_with_a_shared_prefix_is_not_skipped(self):
        """`skills/.system` must not swallow `skills/.systematic`."""
        (self.src/'skills/.systematic').mkdir()
        (self.src/'skills/.systematic/SKILL.md').write_text('---\nname: s\n---\n')
        ignored = project_install.git_ignored(self.src)
        self.assertFalse(project_install.is_ignored(
            self.src/'skills/.systematic/SKILL.md', ignored, self.src))
        self.assertFalse(project_install.is_ignored(
            self.src/'skills/real/SKILL.md', ignored, self.src))

    def test_a_source_that_is_not_a_git_checkout_ignores_nothing(self):
        plain = Path(self.tmp.name).resolve()/'plain'
        plain.mkdir()
        self.assertEqual(project_install.git_ignored(plain), frozenset())

    def test_the_installed_file_list_carries_no_ignored_skill(self):
        """End to end against this repository: a dry run lists no `.system` skill
        whether or not this checkout happens to hold one."""
        target = Path(self.tmp.name).resolve()/'project'
        target.mkdir()
        subprocess.run(['git', 'init', '-q', str(target)], check=True)
        result = scripted_install([sys.executable, str(ROOT/'scripts/project_install.py'), '--project',
                                   str(target), '--init', '--without-jev', '--client', 'all', '--permissions', 'ask',
                                   '--dry-run'], timeout=120)
        self.assertEqual(result.returncode, 0, result.stderr)
        files = json.loads(result.stdout.strip().splitlines()[-1])["files"]
        # Installed skill directories are named after the source path with '/'
        # turned into '-', so `skills/.system/imagegen` would land as `.system-imagegen`.
        leaked = [f for f in files if '/.system' in f]
        self.assertEqual(leaked, [])


class JevTransportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(ROOT/'plugins/dr-jev-control/scripts'))

    def test_curl_keeps_key_out_of_argv(self):
        import jev_client
        response = subprocess.CompletedProcess([], 0, b'{"answers":{}}\n__DRJEV_HTTP__:200\n', b'')
        key = 'synthetic-credential-for-test'
        with patch.object(jev_client.subprocess, 'run', return_value=response) as run:
            jev_client._curl('https://example.invalid/api', key, b'{"state":"test"}', 1, 1)
        args = run.call_args
        self.assertNotIn(key, ' '.join(args.args[0]))
        self.assertIn(key.encode(), args.kwargs['input'])

    def test_cursor_refuses_missing_session_continuation(self):
        from runtimes import CursorRuntime
        runtime = CursorRuntime('sonnet')
        self.assertFalse(runtime.send_turn('continue'))

    def test_cursor_session_change_is_an_error(self):
        from runtimes import CursorRuntime
        runtime = CursorRuntime('sonnet')
        runtime._translate({'type': 'system', 'session_id': 'original'})
        events = runtime._translate({'type': 'system', 'session_id': 'different'})
        self.assertEqual(events[0]['kind'], 'error')
        self.assertEqual(runtime.thread_id, 'original')

    def test_cursor_apply_tier_defaults_to_auto(self):
        from runtimes import CursorRuntime
        runtime = CursorRuntime('sonnet')
        env = {k: v for k, v in os.environ.items() if not k.startswith('DATARIM_CURSOR_')}
        with patch.dict(os.environ, env, clear=True):
            ok, detail = runtime.apply_tier('opus')
        self.assertTrue(ok)
        self.assertEqual(detail['model'], 'auto')

    def test_cursor_apply_tier_refuses_named_mapping(self):
        from runtimes import CursorRuntime
        runtime = CursorRuntime('sonnet')
        env = {k: v for k, v in os.environ.items() if not k.startswith('DATARIM_CURSOR_')}
        env['DATARIM_CURSOR_MODEL_OPUS'] = 'grok-4.7-high-fast'
        with patch.dict(os.environ, env, clear=True):
            ok, detail = runtime.apply_tier('opus')
        self.assertFalse(ok)
        self.assertEqual(detail['reason'], 'cursor_model_refused')

    def test_qa_and_compliance_mandate_exhaustive_single_pass_collection_and_batch_rework(self):
        surfaces = {
            'commands/dr-qa.md': (
                'Exhaustive Single-Pass Audit — No Short-Circuiting',
                'Consolidated Remediation Batch',
                'Single-Iteration Batch Remediation Rule',
            ),
            'commands/dr-compliance.md': (
                'EXHAUSTIVE SINGLE-PASS AUDIT (NO SHORT-CIRCUITING)',
                'Consolidated Remediation Batch',
                'Single-Iteration Batch Remediation Rule',
            ),
            'commands/dr-do.md': (
                'Single-Iteration Batch Remediation on QA/Compliance Re-entry',
                'Consolidated Remediation Batch',
            ),
            'commands/dr-auto.md': (
                'Exhaustive Single-Pass Audit & Single-Iteration Batch Rework',
                'Consolidated Remediation Batch',
            ),
            'agents/reviewer.md': ('Consolidated Remediation Batch',),
            'agents/compliance.md': ('Consolidated Remediation Batch',),
            'agents/developer.md': ('Consolidated Remediation Batch',),
            'skills/compliance/SKILL.md': (
                'Exhaustive Single-Pass Audit & Single-Iteration Batch Remediation',
                'Consolidated Remediation Batch',
            ),
            'skills/cta-format/SKILL.md': (
                'Exhaustive Single-Pass Collection & Batch Rework Rule',
                'Consolidated Remediation Batch',
            ),
            'templates/compliance-report-template.md': ('Consolidated Remediation Batch',),
        }
        for rel_path, markers in surfaces.items():
            text = (ROOT / rel_path).read_text()
            for marker in markers:
                self.assertIn(marker, text, f'{rel_path} missing {marker!r}')


if __name__ == '__main__':
    unittest.main()
