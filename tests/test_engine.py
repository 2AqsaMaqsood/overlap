import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from detector.engine import analyze, compare, containment, jaccard, shingle_list, tokenize
from detector.files import load_folder, write_csv
from server import create_server


class ShinglingTests(unittest.TestCase):
    def test_cleaning_ignores_case_and_punctuation(self):
        self.assertEqual([t[0] for t in tokenize("Hello, WORLD! It's fine.")],
                         ["hello", "world", "it's", "fine"])

    def test_three_word_shingles(self):
        self.assertEqual(shingle_list(["a", "b", "c", "d"], 3), [("a", "b", "c"), ("b", "c", "d")])

    def test_jaccard_worked_example(self):
        self.assertAlmostEqual(jaccard({1, 2, 3}, {2, 3, 4}), 0.5)
        self.assertEqual(jaccard(set(), set()), 0.0)

    def test_containment(self):
        self.assertEqual(containment({1, 2}, {1, 2, 3, 4}), 1.0)


class AnalyzeTests(unittest.TestCase):
    def test_pairs_are_ranked(self):
        result = analyze([("a", "the cat sat on the mat"), ("b", "dogs run in the park daily"),
                          ("c", "The cat sat on the mat!")])
        self.assertEqual(len(result["pairs"]), 3)
        self.assertEqual((result["pairs"][0]["a"], result["pairs"][0]["b"]), (0, 2))
        self.assertEqual(result["pairs"][0]["similarity"], 100.0)

    def test_assignment_text_is_ignored(self):
        question = "explain why software testing matters"
        items = [("a", question + " because bugs cost money"), ("b", question + " since users deserve care")]
        self.assertGreater(analyze(items)["pairs"][0]["similarity"], 0)
        self.assertLess(analyze(items, template=question)["pairs"][0]["shared"],
                        analyze(items)["pairs"][0]["shared"])

    def test_short_and_empty_documents(self):
        self.assertEqual(analyze([("a", ""), ("b", "hi")])["pairs"][0]["similarity"], 0.0)

    def test_invisible_characters_do_not_hide_copying(self):
        pair = analyze([("a", "copied words stay copied"), ("b", "cop​ied words stay copied")])["pairs"][0]
        self.assertEqual(pair["similarity"], 100.0)


class CompareTests(unittest.TestCase):
    def test_passage_offsets_and_links(self):
        data = compare(("a", "Intro here. The quick brown fox jumps. End."),
                       ("b", "Other start entirely: the quick brown fox jumps!"))
        a, b = data["a"], data["b"]
        pa = a["passages"][0]
        self.assertEqual(a["text"][pa["start"]:pa["end"]], "The quick brown fox jumps")
        self.assertEqual(pa["link"], 0)
        self.assertEqual(len(b["passages"]), 1)

    def test_offsets_count_emoji_like_a_browser(self):
        data = compare(("a", "\U0001F600 one two three"), ("b", "one two three"))
        self.assertEqual(data["a"]["passages"][0]["start"], 3)


class FileTests(unittest.TestCase):
    def test_reads_notepad_encodings_and_guards_csv(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            (folder / "=a.txt").write_bytes("café one two".encode("cp1252"))
            (folder / "b.TXT").write_bytes("café one two".encode("utf-16"))
            (folder / "skip.pdf").write_bytes(b"no")
            result = analyze(load_folder(folder))
            self.assertEqual(result["pairs"][0]["similarity"], 100.0)
            write_csv(result, folder / "out.csv", 30)
            self.assertIn("'=a.txt", (folder / "out.csv").read_text(encoding="utf-8-sig"))


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = create_server(0)
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def post(self, path, body, content_type="application/json"):
        request = urllib.request.Request(self.url + path, data=body.encode(),
                                         headers={"Content-Type": content_type})
        try:
            with urllib.request.urlopen(request) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            return error.code, json.load(error)

    def test_analyze_endpoint(self):
        docs = [{"name": "a", "text": "one two three"}, {"name": "b", "text": "one two three"}]
        status, data = self.post("/api/analyze", json.dumps({"documents": docs}))
        self.assertEqual((status, data["pairs"][0]["similarity"]), (200, 100.0))

    def test_bad_requests_get_a_message(self):
        for body in ['{"documents": []}', "not json", "[1]", '{"documents": [1, 2]}']:
            status, data = self.post("/api/analyze", body)
            self.assertEqual(status, 400, body)
            self.assertIn("error", data)
        self.assertEqual(self.post("/api/analyze", "{}", "text/plain")[0], 400)

    def test_sample_and_page_load(self):
        with urllib.request.urlopen(self.url + "/api/sample") as response:
            self.assertEqual(len(json.load(response)["documents"]), 6)
        with urllib.request.urlopen(self.url + "/") as response:
            self.assertIn(b"Overlap", response.read())


if __name__ == "__main__":
    unittest.main()
