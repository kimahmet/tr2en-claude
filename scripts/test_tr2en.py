"""Offline tests: the Google call is faked. Run: python3 -m unittest scripts/test_tr2en.py"""
import os
import sys
import unittest
import urllib.parse

sys.path.insert(0, os.path.dirname(__file__))
from tr2en import translate  # noqa: E402


def fake_post(sent):
    def post(body, key):
        q = [v for k, v in urllib.parse.parse_qsl(body.decode()) if k == "q"]
        sent.extend(q)
        return {"data": {"translations": [{"translatedText": f"<EN:{s}>"} for s in q]}}
    return post


class TranslateTest(unittest.TestCase):
    def test_code_untouched_and_whitespace_kept(self):
        sent = []
        src = "Şunu düzelt:\n```py\nx = 'merhaba'\n```\n  sonra `ls -la` çalıştır.\n"
        out = translate(src, "k", post=fake_post(sent))
        self.assertEqual(sent, ["Şunu düzelt:", "sonra", "çalıştır."])
        self.assertEqual(out, "<EN:Şunu düzelt:>\n```py\nx = 'merhaba'\n```\n  <EN:sonra> `ls -la` <EN:çalıştır.>\n")

    def test_only_code_makes_no_request(self):
        def boom(body, key):
            raise AssertionError("should not call API")
        self.assertEqual(translate("`a` \n```b```", "k", post=boom), "`a` \n```b```")

    def test_plain_text(self):
        sent = []
        self.assertEqual(translate("Merhaba dünya", "k", post=fake_post(sent)), "<EN:Merhaba dünya>")


if __name__ == "__main__":
    unittest.main()
