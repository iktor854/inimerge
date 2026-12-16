import unittest

from inimerge import parse_ini


class DuplicateKeyTests(unittest.TestCase):
    def test_last_duplicate_wins_and_keeps_position(self):
        doc = parse_ini('[app]\nhost = first\nport = 80\nhost = second\n')
        section = doc.sections['app']
        self.assertEqual(section.order, ['host', 'port'])
        self.assertEqual(section.values['host'], 'second')
        self.assertEqual(doc.render(), '[app]\nhost = second\nport = 80\n')


if __name__ == '__main__':
    unittest.main()
