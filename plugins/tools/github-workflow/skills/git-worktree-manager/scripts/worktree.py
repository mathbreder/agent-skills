#!/usr/bin/env python3
"""Create an isolated Git worktree and optionally reuse trusted Node dependencies."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile

LOCKS = {'package-lock.json', 'npm-shrinkwrap.json', 'pnpm-lock.yaml', 'yarn.lock', 'bun.lock', 'bun.lockb'}
CONFIG = LOCKS | {'package.json', '.npmrc', '.yarnrc', '.yarnrc.yml', 'pnpm-workspace.yaml', '.pnpmfile.cjs', 'pnpmfile.cjs', '.node-version', '.nvmrc', '.tool-versions', 'bunfig.toml'}


def git(repo, *args, check=True):
    return subprocess.run(['git', '-C', str(repo), *args], check=check, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def out(repo, *args):
    return git(repo, *args).stdout.decode('utf-8', 'surrogateescape').strip()


def tracked(repo):
    return {x.decode('utf-8', 'surrogateescape') for x in git(repo, 'ls-files', '-z').stdout.split(b'\0') if x}


def within(path, root):
    return path == root or root in path.parents


def linked(p):
    s = p.lstat()
    return p.is_symlink() or bool(getattr(s, 'st_file_attributes', 0) & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0))


def plain_path(p, root):
    """Reject symlinks/junctions in all existing components below root."""
    if not within(p, root):
        return False
    for part in [p, *p.parents]:
        if part == root:
            return True
        if os.path.lexists(part) and linked(part):
            return False
    return False


def relevant(name):
    p = Path(name)
    return p.name in CONFIG or 'patches' in p.parts or '.yarn/patches/' in name


def fingerprint(repo, files):
    result = {}
    # Include untracked/ignored config next to tracked packages, not their contents in output.
    paths = {name for name in files if relevant(name)}
    dirs = {Path('.')} | {Path(n).parent for n in files if Path(n).name in CONFIG}
    for d in dirs:
        for name in CONFIG:
            p = repo / d / name
            if os.path.lexists(p):
                paths.add((d / name).as_posix())
    for name in sorted(paths):
        p = repo / name
        if not plain_path(p, repo) or not p.is_file():
            raise ValueError('dependency configuration missing or linked')
        result[name] = hashlib.sha256(p.read_bytes()).digest()
    return result


def ignored(repo, rel):
    return git(repo, 'check-ignore', '-q', '--', rel + '/', check=False).returncode == 0


def has_tracked(files, rel):
    return any(n == rel or n.startswith(rel + '/') for n in files)


def inspect_tree(folder, root, destination, target_files):
    """No external links, junctions or special files. Relative internal links remain relative."""
    if linked(folder):
        raise ValueError('source dependency directory is linked')
    for parent, dirs, files in os.walk(folder, followlinks=False, onerror=lambda e: (_ for _ in ()).throw(e)):
        for name in dirs + files:
            p = Path(parent) / name
            if p.is_symlink():
                target = Path(os.readlink(p))
                lexical = Path(os.path.abspath(p.parent / target))
                resolved = lexical.resolve()
                if target.is_absolute() or not within(lexical, root) or not within(resolved, root):
                    raise ValueError('absolute/external dependency link')
                if not (within(lexical, folder) and within(resolved, folder)):
                    # Workspace package links are permitted only if they directly point to a
                    # tracked package directory present in the destination checkout.
                    rel = lexical.relative_to(root)
                    dest_pkg = destination / rel
                    if lexical != resolved or (rel / 'package.json').as_posix() not in target_files or not plain_path(dest_pkg, destination) or not dest_pkg.is_dir():
                        raise ValueError('dependency link outside its tree is not a trusted workspace package')
                if name in dirs:
                    dirs.remove(name)
            elif linked(p):
                raise ValueError('junction/reparse point in dependencies')
            elif not (p.is_dir() or p.is_file()):
                raise ValueError('special file in dependencies')


def reuse(source, target, mode):
    sf, tf = tracked(source), tracked(target)
    candidates = sorted({(Path(n).parent / 'node_modules').as_posix() for n in tf if Path(n).name == 'package.json'})
    results = []
    if mode == 'none':
        return [{'status': 'disabled', 'reason': 'no dependency reuse requested'}]
    try:
        a, b = fingerprint(source, sf), fingerprint(target, tf)
        compatible = a == b and any(Path(n).name in LOCKS for n in b)
    except (OSError, ValueError, RuntimeError):
        compatible = False
    for rel in candidates:
        src, dst = source / rel, target / rel
        entry = {'path': rel, 'status': 'skipped'}
        results.append(entry)
        try:
            if not compatible:
                raise ValueError('dependency manifests/configuration differ or lockfile absent')
            # Require a lockfile in this package or an ancestor, not an unrelated project.
            if not any((p / lock).is_file() for p in [dst.parent, *[q for q in dst.parent.parents if within(q, target)]] for lock in LOCKS):
                raise ValueError('no package or ancestor lockfile')
            if not plain_path(src, source) or not plain_path(dst, target) or not src.is_dir():
                raise ValueError('source missing or linked path')
            if os.path.lexists(dst) or has_tracked(sf, rel) or has_tracked(tf, rel) or not ignored(source, rel) or not ignored(target, rel):
                raise ValueError('destination exists or directory is tracked/not ignored')
            inspect_tree(src, source, target, tf)
            if mode == 'symlink':
                dst.symlink_to(src, target_is_directory=True)
            else:
                # Copy to a private staging directory; never hardlink or overwrite an existing tree.
                with tempfile.TemporaryDirectory(prefix='.breder-deps-', dir=dst.parent) as temp:
                    staged = Path(temp) / 'node_modules'
                    shutil.copytree(src, staged, symlinks=True)
                    if os.path.lexists(dst):
                        raise ValueError('destination appeared during copy')
                    staged.rename(dst)
            entry['status'] = 'linked' if mode == 'symlink' else 'copied'
        except (OSError, ValueError, RuntimeError) as e:
            entry['reason'] = str(e)
    return results


WORKTREE_DIR = '.ai/worktrees'
IGNORE_RULE = b'/.ai/worktrees/'


def worktree_root(source):
    records = git(source, 'worktree', 'list', '--porcelain', '-z').stdout.split(b'\0')
    roots = [Path(r[9:].decode('utf-8', 'surrogateescape')).resolve() for r in records if r.startswith(b'worktree ')]
    if not roots or out(roots[0], 'rev-parse', '--is-bare-repository') != 'false':
        raise ValueError('a non-bare primary checkout is required')
    return roots[0], roots


def ensure_ignore(root, target):
    path = root / '.gitignore'
    if os.path.lexists(path) and (linked(path) or not path.is_file()):
        raise ValueError('root .gitignore must be a regular file')
    if out(root, 'ls-files', '-u', '--', '.gitignore'):
        raise ValueError('root .gitignore has unresolved conflicts')
    data = path.read_bytes() if path.exists() else b''
    present = IGNORE_RULE in data.splitlines() or b'.ai/worktrees/' in data.splitlines()
    if not present:
        newline = b'\r\n' if b'\r\n' in data else b'\n'
        prefix = newline if data and not data.endswith(b'\n') else b''
        with path.open('ab') as f:
            f.write(prefix + IGNORE_RULE + newline)
    # Check the real path, not only the text: negation rules can override it.
    if not ignored(root, WORKTREE_DIR) or not ignored(root, target.relative_to(root).as_posix()):
        raise ValueError('worktree path is not effectively ignored; inspect .gitignore rules')
    return not present


def create(args):
    source = Path(out(Path(args.repo).resolve(), 'rev-parse', '--show-toplevel')).resolve()
    root, roots = worktree_root(source)
    base = root / WORKTREE_DIR
    given = Path(args.path)
    if '..' in given.parts:
        raise ValueError('parent traversal in destination is not allowed')
    raw = given if given.is_absolute() else root / given
    if raw.parent != base or not plain_path(raw, root):
        raise ValueError('destination must be a direct, unlinked child of .ai/worktrees in the primary checkout')
    if os.path.lexists(raw):
        raise ValueError('destination already exists')
    target = raw.resolve()
    # Only the primary checkout may contain the managed worktree directory.
    for existing in roots:
        if existing == root:
            continue
        if within(target, existing) or within(existing, target):
            raise ValueError('destination overlaps an existing worktree')
    if any(os.path.lexists(p) and not p.is_dir() for p in (root / '.ai', base)):
        raise ValueError('worktree container must be a directory')
    if has_tracked(tracked(root), WORKTREE_DIR):
        raise ValueError('worktree directory contains tracked files')
    if args.mode == 'symlink' and not args.allow_shared_write_risk:
        raise ValueError('symlink requires --allow-shared-write-risk')
    sha = out(source, 'rev-parse', '--verify', '--end-of-options', args.ref + '^{commit}')
    if args.branch:
        git(source, 'check-ref-format', '--branch', args.branch)
        if args.branch.startswith('-') or args.branch.startswith('@'):
            raise ValueError('invalid branch name')
        options = ['-b', args.branch]
    else:
        options = ['--detach']
    if git(source, 'ls-tree', '-r', '-z', sha, '--', WORKTREE_DIR).stdout:
        raise ValueError('target commit tracks files inside the worktree directory')
    ignore_added = ensure_ignore(root, target)
    base.mkdir(parents=True, exist_ok=True)
    # Prevent configured checkout hooks from executing during creation. Other Git filters/config
    # still require a trusted repository and execution environment.
    git(source, '-c', 'core.hooksPath=' + os.devnull, 'worktree', 'add', *options, '--', str(target), sha)
    report = {'worktree': str(target), 'source': str(source), 'branch': args.branch, 'sha': sha, 'mode': args.mode, 'gitignore': str(root / '.gitignore'), 'gitignore_added': ignore_added, 'dependencies': []}
    try:
        report['dependencies'] = reuse(source, target, args.mode)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as e:
        report['dependency_warning'] = str(e)
    print(json.dumps(report, ensure_ascii=True, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('create')
    p.add_argument('--repo', default='.')
    p.add_argument('--path', required=True, help='direct child of .ai/worktrees, relative to the primary checkout or absolute')
    p.add_argument('--ref', required=True)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument('--branch')
    group.add_argument('--detach', action='store_true')
    p.add_argument('--mode', choices=['copy', 'symlink', 'none'], default='copy')
    p.add_argument('--allow-shared-write-risk', action='store_true')
    args = parser.parse_args()
    try:
        create(args)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as e:
        detail = e.stderr.decode(errors='replace').strip() if isinstance(e, subprocess.CalledProcessError) else str(e)
        print(json.dumps({'error': detail, 'action': 'inspect git worktree list before retrying; no automatic deletion'}), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
