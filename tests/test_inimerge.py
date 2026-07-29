import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from inimerge import ParseError, load_files, merge_documents, parse_ini, run


class ParseTests(unittest.TestCase):
    def test_parses_sections_and_values(self):
        doc = parse_ini('[app]\nhost = localhost\nport=8080\n')
        self.assertEqual(doc.get('app', 'host'), 'localhost')
        self.assertEqual(doc.get('app', 'port'), '8080')

    def test_keeps_first_position_for_duplicate_keys(self):
        doc = parse_ini('[app]\nhost = first\nport = 80\nhost = second\n')
        section = doc.sections['app']
        self.assertEqual(section.order, ['host', 'port'])
        self.assertEqual(section.values['host'], 'second')

    def test_ignores_comments_and_blank_lines(self):
        doc = parse_ini('# note\n\n[app]\n; another\nmode = fast\n')
        self.assertEqual(doc.get('app', 'mode'), 'fast')

    def test_rejects_malformed_input(self):
        with self.assertRaises(ParseError):
            parse_ini('[app\nkey=value\n')
        with self.assertRaises(ParseError):
            parse_ini('[app]\nkeyvalue\n')
        with self.assertRaises(ParseError):
            parse_ini('[app]\n=value\n')


class MergeTests(unittest.TestCase):
    def test_later_files_override_keys(self):
        base = parse_ini('[db]\nhost = old\nport = 5432\n[app]\nname = base\n')
        local = parse_ini('[db]\nhost = new\n[app]\nmode = debug\n[log]\nlevel = info\n')
        merged = merge_documents([base, local])
        self.assertEqual(merged.get('db', 'host'), 'new')
        self.assertEqual(merged.get('db', 'port'), '5432')
        self.assertEqual(merged.get('app', 'name'), 'base')
        self.assertEqual(merged.get('app', 'mode'), 'debug')
        self.assertEqual(merged.get('log', 'level'), 'info')

    def test_render_preserves_section_and_key_order(self):
        base = parse_ini('[db]\nhost = old\nport = 5432\n[app]\nname = base\n')
        local = parse_ini('[db]\nhost = new\n[app]\nmode = debug\n[log]\nlevel = info\n')
        merged = merge_documents([base, local])
        self.assertEqual(
            merged.render(),
            '[db]\nhost = new\nport = 5432\n\n[app]\nname = base\nmode = debug\n\n[log]\nlevel = info\n',
        )

    def test_top_level_keys_render_before_sections(self):
        doc = parse_ini('root = yes\n[app]\nname = demo\n')
        self.assertEqual(doc.render(), 'root = yes\n\n[app]\nname = demo\n')


class FileTests(unittest.TestCase):
    def test_load_files_reads_in_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / 'base.ini'
            local = Path(tmp) / 'local.ini'
            base.write_text('[db]\nhost = old\n', encoding='utf-8')
            local.write_text('[db]\nhost = new\n', encoding='utf-8')
            docs = load_files([base, local])
            self.assertEqual(len(docs), 2)
            self.assertEqual(docs[0].get('db', 'host'), 'old')
            self.assertEqual(docs[1].get('db', 'host'), 'new')

    def test_missing_file_can_be_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / 'base.ini'
            base.write_text('[db]\nhost = old\n', encoding='utf-8')
            docs = load_files([base, Path(tmp) / 'missing.ini'], missing_ok=True)
            self.assertEqual(len(docs), 1)
            with self.assertRaises(FileNotFoundError):
                load_files([Path(tmp) / 'missing.ini'])


class CliTests(unittest.TestCase):
    def test_writes_merged_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / 'base.ini'
            local = Path(tmp) / 'local.ini'
            out = Path(tmp) / 'nested' / 'merged.ini'
            base.write_text('[db]\nhost = old\n', encoding='utf-8')
            local.write_text('[db]\nhost = new\n', encoding='utf-8')
            code = run([str(base), str(local), '--out', str(out)])
            self.assertEqual(code, 0)
            self.assertEqual(out.read_text(encoding='utf-8'), '[db]\nhost = new\n')

    def test_stdout_is_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / 'base.ini'
            base.write_text('[db]\nhost = old\n', encoding='utf-8')
            stream = io.StringIO()
            with redirect_stdout(stream):
                code = run([str(base)])
            self.assertEqual(code, 0)
            self.assertEqual(stream.getvalue(), '[db]\nhost = old\n')

    def test_missing_input_reports_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / 'missing.ini'
            err = io.StringIO()
            with redirect_stderr(err):
                code = run([str(missing)])
            self.assertEqual(code, 2)
            self.assertIn('missing input', err.getvalue())

    def test_missing_ok_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / 'base.ini'
            base.write_text('[db]\nhost = old\n', encoding='utf-8')
            stream = io.StringIO()
            with redirect_stdout(stream):
                code = run([str(base), str(Path(tmp) / 'missing.ini'), '--missing-ok'])
            self.assertEqual(code, 0)
            self.assertEqual(stream.getvalue(), '[db]\nhost = old\n')


if __name__ == '__main__':
    unittest.main()
