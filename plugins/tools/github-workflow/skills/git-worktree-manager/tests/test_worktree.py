import json
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'worktree.py'

class WorktreeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='worktree ação ')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.repo = self.root / 'projeto com espaços'
        self.repo.mkdir()
        self.git('init', '-q')
        self.git('config', 'user.email', 'test@example.invalid')
        self.git('config', 'user.name', 'Fixture')
        self.git('config', 'core.autocrlf', 'false')
        self.git('config', 'core.quotePath', 'false')
        self.git('config', 'commit.gpgsign', 'false')
        self.write('.gitignore', 'node_modules/\n.venv/\n.env\n/.ai/worktrees/\n')
        self.write('package.json', '{}')
        self.write('package-lock.json', '{}')
        self.write('frontend/package.json', '{}')
        self.git('add', '.')
        self.git('commit', '-qm', 'initial')
        self.write('node_modules/example/index.js', 'original')
        self.write('frontend/node_modules/example/index.js', 'nested')
        self.write('.env', 'secret-test')
        self.write('.venv/private', 'not portable')
        self.dest = self.repo / '.ai/worktrees/worktree with spaces'

    def git(self, *args):
        return subprocess.run(['git', '-C', str(self.repo), *args], check=True, capture_output=True, text=True).stdout.strip()

    def write(self, name, content):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')

    def run_script(self, *args, mode='copy', ref='HEAD', dest=None, detach=False):
        return subprocess.run([sys.executable, str(SCRIPT), 'create', '--repo', str(self.repo), '--path', str(dest or self.dest), '--ref', ref, *(['--detach'] if detach else ['--branch', 'fix/test']), '--mode', mode, *args], capture_output=True, text=True)

    def results(self, proc):
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    def test_copy_nested_and_isolation(self):
        head = self.git('rev-parse', 'HEAD')
        data = self.results(self.run_script())
        self.assertEqual(data['sha'], head)
        self.assertEqual({x['status'] for x in data['dependencies']}, {'copied'})
        f = self.dest / 'node_modules/example/index.js'
        f.write_text('changed')
        self.assertEqual((self.repo / 'node_modules/example/index.js').read_text(), 'original')
        self.assertTrue((self.dest / 'frontend/node_modules/example/index.js').exists())
        self.assertFalse((self.dest / '.env').exists())
        self.assertFalse((self.dest / '.venv').exists())
        self.assertEqual(self.git('rev-parse', 'HEAD'), head)
        self.assertEqual(self.git('status', '--porcelain'), '')
        self.git('worktree', 'remove', str(self.dest))
        self.assertTrue((self.repo / 'node_modules/example/index.js').exists())

    def test_dirty_lockfile_skips_copy(self):
        self.write('package-lock.json', '{"changed":true}')
        data = self.results(self.run_script())
        self.assertEqual({x['status'] for x in data['dependencies']}, {'skipped'})
        self.assertFalse((self.dest / 'node_modules').exists())

    def test_none_detached(self):
        data = self.results(self.run_script(mode='none', detach=True))
        self.assertIsNone(data['branch'])
        self.assertEqual(data['dependencies'][0]['status'], 'disabled')

    def test_existing_and_overlapping_refused(self):
        self.dest.mkdir(parents=True)
        self.assertNotEqual(self.run_script().returncode, 0)
        self.assertNotEqual(self.run_script(dest=self.repo / 'nested').returncode, 0)
        self.assertTrue(self.dest.is_dir())

    def test_missing_ignore_appended_and_effective(self):
        self.write('.gitignore', 'node_modules/\n.venv/\n.env')
        self.git('add', '.gitignore')
        self.git('commit', '-qm', 'old ignore rules')
        data = self.results(self.run_script(mode='none'))
        self.assertTrue(data['gitignore_added'])
        self.assertEqual((self.repo / '.gitignore').read_text(), 'node_modules/\n.venv/\n.env\n/.ai/worktrees/\n')
        self.assertEqual(self.git('status', '--porcelain'), 'M .gitignore')
        self.git('check-ignore', self.dest.relative_to(self.repo).as_posix() + '/')

    def test_relative_destination(self):
        data = self.results(self.run_script(mode='none', dest=Path('.ai/worktrees/relative')))
        self.assertEqual(Path(data['worktree']), self.repo / '.ai/worktrees/relative')
        self.assertFalse(data['gitignore_added'])

    def test_outside_and_nested_destinations_refused(self):
        for dest in (self.root / 'outside', self.repo / '.ai/worktrees/nested/child', self.repo / '.ai/worktrees/../escape'):
            self.assertNotEqual(self.run_script(mode='none', dest=dest).returncode, 0)
        self.assertFalse((self.root / 'outside').exists())

    def test_linked_container_refused(self):
        (self.repo / '.ai').mkdir()
        self.make_link(self.repo / '.ai/worktrees', self.root, True)
        self.assertNotEqual(self.run_script(mode='none').returncode, 0)
        self.assertFalse((self.root / self.dest.name).exists())

    def test_tracked_container_refused(self):
        self.write('.ai/worktrees/keep', 'tracked')
        self.git('add', '-f', '.ai/worktrees/keep')
        self.git('commit', '-qm', 'tracked worktree container')
        self.assertNotEqual(self.run_script(mode='none').returncode, 0)
        self.assertFalse(self.dest.exists())

    def test_nested_ignore_negation_refused(self):
        self.write('.ai/.gitignore', '!worktrees/\n')
        self.assertNotEqual(self.run_script(mode='none').returncode, 0)
        self.assertFalse(self.dest.exists())

    def test_linked_checkout_uses_primary_root(self):
        first = self.results(self.run_script(mode='none', detach=True))
        second = self.repo / '.ai/worktrees/second'
        proc = subprocess.run([sys.executable, str(SCRIPT), 'create', '--repo', first['worktree'], '--path', '.ai/worktrees/second', '--ref', 'HEAD', '--detach', '--mode', 'none'], capture_output=True, text=True)
        self.assertEqual(Path(self.results(proc)['worktree']), second)
        self.assertFalse((self.dest / '.ai/worktrees/second').exists())

    def test_symlink_requires_explicit_consent(self):
        self.assertNotEqual(self.run_script(mode='symlink').returncode, 0)
        self.assertFalse(self.dest.exists())

    def make_link(self, path, target, directory=False):
        try:
            path.symlink_to(target, target_is_directory=directory)
        except OSError as e:
            self.skipTest(str(e))

    def test_external_link_skipped(self):
        self.make_link(self.repo / 'node_modules/external', self.root, True)
        data = self.results(self.run_script())
        root = next(x for x in data['dependencies'] if x['path'] == 'node_modules')
        self.assertEqual(root['status'], 'skipped')
        self.assertFalse((self.dest / 'node_modules').exists())

    def test_relative_internal_link(self):
        self.make_link(self.repo / 'node_modules/alias', 'example', True)
        self.results(self.run_script())
        self.assertTrue((self.dest / 'node_modules/alias').is_symlink())
        self.assertEqual((self.dest / 'node_modules/alias/index.js').read_text(), 'original')

    def test_workspace_link_maps_to_new_checkout(self):
        self.make_link(self.repo / 'node_modules/frontend', '../frontend', True)
        self.results(self.run_script())
        self.assertEqual((self.dest / 'node_modules/frontend').resolve(), self.dest / 'frontend')

    def test_link_to_git_metadata_refused(self):
        self.make_link(self.repo / 'node_modules/unsafe', '../.git', True)
        data = self.results(self.run_script())
        root = next(x for x in data['dependencies'] if x['path'] == 'node_modules')
        self.assertEqual(root['status'], 'skipped')

    def test_symlink_mode(self):
        probe = self.root / 'probe'
        self.make_link(probe, self.repo, True)
        probe.unlink()
        data = self.results(self.run_script('--allow-shared-write-risk', mode='symlink'))
        self.assertEqual({x['status'] for x in data['dependencies']}, {'linked'})
        self.assertEqual((self.dest / 'node_modules').resolve(), (self.repo / 'node_modules').resolve())
        (self.dest / 'node_modules').unlink()
        (self.dest / 'frontend/node_modules').unlink()
        self.git('worktree', 'remove', str(self.dest))
        self.assertTrue((self.repo / 'node_modules/example/index.js').exists())

    @unittest.skipUnless(os.name == 'nt', 'Windows junction-specific test')
    def test_junction_container_refused(self):
        (self.repo / '.ai').mkdir()
        junction = self.repo / '.ai/worktrees'
        target = self.root / 'external'
        target.mkdir()
        # cmd built-in, invoked only with fixture-generated paths.
        result = subprocess.run(['cmd.exe', '/d', '/c', 'mklink', '/J',
                                 str(junction), str(target)],
                                capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors='replace'))
        self.addCleanup(lambda: junction.rmdir() if junction.exists() else None)
        self.assertNotEqual(self.run_script(mode='none').returncode, 0)
        self.assertEqual(list(target.iterdir()), [])

    @unittest.skipUnless(os.name == 'nt', 'Windows junction-specific test')
    def test_dependency_junction_refused(self):
        junction = self.repo / 'node_modules/junction'
        target = self.root / 'external'
        target.mkdir()
        result = subprocess.run(['cmd.exe', '/d', '/c', 'mklink', '/J',
                                 str(junction), str(target)],
                                capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors='replace'))
        self.addCleanup(lambda: junction.rmdir() if junction.exists() else None)
        data = self.results(self.run_script())
        self.assertEqual(next(x for x in data['dependencies']
                              if x['path'] == 'node_modules')['status'], 'skipped')
        self.assertFalse((self.dest / 'node_modules').exists())

    def test_crlf_ignore_preserved(self):
        path = self.repo / '.gitignore'
        path.write_bytes(b'node_modules/\r\n.venv/\r\n.env\r\n')
        self.git('add', '.gitignore')
        self.git('commit', '-qm', 'CRLF ignore')
        self.results(self.run_script(mode='none'))
        self.assertEqual(path.read_bytes(),
                         b'node_modules/\r\n.venv/\r\n.env\r\n/.ai/worktrees/\r\n')

    def test_tracked_dependency_refused(self):
        self.git('add', '-f', 'node_modules/example/index.js')
        self.git('commit', '-qm', 'tracked dependency')
        data = self.results(self.run_script())
        root = next(x for x in data['dependencies'] if x['path'] == 'node_modules')
        self.assertEqual(root['status'], 'skipped')
        self.assertEqual((self.dest / 'node_modules/example/index.js').read_text(), 'original')

if __name__ == '__main__':
    unittest.main()
