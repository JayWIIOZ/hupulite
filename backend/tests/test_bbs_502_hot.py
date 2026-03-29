"""Network tests: bbs 502-hot list crawl."""

from __future__ import annotations

import unittest

from crawler.news_crawler import _session, fetch_bbs_502_hot_posts


class TestBbs502Hot(unittest.TestCase):
    def test_top10_shape(self) -> None:
        s = _session()
        items = fetch_bbs_502_hot_posts(s, limit=10)
        self.assertEqual(
            len(items),
            10,
            f"expected 10 hot posts, got {len(items)} (page structure may have changed)",
        )
        for i, row in enumerate(items):
            self.assertIsInstance(row.get("tid"), str, f"row {i} missing tid")
            self.assertTrue(row["tid"].isdigit(), f"row {i} invalid tid")
            self.assertIsInstance(row.get("title"), str)
            self.assertGreater(len(row["title"]), 0, f"row {i} empty title")
            self.assertTrue(
                row["source_url"].endswith(f"{row['tid']}.html"),
                f"row {i} source_url mismatch",
            )
            self.assertIn("502-hot", row.get("source_list_url", ""))

    def test_first_title_looks_like_hot_thread(self) -> None:
        s = _session()
        items = fetch_bbs_502_hot_posts(s, limit=1)
        self.assertEqual(len(items), 1)
        # 热帖标题通常较长；仅作弱校验避免误抓到导航链
        self.assertGreater(len(items[0]["title"]), 4)


if __name__ == "__main__":
    unittest.main()
