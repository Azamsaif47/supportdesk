import unittest
from main import chunk_text


class ChunkTests(unittest.TestCase):
    def test_overlap_and_offsets(self):
        result = chunk_text("one two three four five six", 4, 2)
        self.assertEqual([x["text"] for x in result], ["one two three four", "three four five six"])
        self.assertEqual(result[-1]["end_word"], 6)

    def test_empty_and_unicode(self):
        self.assertEqual(chunk_text(""), [])
        self.assertEqual(chunk_text("你好 café", 2, 0)[0]["text"], "你好 café")

    def test_invalid_settings(self):
        for size, overlap in [(0, 0), (3, 3), (3, -1)]:
            with self.assertRaises(ValueError):
                chunk_text("hello", size, overlap)
