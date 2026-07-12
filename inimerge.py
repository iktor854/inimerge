'''Layered INI config merger.

Later files override earlier keys. The first time a section or key appears, its
position is recorded so rendered output is deterministic.
'''

import argparse
from dataclasses import dataclass, field
from pathlib import Path
import sys


class ParseError(ValueError):
    '''Raised when an INI document cannot be parsed.'''


@dataclass
class Section:
    '''One INI section and its ordered key/value pairs.'''

    name: str
    values: dict[str, str] = field(default_factory=dict)
    order: list[str] = field(default_factory=list)

    def set(self, key: str, value: str) -> None:
        if key not in self.values:
            self.order.append(key)
        self.values[key] = value

    def items(self):
        for key in self.order:
            yield key, self.values[key]


class IniDocument:
    '''An ordered collection of INI sections.'''

    def __init__(self) -> None:
        self.sections: dict[str, Section] = {}
        self.order: list[str] = []

    def ensure_section(self, name: str) -> Section:
        if name not in self.sections:
            self.sections[name] = Section(name)
            self.order.append(name)
        return self.sections[name]

    def set(self, section: str, key: str, value: str) -> None:
        self.ensure_section(section).set(key, value)

    def get(self, section: str, key: str, default=None):
        target = self.sections.get(section)
        if target is None:
            return default
        return target.values.get(key, default)

    def merge(self, other: 'IniDocument') -> 'IniDocument':
        for name in other.order:
            target = self.ensure_section(name)
            for key, value in other.sections[name].items():
                target.set(key, value)
        return self

    def render(self) -> str:
        lines: list[str] = []
        for name in self.order:
            section = self.sections[name]
            if name:
                if lines:
                    lines.append('')
                lines.append(f'[{name}]')
            for key, value in section.items():
                lines.append(f'{key} = {value}')
        if not lines:
            return ''
        return '\n'.join(lines) + '\n'


def parse_ini(text: str, source: str = '<string>') -> IniDocument:
    '''Parse text into an IniDocument.'''
    doc = IniDocument()
    current = doc.ensure_section('')
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith('#') or line.startswith(';'):
            continue
        if line.startswith('['):
            if not line.endswith(']'):
                raise ParseError(f'{source}:{lineno}: section header must end with ]')
            name = line[1:-1].strip()
            if not name:
                raise ParseError(f'{source}:{lineno}: section name is empty')
            if '[' in name or ']' in name:
                raise ParseError(f'{source}:{lineno}: section name contains brackets')
            current = doc.ensure_section(name)
            continue
        if '=' not in line:
            raise ParseError(f'{source}:{lineno}: expected key = value')
        key, value = line.split('=', 1)
        key = key.strip()
        value = value.strip()
        if not key:
            raise ParseError(f'{source}:{lineno}: key is empty')
        if '[' in key or ']' in key:
            raise ParseError(f'{source}:{lineno}: key contains brackets')
        current.set(key, value)
    return doc


def merge_documents(documents: list[IniDocument]) -> IniDocument:
    '''Merge documents in order, with later documents taking precedence.'''
    merged = IniDocument()
    for document in documents:
        merged.merge(document)
    return merged


def load_files(paths: list[Path], missing_ok: bool = False) -> list[IniDocument]:
    '''Read and parse INI files in precedence order.'''
    documents: list[IniDocument] = []
    for path in paths:
        if not path.exists():
            if missing_ok:
                continue
            raise FileNotFoundError(path)
        documents.append(parse_ini(path.read_text(encoding='utf-8'), str(path)))
    return documents


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='inimerge',
        description='Merge layered INI configs; later files override earlier keys.',
    )
    parser.add_argument('inputs', nargs='+', type=Path, help='INI files in precedence order')
    parser.add_argument('--out', type=Path, help='write merged config here instead of stdout')
    parser.add_argument('--missing-ok', action='store_true', help='skip input files that do not exist')
    return parser


def run(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        documents = load_files(args.inputs, missing_ok=args.missing_ok)
    except FileNotFoundError as exc:
        print(f'inimerge: missing input: {exc.args[0]}', file=sys.stderr)
        return 2
    except OSError as exc:
        print(f'inimerge: cannot read input: {exc}', file=sys.stderr)
        return 2
    except ParseError as exc:
        print(f'inimerge: {exc}', file=sys.stderr)
        return 2
    merged = merge_documents(documents)
    output = merged.render()
    if args.out is None:
        sys.stdout.write(output)
        return 0
    try:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(output, encoding='utf-8')
    except OSError as exc:
        print(f'inimerge: cannot write output: {exc}', file=sys.stderr)
        return 2
    return 0


def main() -> int:
    return run()


if __name__ == '__main__':
    raise SystemExit(main())
