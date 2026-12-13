#!/usr/bin/env python3
"""Install a revision-pinned, framework-neutral Jev host runtime explicitly."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time

SOURCE = Path(__file__).resolve().parents[1]
# Client configs call this stable entry point, never releases/<sha> directly.
# Codex hashes each hook's command string into `trusted_hash` (codex-rs
# hooks/src/engine/discovery.rs, `hook_hash`) and silently skips a hook whose
# hash no longer matches. A command naming releases/<sha> therefore lost the
# operator's trust on every upgrade -- measured on codex-cli 0.156.1: after an
# 11841679 -> 791dfba reinstall, Jev's UserPromptSubmit hook stopped running
# on all three hosts while every other hook kept running. The entry point
# resolves the active release through the same pointer `host_runtime` uses.
ENTRY_NAME = 'jev-hook'
ENTRY_SOURCE = """#!/usr/bin/env python3
# Jev managed hook entry point. Its path is stable across releases so a
# client's trust in the hook command survives upgrades; the active release is
# read from ~/.config/jev/installation.json and validated before use.
import json
import os
import sys
from pathlib import Path


def main():
    home = Path.home().resolve()
    pointer = home/'.config/jev/installation.json'
    try:
        if pointer.is_symlink() or not pointer.is_file() or pointer.stat().st_mode & 0o077:
            raise ValueError('unsafe or missing pointer')
        data = json.loads(pointer.read_text())
        runtime = Path(data['runtime']).resolve(strict=True)
        if data.get('schema') != 1 or not runtime.is_relative_to(home/'.local/share/jev/releases'):
            raise ValueError('invalid pointer')
        hook = runtime/'scripts/jev_hook.py'
        if hook.is_symlink() or not hook.is_file():
            raise ValueError('missing hook')
    except (OSError, ValueError, KeyError, TypeError) as exc:
        # Advisory hooks fail open: a broken install must not stop the client.
        print('jev-hook: '+str(exc), file=sys.stderr)
        return 0
    os.execv(sys.executable, [sys.executable, str(hook), *sys.argv[1:]])


if __name__ == '__main__':
    raise SystemExit(main())
"""
EVENTS = {
    'antigravity': [('PreInvocation', None), ('PreToolUse', 'run_command|write_file|edit_file'),
                    ('PostToolUse', 'run_command|write_file|edit_file')],
    'claude': [('UserPromptSubmit', None), ('PreToolUse', 'Bash|Write|Edit|MultiEdit'),
               ('PostToolUse', 'Write|Edit|MultiEdit')],
    'codex': [('UserPromptSubmit', None), ('PreToolUse', 'Bash|exec_command|shell|apply_patch'),
              ('PostToolUse', 'Bash|exec_command|shell|apply_patch')],
    'cursor': [('beforeSubmitPrompt', None), ('beforeShellExecution', None),
               ('postToolUse', None)],
    # Measured on mcode 0.7.6: lowercase tool names; Claude nested hook shape.
    'minimax': [('UserPromptSubmit', None), ('PreToolUse', 'bash|write|edit'),
                ('PostToolUse', 'bash|write|edit')],
}
CLIENT_ALIASES = {'agy': 'antigravity', 'mcode': 'minimax'}
HOOK_PATHS = {'antigravity': '.gemini/config/hooks.json', 'claude': '.claude/settings.json',
              'codex': '.codex/hooks.json', 'cursor': '.cursor/hooks.json',
              'minimax': '.minimax/hooks.json'}
LAUNCHERS = (
    ('jev', None),
    ('jevcodex', 'codex'),
    ('jevclaude', 'claude'),
    ('jevcursor', 'cursor'),
    ('jevagy', 'antigravity'),
    ('jevantigravity', 'antigravity'),
    ('jevminimax', 'minimax'),
)


_VERSIONED = re.compile(r'\d+\.\d+')


def owned_jev_command(command, owned_roots):
    """True when a hook command names a Jev script under an owned root."""
    try:
        words = shlex.split(command)
    except (ValueError, TypeError):
        return False
    for word in words:
        path = Path(word)
        if path.name not in (ENTRY_NAME, 'jev_hook.py', 'project_hook.py', 'hook_user_prompt.py',
                             'hook_pre_tool.py', 'hook_post_tool.py'):
            continue
        if path.is_absolute() and any(path.is_relative_to(root) for root in owned_roots):
            return True
    return False


def clients_with_managed_hooks(home, owned_roots):
    """Clients whose live hook config already carries a managed Jev command."""
    found = []
    for client, relative in HOOK_PATHS.items():
        path = home/relative
        if not path.is_file():
            continue
        try:
            data = json.loads(path.read_text())
        except (OSError, ValueError, TypeError):
            continue
        hook_key = 'jev' if client == 'antigravity' else 'hooks'
        hooks = data.get(hook_key) if isinstance(data, dict) else None
        if not isinstance(hooks, dict):
            continue
        for entries in hooks.values():
            if not isinstance(entries, list):
                continue
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                if client == 'cursor' or (client == 'antigravity' and 'hooks' not in entry):
                    commands = [entry.get('command', '')]
                else:
                    commands = [h.get('command', '') for h in entry.get('hooks') or []
                                if isinstance(h, dict)]
                if any(owned_jev_command(command, owned_roots) for command in commands):
                    found.append(client)
                    break
            else:
                continue
            break
    return found


def manifest_clients(manifest):
    """Known client ids recorded on a host-installation.json object."""
    if not isinstance(manifest, dict):
        return []
    return [c for c in (manifest.get('clients') or []) if c in EVENTS]


def active_runtime_clients(home):
    """Clients listed on the runtime the host pointer currently names, if any."""
    pointer = home/'.config/jev/installation.json'
    if not pointer.is_file() or pointer.is_symlink():
        return []
    try:
        data = json.loads(pointer.read_text())
        runtime = Path(data['runtime']).resolve(strict=True)
        return manifest_clients(json.loads((runtime/'host-installation.json').read_text()))
    except (OSError, ValueError, KeyError, TypeError):
        return []


def resolve_host_clients(requested, home, owned_roots, existing_manifest=None):
    """Sorted union of this run, the active/target manifests, and live managed hooks."""
    return sorted(set(requested)
                  | set(manifest_clients(existing_manifest))
                  | set(active_runtime_clients(home))
                  | set(clients_with_managed_hooks(home, owned_roots)))


def _version_pinned(path):
    """True when any component of the unresolved path names a Python version
    (`python@3.14`, `python3.14`, `Versions/3.14`, `3.14.4`)."""
    return any(_VERSIONED.search(part) for part in Path(path).parts)


def hook_interpreter(executable=None, search_path=None):
    """The interpreter path to write into hook commands and launchers.

    `sys.executable` is usually the fully versioned path of the running
    interpreter -- with Homebrew, `/opt/homebrew/opt/python@3.14/bin/python3.14`
    even when the installer was started as `python3`. Written into every hook,
    that path breaks all of them at the next minor upgrade, and for Codex it is
    part of the command string its `trusted_hash` covers. This returns an
    unversioned name on PATH (`python3`) that resolves to the very interpreter
    running now, so the hook keeps working after an upgrade and the command
    string, and with it the trust, stays the same. `/usr/bin/env python3` is
    deliberately not used: a client started from a desktop launcher has a
    minimal PATH, where `python3` can be an older system interpreter than the
    one the runtime requires. When no stable name exists the running
    interpreter's own path is kept, as before.
    """
    executable = executable or sys.executable
    try:
        target = os.path.realpath(executable)
    except OSError:
        return executable
    if not _version_pinned(executable):
        return executable
    seen = set()
    for directory in (search_path if search_path is not None else os.environ.get('PATH', '')).split(os.pathsep):
        if not directory or not os.path.isabs(directory) or directory in seen:
            continue
        seen.add(directory)
        for name in ('python3', 'python'):
            candidate = os.path.join(directory, name)
            if (os.path.isfile(candidate) and os.access(candidate, os.X_OK)
                    and not _version_pinned(candidate) and os.path.realpath(candidate) == target):
                return candidate
    return executable


def minimax_data_dir(home=None):
    """MiniMax user data directory (`~/.minimax`), overridable via MINIMAX_DATA_DIR."""
    override = os.environ.get('MINIMAX_DATA_DIR')
    if override:
        return Path(override).expanduser().resolve()
    return Path(home or Path.home()).expanduser().resolve() / '.minimax'


def minimax_hook_id(event, matcher, command, timeout, command_windows=None):
    """Stable MiniMax project hook id (measured on mcode 0.7.6).

    `h_` + first 16 hex chars of sha256(JSON.stringify(
      [event, matcher ?? null, command ?? null, commandWindows ?? null, timeout ?? null]
    )) with no spaces after commas/colons.
    """
    payload = [event, matcher, command, command_windows, timeout]
    digest = hashlib.sha256(
        json.dumps(payload, separators=(',', ':'), ensure_ascii=False).encode()
    ).hexdigest()
    return 'h_' + digest[:16]


def _minimax_hook_ids_from_config(hook_config):
    """Collect MiniMax hook ids from a Claude-nested hooks.json object."""
    hooks = hook_config.get('hooks') if isinstance(hook_config, dict) else None
    if not isinstance(hooks, dict):
        return {}
    ids = {}
    for event, entries in hooks.items():
        if not isinstance(entries, list):
            continue
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            matcher = entry.get('matcher')
            nested = entry.get('hooks') or []
            if not isinstance(nested, list):
                continue
            for item in nested:
                if not isinstance(item, dict):
                    continue
                command = item.get('command')
                timeout = item.get('timeout')
                command_windows = item.get('commandWindows', item.get('command_windows'))
                ids[minimax_hook_id(event, matcher, command, timeout, command_windows)] = True
    return ids


def sync_minimax_project_hook_state(project_root, hook_config, *, data_dir=None, enable=True):
    """Merge project-scope MiniMax hook enablement into hook-settings/state.json.

    Measured on mcode 0.7.6: a project `.minimax/hooks.json` alone does not fire
    unless `<dataDir>/hook-settings/state.json` marks the canonical project path
    enabled with each hook id. Other projects' entries must survive (merge, not
    overwrite). Host-scope hooks do not need this file.
    """
    data_dir = Path(data_dir) if data_dir is not None else minimax_data_dir()
    state_path = data_dir / 'hook-settings' / 'state.json'
    canonical = str(Path(project_root).resolve())
    current = {}
    if state_path.is_file() and not state_path.is_symlink():
        try:
            loaded = json.loads(state_path.read_text())
            if isinstance(loaded, dict):
                current = loaded
        except (OSError, ValueError):
            current = {}
    projects = current.get('projects')
    if not isinstance(projects, dict):
        projects = {}
    if not enable or not hook_config:
        projects.pop(canonical, None)
    else:
        hook_ids = _minimax_hook_ids_from_config(hook_config)
        if not hook_ids:
            projects.pop(canonical, None)
        else:
            projects[canonical] = {'enabled': True, 'hooks': hook_ids}
    out = dict(current)
    out['version'] = 1
    if projects:
        out['projects'] = projects
    else:
        out.pop('projects', None)
    state_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        fd, temporary = tempfile.mkstemp(prefix='.minimax-state-', dir=state_path.parent)
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            handle.write(json.dumps(out, indent=2, ensure_ascii=False) + '\n')
        os.chmod(temporary, 0o600)
        os.replace(temporary, state_path)
        temporary = None
    finally:
        if temporary is not None:
            try:
                os.unlink(temporary)
            except OSError:
                pass
    return state_path


def merge_hooks(original, client, runtime, owned_roots, *, register=True, entry_point=None, interpreter=None):
    """Replace only Jev commands; preserve foreign commands in mixed entries.

    `entry_point`, when given, is the script the registered command runs instead of
    `runtime/scripts/jev_hook.py` -- the host installer passes its stable
    entry point so the command string does not change between releases.
    `interpreter` defaults to `hook_interpreter()`, an unversioned path.
    """
    interpreter = interpreter or hook_interpreter()
    out = json.loads(json.dumps(original))
    hook_key = 'jev' if client == 'antigravity' else 'hooks'
    if not isinstance(out, dict) or not isinstance(out.get(hook_key, {}), dict):
        raise ValueError('Hook config and hooks must be objects')
    if client == 'cursor':
        if out.get('version', 1) != 1:
            raise ValueError('Unsupported Cursor hook config version')
        out['version'] = 1
    if client == 'minimax':
        # Measured on mcode 0.7.6: hooks do not run unless top-level enabled is true.
        out['enabled'] = True
    hooks = out.setdefault(hook_key, {})
    # Remove legacy Jev entries even when their event is no longer registered.
    for event, entries in list(hooks.items()):
        if not isinstance(entries, list):
            raise ValueError('Hook entries must be arrays')
        kept = []
        for entry in entries:
            if not isinstance(entry, dict):
                raise ValueError('Hook entry must be an object')
            if client == 'cursor' or (client == 'antigravity' and 'hooks' not in entry):
                if not owned_jev_command(entry.get('command', ''), owned_roots):
                    kept.append(entry)
            else:
                commands = entry.get('hooks', [])
                if not isinstance(commands, list) or any(not isinstance(h, dict) for h in commands):
                    raise ValueError('Hook commands must be objects')
                remaining = [h for h in commands
                             if not owned_jev_command(h.get('command', ''), owned_roots)]
                if remaining:
                    kept.append(dict(entry, hooks=remaining))
        if client == 'antigravity' and not kept:
            hooks.pop(event, None)
        else:
            hooks[event] = kept
    for event, matcher in (EVENTS[client] if register else []):
        command = shlex.join([interpreter, str(entry_point or runtime/'scripts/jev_hook.py'), client, event])
        item = {'command': command, 'timeout': 9}
        if client == 'cursor':
            if event == 'beforeShellExecution':
                item['failClosed'] = True
        elif client == 'antigravity' and not matcher:
            item = {'type': 'command', **item}
        else:
            item = {'hooks': [dict(item, type='command')]}
            if matcher:
                item['matcher'] = matcher
        hooks.setdefault(event, []).append(item)
    if client == 'antigravity' and not hooks:
        out.pop('jev', None)
    return out


def safe_path(home, relative):
    path = home/relative
    for item in (path, *path.parents):
        if item == home:
            break
        if item.is_symlink():
            raise ValueError('Refusing a symlink in managed host paths: '+str(item))
    return path


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.jev-write-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


BACKUP_PREFIX = 'install-backup-'
BACKUP_NAME = re.compile(r'install-backup-[0-9]+')  # the name install() gives: a time_ns stamp
DEFAULT_KEEP_INSTALL_BACKUPS = 5


def prune_install_backups(state, keep=None, current=None):
    """Keep the newest `keep` install backups; delete the older ones.

    Runs only after an install published. Touches only real directories directly
    inside `state` named install-backup-<digits>; symlinks and foreign names stay.
    Housekeeping: a failure never fails the install. `current`, the backup this
    run created, is always kept when keep >= 1, whatever its siblings are named.
    """
    keep = DEFAULT_KEEP_INSTALL_BACKUPS if keep is None else max(0, int(keep))
    try:
        if Path(state).is_symlink() or not Path(state).is_dir():
            return
        owned = []
        for entry in os.scandir(state):
            if BACKUP_NAME.fullmatch(entry.name) and entry.is_dir(follow_symlinks=False):
                owned.append((int(entry.name[len(BACKUP_PREFIX):]), entry.name))
        owned.sort(reverse=True)
        names = [name for _, name in owned]
        kept = names[:keep]
        if keep > 0 and current in names and current not in kept:
            kept = kept[:keep-1]+[current]
        for name in [n for n in names if n not in kept]:
            victim = Path(state)/name
            if not victim.is_symlink() and victim.is_dir():
                shutil.rmtree(victim, ignore_errors=True)
    except OSError:
        pass


def install(args):
    home = Path(args.home).resolve(strict=True)
    source = SOURCE
    sha = subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip()
    dirty = subprocess.check_output(['git', '-C', str(source), 'status', '--porcelain'], text=True)
    if dirty and not args.dry_run:
        raise ValueError('Commit and verify the source revision before host installation')
    base = safe_path(home, '.local/share/jev')
    runtime = safe_path(home, '.local/share/jev/releases/'+sha)
    config = safe_path(home, '.config/jev/config.json')
    key = safe_path(home, '.config/jev/credentials/api-key')
    state = safe_path(home, '.local/state/jev')
    entry = safe_path(home, '.local/share/jev/bin/'+ENTRY_NAME)
    owned = [base/'releases', entry.parent] + [Path(p).resolve(strict=True) for p in args.replace_legacy_root]
    existing = json.loads(config.read_text()) if config.exists() else json.loads(
        (source/'plugins/dr-jev-control/config/jev-control.json').read_text())
    if not isinstance(existing, dict):
        raise ValueError('Host config must be an object')
    existing.pop('_comment', None)  # marks the shipped template only
    if args.datarim_project is not None:
        existing['datarim_projects'] = sorted({str(Path(p).resolve(strict=True)) for p in args.datarim_project})
    else:
        existing.setdefault('datarim_projects', [])
    # Independent catalogs do not enable a project or install framework files.
    sys.path.insert(0, str(source/'plugins/dr-jev-control/scripts'))
    from catalog_sources import validate_roots
    roots = getattr(args, 'catalog_root', None)
    if roots is not None:
        parsed = []
        for value in roots:
            ident, separator, path = value.partition('=')
            if not separator:
                raise ValueError('catalog root must be ID=ABSOLUTE_PATH')
            parsed.append({'id': ident, 'path': path})
        existing['catalog_roots'] = validate_roots(parsed)
    elif getattr(args, 'clear_catalog_roots', False):
        existing['catalog_roots'] = []
    else:
        existing['catalog_roots'] = validate_roots(existing.get('catalog_roots', []))
    existing.setdefault('telemetry', {}).update(path=None, store_prompt_text=False)
    if existing.get('api', {}).get('base_url') != 'https://api.typesafe.ai/v1/systemone':
        raise ValueError('Host Jev requires the pinned provider endpoint')
    files = {config: (json.dumps(existing, indent=2)+'\n').encode()}
    pointer = safe_path(home, '.config/jev/installation.json')
    files[pointer] = (json.dumps({'schema': 1, 'runtime': str(runtime)}, indent=2)+'\n').encode()
    if entry.exists() and (entry.is_symlink() or not entry.is_file()):
        raise ValueError('Hook entry point must be a regular file: '+str(entry))
    interpreter = hook_interpreter()
    # Run directly, the entry point uses the interpreter the hooks name, not
    # whatever `python3` comes first on the caller's PATH.
    shebang = '#!' + interpreter if not re.search(r'\s', interpreter) else '#!/usr/bin/env python3'
    files[entry] = ENTRY_SOURCE.replace('#!/usr/bin/env python3', shebang, 1).encode()
    existing_manifest = None
    if (runtime/'host-installation.json').is_file():
        try:
            existing_manifest = json.loads((runtime/'host-installation.json').read_text())
        except (OSError, ValueError, TypeError):
            existing_manifest = None
    clients = resolve_host_clients(args.client, home, owned, existing_manifest)
    for client in args.client:
        target = safe_path(home, HOOK_PATHS[client])
        original = json.loads(target.read_text()) if target.exists() else {}
        files[target] = (json.dumps(merge_hooks(original, client, runtime, owned, entry_point=entry), indent=2)+'\n').encode()
    for name, agent in LAUNCHERS:
        target = safe_path(home, '.local/bin/'+name)
        if target.exists():
            old = target.read_text()
            if '# Jev managed host launcher' not in old:
                raise ValueError('Unmanaged launcher exists: '+str(target))
        files[target] = ('#!/bin/sh\n# Jev managed host launcher\nexec '+shlex.join(
            [hook_interpreter(), str(runtime/'scripts/jev.py')])+(' --agent='+agent if agent else '')+' "$@"\n').encode()
    if key.exists() and (not key.is_file() or key.stat().st_mode & 0o077):
        raise ValueError('Existing key must be a private regular file')
    if args.dry_run:
        print(json.dumps({'source_sha': sha, 'source_dirty': bool(dirty), 'runtime': str(runtime),
                          'clients': clients, 'files': [str(p) for p in files], 'key_file': str(key),
                          'codex_trust': 'requires native /hooks review; never bypassed'}, indent=2))
        return
    original = {path: path.read_bytes() if path.exists() else None for path in files}
    state.mkdir(parents=True, exist_ok=True, mode=0o700)
    backup = state/(BACKUP_PREFIX+str(time.time_ns()))
    backup.mkdir(mode=0o700)
    atomic_write(backup/'files.json', json.dumps({str(p): v.decode() if v is not None else None
                                                for p,v in original.items()}).encode())
    runtime.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    metadata = {'schema': 1, 'runtime': str(runtime), 'source_sha': sha,
                'config': str(config), 'key_file': str(key), 'state_dir': str(state),
                'clients': clients, 'with_jev': True}
    if not runtime.exists():
        stage = Path(tempfile.mkdtemp(prefix='.stage-', dir=runtime.parent))
        try:
            (stage/'scripts').mkdir()
            for name in ('jev.py', 'jev_hook.py', 'project_scope.py'):
                shutil.copy2(source/'scripts'/name, stage/'scripts'/name)
            plugin = stage/'plugins/dr-jev-control'
            plugin.mkdir(parents=True)
            for directory in ('scripts', 'config'):
                shutil.copytree(source/'plugins/dr-jev-control'/directory, plugin/directory,
                                ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
            atomic_write(stage/'host-installation.json',
                         (json.dumps(metadata, indent=2)+'\n').encode())
            stage.rename(runtime)
        finally:
            if stage.exists():
                shutil.rmtree(stage)
    prior = json.loads((runtime/'host-installation.json').read_text())
    if prior.get('runtime') != str(runtime) or prior.get('source_sha') != sha:
        raise ValueError('Existing runtime identity mismatch')
    try:
        # Detect concurrent changes immediately before publishing any config.
        if any((p.read_bytes() if p.exists() else None) != data for p,data in original.items()):
            raise ValueError('Host configuration changed during preparation; rerun')
        key.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if not key.exists():
            fd = os.open(key, os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600); os.close(fd)
        for path, data in files.items():
            atomic_write(path, data)
            if path.parent == home/'.local/bin':
                path.chmod(0o700)
            elif path == entry:
                # Executable, so the documented `jev-hook ...` check runs it
                # directly; clients still call it through the interpreter.
                path.chmod(0o755)
        # Always rewrite after a successful publish, including same-SHA reuse,
        # so clients stays the sorted union even when the release tree is kept.
        atomic_write(runtime/'host-installation.json',
                     (json.dumps(metadata, indent=2)+'\n').encode())
    except Exception:
        for path, data in original.items():
            # Restore only files still equal to our proposed content.
            if path.is_file() and path.read_bytes() == files[path]:
                if data is None:
                    path.unlink()
                else:
                    atomic_write(path, data)
        raise
    prune_install_backups(state, getattr(args, 'keep_install_backups', None), backup.name)
    report = {'installed': str(runtime), 'source_sha': sha, 'clients': clients,
              'backup': str(backup), 'key_file': str(key), 'native_live': 'not_measured'}
    if 'codex' in args.client:
        # Writing the hook file is not installing the hook. Codex gates hooks
        # behind TWO prompts, both in the TUI, and a refusal at either one is
        # silent: the client still reports the hooks as "Active", while the
        # ledger records no events for them. MEASURED on codex-cli 0.155.1 --
        # 73 PreToolUse events and zero UserPromptSubmit over 45 minutes,
        # because the newly written entries were still awaiting review.
        report['codex_hook_trust'] = {
            'state': 'not_measured',
            'gate_1': 'trust the working directory -- its own prompt says project-local '
                      'config, hooks and exec policies do not load until you do',
            'gate_2': '"Hooks need review" -> "Trust all and continue"; declining leaves '
                      'the hooks installed but never executed',
            'reinstall': 'Codex hashes the command string; the command names the stable '
                         'entry point, not releases/<sha>, so trust given once survives '
                         'upgrades. The first install after this change asks once more.',
            'verify': 'jev doctor --agent=codex recomputes the hash Codex compares; the '
                      'ledger is the authority, not the client\'s Active counter'}
    print(json.dumps(report, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--home', default=str(Path.home()))
    parser.add_argument('--client', action='append', choices=[*EVENTS, *CLIENT_ALIASES], required=True)
    parser.add_argument('--datarim-project', action='append', default=None)
    catalogs = parser.add_mutually_exclusive_group()
    catalogs.add_argument('--catalog-root', action='append', help='Authorize independent catalog ID=ABSOLUTE_PATH (repeatable)')
    catalogs.add_argument('--clear-catalog-roots', action='store_true', help='Disable independent catalogs without changing framework policy')
    parser.add_argument('--replace-legacy-root', action='append', default=[])
    parser.add_argument('--keep-install-backups', type=int, default=DEFAULT_KEEP_INSTALL_BACKUPS, metavar='N',
                        help='Keep the newest N install-backup-* directories in ~/.local/state/jev after a '
                             f'successful install (default {DEFAULT_KEEP_INSTALL_BACKUPS}); older ones are deleted')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    if args.keep_install_backups < 0:
        parser.error('--keep-install-backups must not be negative')
    args.client = sorted({CLIENT_ALIASES.get(c, c) for c in args.client})
    try:
        install(args)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print('jev install: '+str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
