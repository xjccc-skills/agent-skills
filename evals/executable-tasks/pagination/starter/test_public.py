import unittest

from domain import Block, ExportSession, SharePlan


def long_selection():
    return (
        Block("text", "P1", 850),
        Block("code", "if ready:\n    emit()", 700),
        Block("image", "synthetic:512x2700", 2700),
        Block("text", "P2", 700),
    )


class PublicTests(unittest.TestCase):
    def test_short_selection_is_one_image(self):
        export = ExportSession("synthetic-owner")
        pages = export.start((Block("text", "Hello", 100),))
        self.assertEqual(len(pages), 1)
        self.assertEqual(
            export.share(False), SharePlan("files", (pages[0].filename,))
        )

    def test_long_selection_has_two_pages_and_no_missing_blocks(self):
        export = ExportSession("synthetic-owner")
        blocks = long_selection()
        pages = export.start(blocks)
        self.assertEqual(len(pages), 2)
        self.assertEqual(tuple(b for p in pages for b in p.blocks), blocks)
        self.assertEqual(
            export.share(True), SharePlan("files", tuple(p.filename for p in pages))
        )

    def test_successful_writer_records_each_page(self):
        export = ExportSession("synthetic-owner")
        pages = export.start(long_selection())
        calls = []
        export.save_pending(lambda page: calls.append(page.page_id) is None)
        self.assertEqual(calls, [page.page_id for page in pages])
        self.assertEqual(export.saved_ids, set(calls))
        self.assertEqual(export.errors, {})


if __name__ == "__main__":
    unittest.main()
