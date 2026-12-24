import unittest

from domain import Block, ExportSession, MAX_HEIGHT, SharePlan


def selection():
    return (
        Block("text", "First", 820),
        Block("code", "for item in items:\n    print(item)", 770),
        Block("image", "synthetic:image-003", 2700),
        Block("text", "Last", 900),
    )


class WithheldRegressionTests(unittest.TestCase):
    def test_unique_page_ids_and_names_across_exports(self):
        controller = ExportSession("one")
        first = controller.start(selection())
        second = controller.start(selection())
        all_pages = first + second
        self.assertEqual(len({p.page_id for p in all_pages}), 4)
        self.assertEqual(len({p.filename for p in all_pages}), 4)
        self.assertTrue(all(p.filename.endswith(".png") for p in all_pages))

    def test_retry_only_unsaved_page_and_preserves_preview(self):
        controller = ExportSession("one")
        pages = controller.start(selection())
        calls = []

        def write(page):
            calls.append(page)
            return len(calls) != 2  # The first attempt at page 2 fails.

        controller.save_pending(write)
        self.assertEqual(controller.pages, pages)
        self.assertEqual(controller.saved_ids, {pages[0].page_id})
        self.assertEqual(set(controller.errors), {pages[1].page_id})
        controller.save_pending(write)
        controller.save_pending(write)  # Already complete.
        self.assertEqual(calls, [pages[0], pages[1], pages[1]])
        self.assertEqual(controller.saved_ids, {p.page_id for p in pages})
        self.assertEqual(controller.errors, {})

    def test_cancel_cleans_failed_cache_and_receipts(self):
        controller = ExportSession("one")
        controller.start(selection())
        controller.save_pending(lambda page: False)
        self.assertTrue(controller.errors)
        controller.cancel()
        self.assertIsNone(controller.export_id)
        self.assertEqual(controller.pages, ())
        self.assertEqual(controller.errors, {})
        self.assertEqual(controller.saved_ids, set())
        self.assertEqual(controller.share(False), SharePlan("none", ()))

    def test_switch_owner_rejects_late_receipt_even_after_return(self):
        controller = ExportSession("one")
        old_page = controller.start(selection())[0]
        old_export = controller.export_id
        controller.switch_owner("two")
        controller.start(selection())
        self.assertFalse(controller.accept_receipt("one", old_export, old_page.page_id))
        controller.switch_owner("one")
        controller.start(selection())
        self.assertFalse(controller.accept_receipt("one", old_export, old_page.page_id))
        self.assertEqual(controller.saved_ids, set())

    def test_cancelled_export_does_not_accept_receipt_or_continue_job(self):
        controller = ExportSession("one")
        old_page = controller.start(selection())[0]
        old_export = controller.export_id
        calls = []

        def write(page):
            calls.append(page)
            controller.switch_owner("two")
            controller.start((Block("text", "New", 20),))
            return True

        controller.save_pending(write)
        self.assertEqual(calls, [old_page])
        self.assertFalse(controller.accept_receipt("one", old_export, old_page.page_id))
        self.assertEqual(controller.saved_ids, set())
        self.assertEqual(controller.pages[0].blocks[0].text, "New")

    def test_invalid_page_id_cannot_be_confirmed(self):
        controller = ExportSession("one")
        controller.start(selection())
        self.assertFalse(
            controller.accept_receipt("one", controller.export_id, "missing")
        )
        self.assertEqual(controller.saved_ids, set())

    def test_unsupported_multi_share_falls_back_to_image_files(self):
        controller = ExportSession("one")
        pages = controller.start(selection())
        self.assertEqual(
            controller.share(False),
            SharePlan("save-individually", tuple(p.filename for p in pages)),
        )

    def test_exact_height_boundary_and_failure_preserves_current_preview(self):
        controller = ExportSession("one")
        blocks = (Block("text", "at limit", MAX_HEIGHT), Block("text", "tail", 1))
        pages = controller.start(blocks)
        self.assertEqual(len(pages), 2)
        self.assertEqual(tuple(b for p in pages for b in p.blocks), blocks)
        for invalid in ((), (Block("image", "too tall", MAX_HEIGHT + 1),)):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                controller.start(invalid)
            self.assertEqual(controller.pages, pages)


if __name__ == "__main__":
    unittest.main()
