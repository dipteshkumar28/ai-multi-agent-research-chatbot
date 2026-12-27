import unittest

from memory.ingestion import (
    MAX_EXTRACTED_CHARS,
    DocumentIngestionError,
    _extract_json_payload,
    _split_text,
    extract_document_text,
)


class DocumentIngestionTests(unittest.TestCase):
    def test_extract_plain_text_document(self):
        text = (
            "The team decided to retain a separate validation period. "
            "The experiment failed when the validation period was reused "
            "for repeated parameter selection. This decision should be preserved."
        )
        extracted = extract_document_text("research-notes.txt", text.encode("utf-8"))
        self.assertIn("separate validation period", extracted)

    def test_reject_unsupported_file_type(self):
        with self.assertRaises(DocumentIngestionError):
            extract_document_text("notes.docx", b"some content " * 20)

    def test_reject_document_with_too_little_readable_text(self):
        with self.assertRaises(DocumentIngestionError):
            extract_document_text("empty.md", b"only a few words")

    def test_bound_extracted_text_length(self):
        text = "Research note with enough readable content. " * 2000
        extracted = extract_document_text("long.md", text.encode("utf-8"))
        self.assertEqual(len(extracted), MAX_EXTRACTED_CHARS)

    def test_parse_fenced_json_array(self):
        payload = _extract_json_payload(
            'Here is the result:\n```json\n'
            '{"memories":[{"memory_type":"belief","topic":"Risk",'
            '"content":"The team prioritizes drawdown control."}]}\n```'
        )
        self.assertEqual(len(payload), 1)
        self.assertEqual(payload[0]["memory_type"], "belief")

    def test_parse_direct_json_array(self):
        payload = _extract_json_payload(
            '[{"memory_type":"decision","topic":"Validation",'
            '"content":"Keep a holdout dataset."}]'
        )
        self.assertEqual(payload[0]["topic"], "Validation")

    def test_reject_invalid_json(self):
        with self.assertRaises(DocumentIngestionError):
            _extract_json_payload("This is not structured output.")

    def test_split_text_keeps_chunks_bounded(self):
        chunks = _split_text("x" * 28000)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(chunk) <= 10000 for chunk in chunks))
        self.assertLessEqual(len(chunks), 4)


if __name__ == "__main__":
    unittest.main()
