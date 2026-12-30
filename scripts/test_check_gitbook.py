import unittest
from check_gitbook import navigation, page_diagnostics


class Tests(unittest.TestCase):
    def test_summary_title_and_encoding(self):
        errors, pages, warnings, skipped, entries = navigation(
            '* [A](a%20b.md "Title")\n* [External](https://example.com/)\n',
            {"a b.md"})
        self.assertEqual((errors, pages, warnings, skipped, entries), ([], ["a b.md"], [], 1, 1))

    def test_missing_case_sensitive(self):
        self.assertTrue(navigation("* [A](a.md)", {"A.md"})[0])

    def test_duplicate_advisory(self):
        errors, _, warnings, _, _ = navigation("* [A](a.md)\n* [B](a.md)", {"a.md"})
        self.assertEqual(errors, [])
        self.assertEqual(len(warnings), 1)

    def test_page_diagnostics(self):
        text = "[ok](../ok.md)\n[bad](missing.md)\n[^1]\n{% hint style=\"info\" %}"
        warnings = page_diagnostics("sub/a.md", text, {"ok.md"})
        self.assertEqual(len(warnings), 3)

    def test_fence_and_defined_footnote(self):
        text = "~~~\n[ignored](no.md)\n~~~\n[^1]\n[^1]: Note\n"
        self.assertEqual(page_diagnostics("a.md", text, set()), [])


if __name__ == "__main__":
    unittest.main()
