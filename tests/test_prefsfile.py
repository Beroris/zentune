import unittest

from zentune.prefsfile import (PrefsFile, append_statement, format_statement, remove_statements,
                               replace_statement, same_value)

SAMPLE = '''// Mozilla User Preferences
/* block comment with user_pref("fake.pref", 1); inside */
# hash comment
user_pref("a.bool", true);
user_pref("a.int", -42);
user_pref("a.str", "he said \\"hi\\" \\\\ ok");
user_pref('single.quoted', 'x');
user_pref("unicode", "caf\\u00e9 \\ud83d\\ude00");
pref("default.pref", 5, locked);
user_pref("same.line.1", 1); user_pref("same.line.2", 2);
user_pref("a.int", 7);
'''


class ParseTests(unittest.TestCase):
    def test_values_and_last_wins(self):
        pf = PrefsFile.parse(SAMPLE)
        self.assertEqual(pf.errors, [])
        v = pf.values()
        self.assertIs(v["a.bool"], True)
        self.assertEqual(v["a.int"], 7)  # set twice; the last one wins, as in Gecko
        self.assertEqual(v["a.str"], 'he said "hi" \\ ok')
        self.assertEqual(v["single.quoted"], "x")
        self.assertEqual(v["unicode"], "café 😀")
        self.assertNotIn("fake.pref", v)
        self.assertNotIn("default.pref", v)
        self.assertEqual(pf.values("pref"), {"default.pref": 5})
        self.assertEqual([s.attrs for s in pf.statements if s.kind == "pref"], [("locked",)])

    def test_bad_line_does_not_hide_the_rest(self):
        pf = PrefsFile.parse('user_pref("ok.1", 1);\nuser_pref("broken" 2);\nuser_pref("ok.2", 2);\n')
        self.assertEqual(pf.values(), {"ok.1": 1, "ok.2": 2})
        self.assertEqual(len(pf.errors), 1)

    def test_round_trip_of_formatted_values(self):
        for value in (True, False, 0, -5, 2**31 - 1, "", 'quote " back \\ slash', "line\nbreak"):
            text = format_statement("x.y", value)
            self.assertTrue(same_value(PrefsFile.parse(text).values()["x.y"], value), text)

    def test_bool_is_not_int(self):
        self.assertFalse(same_value(True, 1))
        self.assertFalse(same_value(0, False))
        self.assertTrue(same_value(None, None))


class EditTests(unittest.TestCase):
    def test_remove_keeps_everything_else_byte_identical(self):
        pf = PrefsFile.parse(SAMPLE)
        target = [s for s in pf.statements if s.name == "a.bool"]
        out = remove_statements(SAMPLE, target)
        self.assertEqual(out, SAMPLE.replace('user_pref("a.bool", true);\n', ""))

    def test_remove_one_of_two_on_a_line(self):
        pf = PrefsFile.parse(SAMPLE)
        target = [s for s in pf.statements if s.name == "same.line.2"]
        out = remove_statements(SAMPLE, target)
        self.assertIn('user_pref("same.line.1", 1); \n', out)
        self.assertNotIn("same.line.2", out)

    def test_replace(self):
        pf = PrefsFile.parse(SAMPLE)
        st = [s for s in pf.statements if s.name == "a.str"][0]
        out = replace_statement(SAMPLE, st, "new")
        self.assertEqual(PrefsFile.parse(out).values()["a.str"], "new")
        self.assertEqual(len(out.splitlines()), len(SAMPLE.splitlines()))

    def test_append_respects_crlf(self):
        out = append_statement('user_pref("a", 1);\r\n', "b", 2)
        self.assertEqual(out, 'user_pref("a", 1);\r\nuser_pref("b", 2);\r\n')


if __name__ == "__main__":
    unittest.main()
