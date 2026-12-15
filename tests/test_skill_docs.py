#!/usr/bin/env python3
"""测试：仓库交付合规性（参赛规则「开源交付」项的自检）。

校验：中文 README、目标验收表、至少 3 个可运行测试文件、SKILL.md frontmatter、
以及 README/SKILL 中 Markdown 表格列数一致性（防止文档表格错列）。
"""
import io
import os
import re
import unittest

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(BASE, ".."))


def _read(name):
    with io.open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


def _table_rows_consistent(text):
    """逐表检查每行 '|' 数量与表头一致，返回不一致的行号列表。"""
    bad = []
    hdr = None
    for i, line in enumerate(text.split("\n"), 1):
        s = line.strip()
        if s.startswith("|") and s.endswith("|"):
            n = s.count("|")
            if hdr is None:
                hdr = n
            elif n != hdr:
                bad.append(i)
        else:
            hdr = None
    return bad


class SkillDocsTest(unittest.TestCase):
    def test_readme_is_chinese(self):
        t = _read("README.md")
        cjk = len(re.findall(r"[\u4e00-\u9fff]", t))
        self.assertGreater(cjk, 300, "README 中文内容过少")

    def test_readme_has_acceptance_table(self):
        t = _read("README.md")
        self.assertIn("验收", t)
        self.assertIn("验收要求", t)

    def test_at_least_three_runnable_tests(self):
        tests = [n for n in os.listdir(os.path.join(ROOT, "tests"))
                 if n.startswith("test_") and n.endswith(".py")]
        self.assertGreaterEqual(len(tests), 3)

    def test_skill_frontmatter(self):
        t = _read("SKILL.md")
        self.assertTrue(t.startswith("---"))
        self.assertRegex(t, r"name:\s*\S+")
        self.assertIn("description:", t)

    def test_markdown_tables_consistent(self):
        for name in ("README.md", "SKILL.md"):
            bad = _table_rows_consistent(_read(name))
            self.assertEqual(bad, [], "%s 表格列数不一致：%s" % (name, bad))


if __name__ == "__main__":
    unittest.main()