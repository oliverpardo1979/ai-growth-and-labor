"""Conversion-contract tests; no network or LaTeX installation is required."""

import csv
import html
import importlib.util
import json
from pathlib import Path
import re
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("build_web_manuscript", ROOT / "scripts/build_web_manuscript.py")
web = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(web)


class SourceParsingTests(unittest.TestCase):
    def test_comments_do_not_publish_inactive_content(self):
        value = web.strip_comments("before% hidden\nafter\\% literal\n%\\input{inactive}\n")
        self.assertEqual(value, "beforeafter\\% literal\n")

    def test_blank_line_after_comment_remains_paragraph_break(self):
        value = web.strip_comments("first paragraph% hidden\n\nsecond paragraph\n")
        self.assertIn("first paragraph\n\nsecond paragraph", value)

    def test_verbatim_percent_is_literal(self):
        value = "\\begin{verbatim}\n20% literal\n\\end{verbatim}\n"
        self.assertEqual(web.strip_comments(value), value)

    def test_group_rules_leave_table_headings_in_place(self):
        value = r"Impact\\\cmidrule(lr){3-4}\cmidrule(lr){5-7}Output & Wage"
        self.assertEqual(web.clean_layout(value), r"Impact\\Output & Wage")

    def test_transition_table_multiline_labels_ignore_printer_spacing(self):
        value = r"\shortstack{\vphantom{Ag}Real wage\\\vphantom{Ag}(\%)}"
        self.assertEqual(web.clean_layout(value), r"Real wage (\%)")

    def test_nested_groups(self):
        value, end = web.group(r"{A {nested} \{literal\}} tail", 0)
        self.assertEqual(value, r"A {nested} \{literal\}")
        self.assertEqual(r"{A {nested} \{literal\}} tail"[end:], " tail")

    def test_flatten_only_active_inputs(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "main.tex").write_text("%\\input{missing}\n\\input{child}", encoding="utf-8")
            (root / "child.tex").write_text("Active text", encoding="utf-8")
            seen = []
            result = web.flatten(root / "main.tex", root, seen)
            self.assertIn("Active text", result)
            self.assertEqual(len(seen), 2)

    def test_input_cycles_fail(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "main.tex").write_text(r"\input{main}", encoding="utf-8")
            with self.assertRaises(web.ConversionError):
                web.flatten(root / "main.tex", root, [])


class NumberingTests(unittest.TestCase):
    APPENDIX_NUMBERING = (r"\appendix\numberwithin{equation}{section}"
                          r"\renewcommand{\theequation}{\thesection\arabic{equation}}")

    def test_rows_do_not_split_matrix(self):
        rows = web.split_math_rows(r"A&=\begin{pmatrix}1&2\\3&4\end{pmatrix}\\b&=c")
        self.assertEqual(len(rows), 2)

    def test_numbering_and_subnumbering_match_aux(self):
        labels = {key: {"number": number} for key, number in {"one": "1", "group": "2", "a": "2a", "b": "2b"}.items()}
        source = (r"\begin{equation}x=y\label{one}\end{equation}"
                  r"\begin{subequations}\label{group}\begin{align}a&=b\label{a}\\c&=d\label{b}\end{align}\end{subequations}")
        numbering = web.EquationNumbering(labels)
        result = numbering.apply(source)
        self.assertIn(r"\tag{1}", result)
        self.assertIn(r"\tag{2a}", result)
        self.assertIn(r"\tag{2b}", result)
        self.assertEqual(numbering.numbered_rows, 3)
        self.assertEqual(numbering.checked_labels, set(labels))

    def test_stale_numbering_fails(self):
        numbering = web.EquationNumbering({"x": {"number": "8"}})
        with self.assertRaises(web.ConversionError):
            numbering.apply(r"\begin{equation}x=y\label{x}\end{equation}")

    def test_nonumber_does_not_advance_counter(self):
        numbering = web.EquationNumbering({"x": {"number": "1"}})
        result = numbering.apply(r"\begin{align}a&=b\nonumber\\c&=d\label{x}\end{align}")
        self.assertEqual(result.count(r"\tag{"), 1)

    def test_appendix_sections_reset_but_subsections_and_starred_sections_do_not(self):
        numbers = {"main": "1", "main-next": "2", "a1": "A1", "a2": "A2", "a3": "A3", "b1": "B1"}
        labels = {key: {"number": number} for key, number in numbers.items()}
        source = (r"\section{Main}\begin{equation}x=y\label{main}\end{equation}"
                  r"\section{More main text}\begin{equation}x=y\label{main-next}\end{equation}"
                  + self.APPENDIX_NUMBERING +
                  r"\section[Proofs]{Proofs {and details}}\begin{equation}x=y\label{a1}\end{equation}"
                  r"\subsection{Another proof}\begin{equation*}x=y\end{equation*}"
                  r"\begin{align}x&=y\notag\\a&=b\label{a2}\end{align}"
                  r"\section*{An unnumbered heading}\begin{equation}x=y\label{a3}\end{equation}"
                  r"\section{Numerical methods}\begin{equation}x=y\label{b1}\end{equation}")
        numbering = web.EquationNumbering(labels)
        result = web.clean_layout(numbering.apply(source))
        self.assertEqual(re.findall(r"\\tag\{([^}]+)\}", result), list(numbers.values()))
        self.assertEqual(numbering.numbered_rows, 6)
        self.assertEqual(numbering.checked_labels, set(labels))
        self.assertIn(r"\section[Proofs]{Proofs {and details}}", result)
        self.assertIn(r"\section*{An unnumbered heading}", result)
        for command in (r"\appendix", r"\numberwithin", r"\renewcommand"):
            self.assertNotIn(command, result)

    def test_appendix_subequations_share_prefixed_parent_counter(self):
        labels = {key: {"number": number} for key, number in
                  {"parent": "A14", "a": "A14a", "b": "A14b", "next": "A15", "b1": "B1"}.items()}
        source = (self.APPENDIX_NUMBERING + r"\section{Proofs}"
                  + r"\begin{equation}x=y\end{equation}" * 13 +
                  r"\subsection{Grouped result}\begin{subequations}\label{parent}"
                  r"\begin{align}a&=b\label{a}\\b&=c\nonumber\\c&=d\label{b}\end{align}"
                  r"\end{subequations}\begin{equation}x=y\label{next}\end{equation}"
                  r"\section{Methods}\begin{equation}x=y\label{b1}\end{equation}")
        numbering = web.EquationNumbering(labels)
        tags = re.findall(r"\\tag\{([^}]+)\}", numbering.apply(source))
        self.assertEqual(tags, [f"A{i}" for i in range(1, 14)] + ["A14a", "A14b", "A15", "B1"])
        self.assertEqual(numbering.numbered_rows, 17)
        self.assertEqual(numbering.checked_labels, set(labels))

    def test_appendix_without_numberwithin_keeps_global_equation_counter(self):
        source = (r"\begin{equation}x=y\end{equation}\appendix\section{Proofs}"
                  r"\begin{equation}x=y\label{x}\end{equation}")
        result = web.EquationNumbering({"x": {"number": "2"}}).apply(source)
        self.assertEqual(re.findall(r"\\tag\{([^}]+)\}", result), ["1", "2"])

    def test_numberwithin_default_separator_is_not_silently_removed(self):
        source = (r"\appendix\numberwithin{equation}{section}\section{Proofs}"
                  r"\begin{equation}x=y\label{x}\end{equation}")
        result = web.EquationNumbering({"x": {"number": "A.1"}}).apply(source)
        self.assertIn(r"\tag{A.1}", result)

    def test_stale_or_missing_appendix_labels_fail(self):
        source = (self.APPENDIX_NUMBERING + r"\section{Proofs}"
                  r"\begin{equation}x=y\label{x}\end{equation}")
        for labels in ({}, {"x": {"number": "8"}}, {"x": {"number": "A.1"}},
                       {"x": {"number": "A2"}}, {"x": {"number": "B1"}}):
            with self.subTest(labels=labels), self.assertRaisesRegex(web.ConversionError, "Equation numbering mismatch"):
                web.EquationNumbering(labels).apply(source)

    def test_stale_appendix_subequation_parent_and_children_fail(self):
        source = (self.APPENDIX_NUMBERING + r"\section{Proofs}"
                  r"\begin{subequations}\label{parent}"
                  r"\begin{equation}x=y\label{child}\end{equation}\end{subequations}")
        for numbers in ({"parent": "A2", "child": "A1a"}, {"parent": "A1", "child": "A2a"}):
            labels = {key: {"number": number} for key, number in numbers.items()}
            with self.subTest(numbers=numbers), self.assertRaisesRegex(web.ConversionError, "Equation numbering mismatch"):
                web.EquationNumbering(labels).apply(source)

    def test_unsupported_equation_numbering_controls_fail_closed(self):
        for source in (r"\numberwithin{equation}{section}",
                       r"\appendix\numberwithin{equation}{subsection}",
                       r"\appendix\renewcommand{\theequation}{\thesection\arabic{equation}}",
                       r"\appendix\numberwithin{equation}{section}\renewcommand{\theequation}{\roman{equation}}"):
            with self.subTest(source=source), self.assertRaises(web.ConversionError):
                web.EquationNumbering({}).apply(source)

    def test_theorem_title_and_body_survive(self):
        source = r"\begin{proposition}[A title]\label{p}Body text.\end{proposition}"
        result = web.prepare_theorems(source, {"p": {"number": "1"}})
        self.assertIn("Proposition 1 (A title)", result)
        self.assertIn("Body text.", result)
        self.assertIn(r"\label{p}", result)

    def test_corollaries_have_independent_checked_counters(self):
        source = (r"\begin{proposition}\label{p1}First.\end{proposition}"
                  r"\begin{corollary}[An implication]\label{c1}Implication.\end{corollary}"
                  r"\begin{proposition}\label{p2}Second.\end{proposition}"
                  r"\begin{corollary}\label{c2}Another.\end{corollary}")
        labels = {key: {"number": number} for key, number in
                  {"p1": "1", "c1": "1", "p2": "2", "c2": "2"}.items()}
        result = web.prepare_theorems(source, labels)
        for heading in ("Proposition 1.", "Proposition 2.",
                        "Corollary 1 (An implication).", "Corollary 2."):
            self.assertIn(heading, result)
        self.assertEqual(result.count(r"\begin{quote}"), 4)
        self.assertEqual(result.count(r"\end{quote}"), 4)
        self.assertNotIn(r"\begin{corollary}", result)
        labels["c2"]["number"] = "3"
        with self.assertRaisesRegex(web.ConversionError, "Theorem numbering mismatch"):
            web.prepare_theorems(source, labels)

    def test_supplementary_sections_equations_and_theorems_match_aux(self):
        preamble = (r"\renewcommand{\thesection}{S\arabic{section}}"
                    r"\numberwithin{equation}{section}"
                    r"\newtheorem{proposition}{Proposition}"
                    r"\renewcommand{\theproposition}{S\arabic{proposition}}")
        labels = {key: {"number": number} for key, number in
                  {"eq": "S3.1", "next": "S4.1", "p": "S1"}.items()}
        numbering, prefixes = web.supplement_numbering(preamble, labels)
        source = (r"\section{Simulations}\section{Reversal}\section{Bounded results}"
                  r"\begin{equation}x=y\label{eq}\end{equation}"
                  r"\begin{proposition}[Low cap]\label{p}Statement.\end{proposition}"
                  r"\section{Uncapped results}\begin{equation}x=y\label{next}\end{equation}")
        result = web.prepare_theorems(numbering.apply(source), labels, prefixes)
        self.assertEqual(re.findall(r"\\tag\{([^}]+)\}", result), ["S3.1", "S4.1"])
        self.assertIn("Proposition S1 (Low cap)", result)
        self.assertEqual(numbering.checked_labels, {"eq", "next"})

    def test_supplementary_numbering_fails_closed_on_unsupported_formats(self):
        section = r"\renewcommand{\thesection}{S\arabic{section}}"
        for preamble in ("", section + r"\newtheorem{proposition}{Proposition}",
                         section + r"\renewcommand{\theequation}{S\arabic{equation}}"):
            with self.subTest(preamble=preamble), self.assertRaises(web.ConversionError):
                web.supplement_numbering(preamble, {})


class CitationAndValidationTests(unittest.TestCase):
    def test_possessive_author_with_parenthesized_year(self):
        citations = {"baumol1967": {"author": "Baumol", "year": "1967"}}
        result, used = web.prepare_citations(r"\citeauthor{baumol1967}'s~\citeyearpar{baumol1967}", citations)
        self.assertEqual(result, r"\hyperlink{ref-baumol1967}{Baumol}'s~(\hyperlink{ref-baumol1967}{1967})")
        self.assertEqual(used, {"baumol1967"})

    def test_citation_locator_and_multiple_keys(self):
        citations = {"a": {"author": "One", "year": "2000"}, "b": {"author": "Two", "year": "2001"}}
        value, used = web.prepare_citations(r"\citet[p.~7]{a}; \citep{a,b}", citations)
        self.assertIn("One (2000, p.~7)", value)
        self.assertIn("One, 2000", value)
        self.assertIn("Two, 2001", value)
        self.assertEqual(used, {"a", "b"})

    def test_unrecognized_raw_tex_fails(self):
        ast = {"blocks": [{"t": "RawBlock", "c": ["latex", r"\unknown{important content}"]}]}
        with self.assertRaises(web.ConversionError):
            web.transform_ast(ast, {})

    def test_reference_uses_compiled_item_number(self):
        ast = {"blocks": [{"t": "Para", "c": [{"t": "RawInline", "c": ["latex", r"\ref{case}"]}]}]}
        web.transform_ast(ast, {"case": {"number": "1(iv)"}})
        self.assertEqual(ast["blocks"][0]["c"][0]["c"][1][0]["c"], "1(iv)")

    def test_literal_path_becomes_code_without_inventing_a_link(self):
        value = "scripts/report_competitive_main_comparison.py"
        for kind in ("RawInline", "RawBlock"):
            with self.subTest(kind=kind):
                raw = {"t": kind, "c": ["latex", r"\path{" + value + "}"]}
                ast = {"blocks": [{"t": "Para", "c": [raw]}] if kind == "RawInline" else [raw]}
                web.transform_ast(ast, {})
                self.assertEqual(ast["blocks"][0]["c"],
                                 [{"t": "Code", "c": [["", [], []], value]}])
                self.assertNotIn('"Link"', json.dumps(ast))

    def test_supplement_reference_targets_main_label(self):
        label = {"paper-p": {"number": "2", "html_target": "p"}}
        for node in (
            {"t": "RawInline", "c": ["latex", r"\ref{paper-p}"]},
            {"t": "Link", "c": [["", [], [["reference", "paper-p"]]], [], ["#paper-p", ""]]},
        ):
            ast = {"blocks": [{"t": "Para", "c": [node]}]}
            web.transform_ast(ast, label)
            self.assertEqual(ast["blocks"][0]["c"][0]["c"][2][0], "#p")

    def test_supplement_resolves_unprefixed_and_legacy_main_references(self):
        labels = web.supplement_labels({"local": {"number": "S3.1"}}, {"main": {"number": "A2"}})
        ast = {"blocks": [{"t": "Para", "c": [
            {"t": "RawInline", "c": ["latex", r"\eqref{" + key + "}"]}
            for key in ("main", "paper-main", "local")]}]}
        web.transform_ast(ast, labels)
        links = ast["blocks"][0]["c"]
        self.assertEqual([node["c"][2][0] for node in links], ["#main", "#main", "#local"])
        self.assertEqual([node["c"][1][0]["c"] for node in links], ["(A2)", "(A2)", "(S3.1)"])

    def test_supplement_label_collisions_fail(self):
        for local in ({"same": {}}, {"paper-same": {}}):
            with self.subTest(local=local), self.assertRaises(web.ConversionError):
                web.supplement_labels(local, {"same": {}})

    def test_two_bibliographies_merge_and_fail_on_conflicts(self):
        merged = web.merge_bibliographies([("shared", "An entry."), ("main", "Main.")],
                                         [("shared", "An\nentry."), ("extra", "Extra.")])
        self.assertEqual([key for key, _ in merged], ["shared", "main", "extra"])
        with self.assertRaisesRegex(web.ConversionError, "Conflicting compiled bibliography"):
            web.merge_bibliographies([("key", "Old version")], [("key", "New version")])

    def test_digital_deep_link_stays_within_reader(self):
        node = {"t": "Link", "c": [["", [], []], [],
                ["https://oliverpardo1979.github.io/ai-growth-and-labor/#additional-results", ""]]}
        ast = {"blocks": [{"t": "Para", "c": [node]}]}
        web.transform_ast(ast, {})
        self.assertEqual(node["c"][2][0], "#additional-results")

    def test_frontmatter_separators_are_preserved(self):
        ast = {"blocks": [{"t": "Para", "c": [
            {"t": "RawInline", "c": ["latex", r"\quad"]},
            {"t": "RawInline", "c": ["latex", r"\textbar"]}]}]}
        web.transform_ast(ast, {})
        self.assertEqual(ast["blocks"][0]["c"], [{"t": "Space"}, {"t": "Str", "c": "|"}])

    def test_unnumbered_paragraph_keeps_anchor_not_parent_number(self):
        ast = {"blocks": [{"t": "Header", "c": [4, ["p", [], []],
                [{"t": "Str", "c": "Numerical construction"}]]}]}
        sections = web.transform_ast(ast, {"p": {"number": "B.5", "destination": "section*.15"}})
        self.assertEqual(sections[0]["number"], "")
        self.assertEqual(ast["blocks"][0]["c"][1][0], "p")

    def test_literal_path_does_not_admit_other_raw_tex(self):
        for raw in (r"\path{scripts/a.py}\unknown{content}",
                    r"\path{\unknown{content}}", r"\path|scripts/a.py|"):
            with self.subTest(raw=raw), self.assertRaises(web.ConversionError):
                web.transform_ast({"blocks": [{"t": "RawBlock", "c": ["latex", raw]}]}, {})

    def test_corollary_gets_theorem_class(self):
        ast = {"blocks": [{"t": "BlockQuote", "c": [
            {"t": "Para", "c": [{"t": "Strong", "c": [
                {"t": "Str", "c": "Corollary 1 (Growth)."}]}]},
            {"t": "Para", "c": [{"t": "Str", "c": "Body."}]}
        ]}]}
        web.transform_ast(ast, {})
        self.assertEqual(ast["blocks"][0]["t"], "Div")
        self.assertEqual(ast["blocks"][0]["c"][0][1], ["theorem", "corollary"])
        self.assertIn("Body.", json.dumps(ast))

    def test_supplementary_theorem_gets_theorem_class(self):
        ast = {"blocks": [{"t": "BlockQuote", "c": [
            {"t": "Para", "c": [{"t": "Strong", "c": [{"t": "Str", "c": "Proposition S1."}]}]},
            {"t": "Para", "c": [{"t": "Str", "c": "Statement."}]}]}]}
        web.transform_ast(ast, {})
        self.assertEqual(ast["blocks"][0]["c"][0][1], ["theorem", "proposition"])


class DiagramCropTests(unittest.TestCase):
    def test_last_diagram_excludes_earlier_figure_and_prose(self):
        import pymupdf as fitz
        with fitz.open() as document:
            page = document.new_page(width=500, height=600)
            page.draw_rect(fitz.Rect(40, 30, 300, 110))
            page.insert_text((40, 150), "Earlier figure caption and discussion")
            page.draw_rect(fitz.Rect(70, 240, 350, 300))
            page.insert_text((90, 270), "Current diagram")
            clip = web.diagram_clip(page, 330)
            self.assertGreater(clip.y0, 200)
            self.assertGreater(clip.y1, 300)

    def test_axes_with_zero_area_remain_in_crop(self):
        import pymupdf as fitz
        with fitz.open() as document:
            page = document.new_page(width=500, height=600)
            page.draw_line((70, 200), (70, 400))
            page.draw_line((70, 400), (350, 400))
            page.draw_rect(fitz.Rect(90, 220, 320, 300))
            page.insert_text((35, 360), "Long-run AI efficiency", rotate=90)
            clip = web.diagram_clip(page, 440)
            self.assertTrue(clip.contains(page.search_for("Long-run AI efficiency")[0]))
            self.assertLess(clip.y0, 200)
            self.assertGreater(clip.y1, 400)


class GeneratedManuscriptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = ROOT / "docs/generated/manuscript-meta.json"
        if not path.exists():
            raise unittest.SkipTest("Run the web-manuscript build before integration tests")
        cls.meta = json.loads(path.read_text(encoding="utf-8"))
        cls.content = (path.parent / "manuscript.html").read_text(encoding="utf-8")

    def test_active_input_graph_and_hash_match(self):
        seen = []
        source = web.flatten(ROOT / "main_rewrite.tex", ROOT, seen)
        self.assertEqual(self.meta["source_files"], [p.relative_to(ROOT).as_posix() for p in seen])
        self.assertEqual(self.meta["source_sha256"], web.hashlib.sha256(source.encode("utf-8")).hexdigest())
        self.assertNotIn("sections_rewrite/11_rsi_limitations.tex", self.meta["source_files"])

    def test_every_active_label_has_an_html_target(self):
        source = web.flatten(ROOT / "main_rewrite.tex", ROOT, [])
        source += web.flatten(ROOT / "online_appendix.tex", ROOT, [])
        labels = set(re.findall(r"\\label\{([^}]+)\}", source))
        targets = re.findall(r'\bid="([^"]+)"', self.content)
        self.assertTrue(labels <= set(targets))
        self.assertEqual(len(targets), len(set(targets)))

    def test_complete_structural_inventory(self):
        source = web.flatten(ROOT / "main_rewrite.tex", ROOT, [])
        source += web.flatten(ROOT / "online_appendix.tex", ROOT, [])
        for kind in ("proposition", "corollary", "lemma", "definition", "assumption", "remark"):
            expected = len(re.findall(r"\\begin\{" + kind + r"\}", source))
            self.assertEqual(self.content.count('class="theorem ' + kind + '"'), expected)
        self.assertEqual(self.meta["counts"]["figures"], len(re.findall(r"\\begin\{figure\*?\}", source)))
        self.assertEqual(self.content.count("<figure "), self.meta["counts"]["figures"])
        self.assertEqual(self.content.count("<table "), self.meta["counts"]["tables"])
        self.assertEqual(self.content.count('class="csl-entry"'), self.meta["counts"]["bibliography_entries"])
        self.assertEqual(self.content.count('class="math display"'), self.meta["counts"]["display_math"])
        self.assertGreater(self.meta["validation"]["visible_text_tokens_verified"], 15000)

    def test_headings_keep_numbers_separate_from_titles(self):
        headings = self.meta["sections"]
        self.assertEqual(headings[0], {"id": "sec:rewrite-introduction", "title": "Introduction", "level": 1, "number": "1"})
        self.assertEqual(headings[1], {"id": "sec:rewrite-model", "title": "Model", "level": 1, "number": "2"})
        self.assertNotIn("sections_rewrite/02_literature.tex", self.meta["source_files"])
        self.assertNotIn('id="sec:rewrite-literature"', self.content)
        numerical_subsections = [h["number"] for h in headings
                                 if h["level"] == 2 and h["number"].startswith("S4.")]
        self.assertEqual(numerical_subsections, ["S4.1", "S4.2", "S4.3"])

    def test_previous_extensions_are_preserved_but_not_rendered(self):
        main = self.meta["source_files"]
        online = self.meta["supplement"]["source_files"]
        self.assertIn("sections_rewrite/17_discussion_and_extensions.tex", main)
        self.assertIn("sections_rewrite/appendix_multiple_intermediate_goods.tex", online)
        for old in ("supplement_uncapped_proofs", "05_uncapped_equilibria",
                    "appendix_uncapped_unit_proofs", "appendix_uncapped_complements_proofs",
                    "appendix_labor_heterogeneity", "appendix_extension_details"):
            with self.subTest(source=old):
                self.assertNotIn(f"sections_rewrite/{old}.tex", online)
        for label in ("sec:rewrite-uncapped", "prop:rewrite-uncapped",
                      "subsec:rewrite-labor-reallocation", "proof:rewrite-uncapped-unit-bgp",
                      "cor:rewrite-goods-output", "proof:rewrite-goods-output",
                      "prop:rewrite-heterogeneous-wages", "proof:rewrite-heterogeneous-wages"):
            self.assertNotIn(f'id="{label}"', self.content)
        self.assertNotIn("fig:rewrite-intermediate-frontier", self.content)
        self.assertNotIn("tab:rewrite-essential-bottleneck", self.content)

    def test_proofs_are_grouped_by_economic_problem(self):
        headings = {h["id"]: h for h in self.meta["sections"]}
        labels = ("app:rewrite-task-aggregation", "app:rewrite-developer-proofs",
                  "app:rewrite-bounded-proofs", "app:rewrite-competitive-proofs")
        positions = []
        for label, number in zip(labels, ("A", "S1.1", "S1.2", "S1.3")):
            self.assertEqual(headings[label]["number"], number)
            positions.append(self.content.index(f'id="{label}"'))
        self.assertEqual(positions, sorted(positions))
        self.assertEqual(headings["app:rewrite-intermediate-goods"]["number"], "S2")
        supplementary = self.content.index('id="additional-results"')
        self.assertNotIn('id="prop:rewrite-low-cap-complements"', self.content)
        self.assertNotIn("sections_rewrite/appendix_low_cap_complements.tex",
                         self.meta["supplement"]["source_files"])
        goods_proof = self.content.index('id="app:rewrite-intermediate-goods"')
        self.assertLess(positions[0], supplementary)
        self.assertLess(supplementary, positions[1])
        self.assertLess(positions[3], goods_proof)
        self.assertEqual(headings["app:rewrite-proofs"]["number"], "S1")
        self.assertNotIn('id="proof:rewrite-', self.content[:supplementary])
        self.assertIn("sections_rewrite/appendix_task_aggregation.tex", self.meta["source_files"])
        self.assertNotIn("sections_rewrite/supplement_bounded_results.tex",
                         self.meta["supplement"]["source_files"])
        for key in ("app:rewrite-additional-bounded-results",
                    "rem:rewrite-efficiency-nonattainment", "proof:rewrite-efficiency-nonattainment"):
            self.assertNotIn(f'id="{key}"', self.content)
            self.assertNotIn(f'href="#{key}"', self.content)
        self.assertNotIn("Remark S1 (Initial conditions and the efficiency bound)", self.content)
        self.assertEqual(self.content.count('id="eq:rewrite-cap-gap"'), 1)
        tasks, developer, bounded = positions[:3]
        self.assertIn('id="eq:rewrite-cap-gap"', self.content[developer:bounded])
        allocation = self.content.split('id="subsec:rewrite-task-aggregation"', 1)[1].split(
            'id="subsec:rewrite-final-production"', 1)[0]
        production = self.content.split('id="subsec:rewrite-final-production"', 1)[1].split(
            'id="subsec:rewrite-developer"', 1)[0]
        proof = self.content[tasks:supplementary]
        self.assertIn('href="#app:rewrite-task-aggregation">A</a>', allocation)
        self.assertIn('href="#ref-jonestonetti2026"', allocation)
        self.assertIn('href="#ref-jonesetal2026rsi"', allocation)
        self.assertIn('id="lem:rewrite-task-aggregation"', allocation)  # Legacy link.
        self.assertIn('id="prop:rewrite-task-aggregation"', allocation)
        self.assertIn("Proposition 1 (Task aggregation and substitution between labor and AI)", allocation)
        self.assertIn('id="prop:rewrite-human-tasks"', allocation)
        self.assertIn('id="prop:rewrite-all-tasks"', allocation)
        self.assertIn('id="eq:rewrite-ces"', allocation)
        tasks_figure = allocation.index('id="fig:tasks"')
        self.assertIn('href="#fig:tasks">1</a>', allocation[:tasks_figure])
        caption = allocation[tasks_figure:].split('</figure>', 1)[0]
        self.assertIn('Figure 1:', caption)
        self.assertIn('AI productivity and task allocation', caption)
        self.assertIn('href="#eq:rewrite-task-measure">(A3)</a>', caption)
        self.assertIn("automation in this case is asymptotic", allocation[tasks_figure:])
        self.assertIn("The aggregate elasticity of substitution is endogenous.", allocation)
        equation = allocation.index('id="eq:rewrite-task-elasticity"')
        self.assertLess(tasks_figure, equation)
        figure = allocation.index('id="fig:rewrite-task-elasticity"')
        self.assertLess(equation, figure)
        self.assertIn('Figure 2:', allocation[figure:].split('</figure>', 1)[0])
        self.assertIn('href="#fig:rewrite-task-elasticity">2</a>', allocation[figure:])
        for part in (allocation, production, proof):
            self.assertIn('href="#eq:rewrite-ces">(7)</a>', part)
        self.assertIn('href="#prop:rewrite-task-aggregation">1</a>', proof)
        self.assertIn('href="#eq:rewrite-task-elasticity">(8)</a>', proof)
        self.assertIn('id="lem:rewrite-limiting-return"', self.content[:tasks])
        bounded_proofs = self.content[bounded:positions[3]]
        self.assertIn('id="proof:rewrite-limiting-return"', bounded_proofs)
        self.assertIn('href="#lem:rewrite-limiting-return">1</a>', bounded_proofs)

    def test_adoption_proposition_and_proof_are_linked(self):
        start = self.content.index('id="subsec:rewrite-equilibrium-existence"')
        end = self.content.index('id="subsec:rewrite-substitution-wage-growth"', start)
        section = self.content[start:end]
        self.assertIn('id="prop:rewrite-adoption-wages"', section)
        self.assertIn("Proposition 3 (AI adoption and wages)", section)
        self.assertIn("In the long run, AI adoption raises wages and reduces", section)
        self.assertIn('href="#proof:rewrite-adoption-wages"', section)
        figure = section.split('id="fig:rewrite-frontier-regimes"', 1)[1].split('</figure>', 1)[0]
        self.assertIn('href="#eq:rewrite-adoption-threshold">(31)</a>', figure)
        self.assertIn('href="#eq:rewrite-critical-frontier">(33)</a>', figure)
        first = self.content.index('id="proof:rewrite-equilibrium-regimes"')
        second = self.content.index('id="proof:rewrite-wage-growth-maximizer"', first)
        proof = self.content[first:second]
        self.assertIn('id="proof:rewrite-adoption-wages"', proof)
        adoption = proof.split('id="proof:rewrite-adoption-wages"', 1)[1]
        self.assertIn('href="#prop:rewrite-adoption-wages">3</a>', adoption)
        self.assertIn("AI adoption with a labor bottleneck.", adoption)
        self.assertIn("AI-dominated growth.", adoption)
        self.assertIn('href="#eq:rewrite-no-adoption-limits">(34)</a>', adoption)
        self.assertIn('href="#eq:rewrite-substitutes-wage-growth">(37)</a>', adoption)
        self.assertIn('href="#cor:rewrite-monopoly-bottleneck">1</a>', self.content)
        self.assertIn('href="#cor:rewrite-competitive-monopoly-growth">2</a>', self.content)

    def test_competitive_section_exercises_and_appendix_are_present(self):
        headings = {item["id"]: item for item in self.meta["sections"]}
        for key, number in {
            "sec:rewrite-competition": "4",
            "sec:rewrite-quantitative": "5",
            "subsec:rewrite-rsi-dynamics": "5.2",
            "subsec:rewrite-sensitivity": "5.3",
            "subsec:rewrite-welfare": "5.4",
            "app:rewrite-grant-pairs": "S3",
            "app:rewrite-ces-sensitivity": "S4.3",
            "sec:rewrite-discussion": "6",
            "subsec:rewrite-monopoly-growth-reversal": "S5",
            "sec:rewrite-conclusion": "7",
        }.items():
            with self.subTest(key=key):
                self.assertEqual(headings[key]["number"], number)
        self.assertNotIn("app:rewrite-competitive-transition", headings)
        self.assertNotIn("subsec:rewrite-long-run-growth", headings)
        self.assertEqual(headings["subsec:rewrite-sensitivity"]["title"], "Sensitivity analysis")
        self.assertFalse(any(h["number"] == "5.6" for h in headings.values()))
        self.assertEqual(headings["app:rewrite-ces-sensitivity"]["title"],
                         "Sensitivity of long-run growth rates")
        figure_ids = {item["id"] for item in self.meta["figures"]}
        self.assertNotIn('id="tab:rewrite-first-decade"', self.content)
        self.assertNotIn("app:rewrite-rsi-paths", headings)
        self.assertNotIn("fig:rewrite-monopoly-growth-reversal-technology", figure_ids)
        self.assertNotIn('id="eq:rewrite-normalized-ces"', self.content)
        self.assertNotIn('href="#eq:rewrite-normalized-ces"', self.content)
        self.assertIn("fig:rewrite-monopoly-growth-reversal-growth", figure_ids)
        for key in ("fig:rewrite-growth-sensitivity", "fig:rewrite-ces-sensitivity"):
            self.assertNotIn(key, figure_ids)
        self.assertEqual({key for key in figure_ids if key.startswith("fig:rewrite-competitive-")},
                         {"fig:rewrite-competitive-thresholds"})
        self.assertEqual(self.content.count('class="theorem corollary"'), 2)

    def test_wage_growth_decomposition_in_remark(self):
        title = self.content.index("Wage growth decomposition")
        text = self.content[title:].split('<div class="proof">', 1)[0]
        self.assertIn('id="rem:rewrite-ai-marginal-product"', text)
        self.assertNotIn(r"\underbrace", text)
        for term in (r"\boxed{", r"\mathrm{d}\ln\frac{w}{A}",
                     r"\alpha\,\mathrm{d}\ln\frac{K}{AL}",
                     r"s_X\left(\frac{1}{\sigma(x)}-\alpha\right)\mathrm{d}\ln x",
                     r"\sigma(x)&lt;1/\alpha"):
            self.assertIn(term, text)

    def test_transition_and_welfare_figures_are_in_the_right_experiments(self):
        start = self.content.index('id="subsec:rewrite-rsi-dynamics"')
        self.assertNotIn('id="subsec:rewrite-competitive-transition"', self.content)
        self.assertNotIn('id="fig:rewrite-competitive-sigma15-levels"', self.content)
        welfare = self.content.index('id="subsec:rewrite-welfare"')
        discussion = self.content.index('id="sec:rewrite-discussion"')
        sensitivity = self.content.index('id="subsec:rewrite-sensitivity"')
        self.assertLess(start, sensitivity)
        self.assertLess(sensitivity, welfare)
        transition = self.content[start:sensitivity]
        self.assertNotIn("<h3", transition)
        self.assertIn('sections_rewrite/grant_transition_levels.tex', self.meta['source_files'])
        self.assertEqual(re.findall(r'<(?:figure|table) id="([^"]+)"', transition), [
            "tab:rewrite-grant-qualitative", "fig:rewrite-grant-late",
            "fig:rewrite-grant-delayed-growth",
        ])
        self.assertEqual(transition.count("<figure "), 2)
        self.assertEqual(transition.count("<table "), 1)
        self.assertNotIn("tab:rewrite-grant-decade", self.content)
        self.assertNotIn("fig:rewrite-grant-selected", transition)
        self.assertNotIn("gross investment", transition)
        self.assertNotIn("eight economies", transition)
        self.assertNotIn("first 24 months", transition.lower())
        levels = transition.index('id="tab:rewrite-grant-qualitative"')
        self.assertNotIn('id="tab:rewrite-transition-horizons"', transition)
        supplement = self.content.split('id="app:rewrite-grant-pairs"', 1)[1].split(
            'id="app:rewrite-numerical-details"', 1)[0]
        horizons = supplement.split('id="tab:rewrite-transition-horizons"', 1)[1]
        horizons = horizons.split("<figure ", 1)[0]
        self.assertIn("Table S3:", horizons)
        self.assertIn('href="#tab:rewrite-transition-horizons">S3</a>', supplement)
        setup = transition[:levels]
        for phrase in ("transition from perfect competition to monopoly", "firms never adopt AI",
                       "output per worker, real wages, and consumption per person",
                       "competitive balanced growth path", "the benchmark for each economy"):
            self.assertIn(phrase, setup)
        # The comparison follows both descriptions, without numbered subsubsections.
        first = transition.index('href="#fig:rewrite-grant-late">7</a>')
        second = transition.index('href="#fig:rewrite-grant-delayed-growth">8</a>')
        self.assertLess(levels, first)
        self.assertLess(first, second)
        overview = transition[levels:first]
        bottleneck = transition[first:second]
        ai_dominated = transition[second:]
        self.assertIn("Table 3:", overview)
        self.assertIn('href="#tab:rewrite-grant-qualitative">3</a>', overview)
        self.assertIn("the price competitive suppliers would charge", overview)
        self.assertIn("the growth threshold", overview)
        self.assertIn('href="#prop:rewrite-capped-active-labor"', bottleneck)
        self.assertIn('href="#prop:rewrite-capped-substitutes-existence"', ai_dominated)
        self.assertIn("peaks at the onset of AI adoption, precisely when wages fall most rapidly", bottleneck)
        self.assertIn("nine months", bottleneck)
        self.assertIn("less than two months", bottleneck)
        self.assertIn("1.4 years", bottleneck)
        self.assertIn("5.9 years", bottleneck)
        self.assertIn("38.8", overview)
        self.assertIn("26.5", overview)
        self.assertIn("38.6", bottleneck)
        self.assertIn("remains below its competitive path for almost six years", ai_dominated)
        self.assertIn("firms adopt AI later than their counterparts", ai_dominated)
        self.assertIn("the first unit saves less labor", ai_dominated)
        self.assertIn("2.7 years after the grant", ai_dominated)
        self.assertIn("within the first decade after the grant", ai_dominated)
        self.assertIn("Capital per worker catches up more than three years later", ai_dominated)
        self.assertNotIn("second peak", transition)
        self.assertNotIn("more than 400 years", transition)
        self.assertIn('href="#fig:rewrite-grant-late">7</a>', ai_dominated)
        self.assertIn("the initial decline in physical investment covers only part", ai_dominated)
        # Keep the two different clocks in the closing paragraph, after Figure 8.
        comparison = transition.rsplit("</figure>", 1)[1]
        paragraphs = re.findall(r"<p>(.*?)</p>", comparison, re.S)
        self.assertEqual(len(paragraphs), 2)
        last = paragraphs[-1]
        self.assertLess(last.index("first year after the grant"),
                        last.index("twelve months following AI adoption in each economy"))
        self.assertIn("greater when it is temporary", last)
        self.assertIn("which economy grows faster depends on research productivity", last)
        for block, suffix, n, elasticity in ((bottleneck, "late", 7, "0.90"),
                                             (ai_dominated, "delayed-growth", 8, "1.50")):
            caption = block.split(f'id="fig:rewrite-grant-{suffix}"', 1)[1].split("</figure>", 1)[0]
            self.assertIn(f"Figure {n}:", caption)
            self.assertIn(r"\sigma_\infty=" + elasticity, caption)
            for phrase in ("Open circles mark adoption", "dotted lines show the competitive benchmark",
                           "Rates are annual", "real interest rate", "percentage differences from competitive levels",
                           "horizontal scale is logarithmic"):
                self.assertIn(phrase, caption)
            self.assertIn("logarithmic vertical axis", caption)
            self.assertIn("Panel D plots the elasticity of substitution between labor and AI", caption)
            self.assertIn("Arrows indicate values above four", caption)
            self.assertIn("Shading denotes complementarity", caption)
            self.assertIn("inverse hyperbolic sine scale", caption)
            self.assertIn(r"\operatorname{asinh}(d)", caption)
            self.assertNotIn("Panel D shows the AI service price", caption)
        # The table notes should remain in the reader after their respective tables.
        for table in (overview, horizons):
            self.assertEqual(table.split("</table>", 1)[1].count("<p><em>Note.</em>"), 1)
        self.assertNotIn("unit cost", transition.lower())
        design = self.content.split('id="subsec:rewrite-rsi-activation"', 1)[1].split(
            'id="subsec:rewrite-rsi-dynamics"', 1)[0]
        self.assertIn('href="#eq:rewrite-critical-frontier">(33)</a>', design)
        self.assertIn('href="#eq:rewrite-adoption-threshold">(31)</a>', design)
        self.assertIn('href="#app:rewrite-algorithm">online appendix</a>', design)
        self.assertIn('href="#app:rewrite-grant-pairs">four additional economies</a>', design)
        self.assertIn("four economies", design)
        self.assertIn("The first is the limiting elasticity of substitution between labor and AI", design)
        self.assertIn("The second parameter is research productivity", design)
        # The grant and the reason for no research under competition are now stated in 5.1.
        for phrase in ("none invests in research", "perpetual exclusive rights",
                       "adoption thresholds", "the equilibrium path under continued competition"):
            self.assertIn(phrase, design)
        self.assertIn('href="#subsec:rewrite-final-production">2.4</a>', design)
        self.assertIn("Initial labor-augmenting technology", design)
        self.assertNotIn("Initial labor productivity", design)
        for value in ("1.255", "0.490", "0.856", "1.994"):
            self.assertIn(value, design)
        for value in ("4.37", "2.75", "1.96", "1.54"):
            self.assertIn(value, horizons)
        self.assertNotRegex(design + transition, r"\b[A-D]_[12]\b|pair [A-D]\b")

        def cells(row):
            raw = re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", row, re.S)
            return tuple(re.sub("<[^>]+>", "", c).strip().removeprefix(r"\(").removesuffix(r"\)")
                         for c in raw)

        params = design.split('id="tab:rewrite-rsi-parameters"', 1)[1].split("</table>", 1)[0]
        self.assertIn("Panel A. Parameters and initial stocks common to all economies", params)
        self.assertIn("Panel B. Parameters and initial capital by long-run regime under monopoly", params)
        rows = re.findall(r"<tr\b[^>]*>(.*?)</tr>", params, re.S)
        self.assertIn("0.428", params)
        for row, expected in zip(rows[-4:], (("Labor bottleneck", "AI-dominated growth"),
                                               ("0.90", "1.50"), ("1.5, 7.5", "1.5, 7.5"),
                                               ("4.587", "5.037")), strict=True):
            self.assertEqual(cells(row)[1:], expected)
        self.assertNotIn('id="tab:rewrite-first-decade"', transition)
        body = self.content.split('id="tab:rewrite-grant-complete-levels"', 1)[1].split("</table>", 1)[0]
        self.assertEqual(body.count("<tr"), 10)
        self.assertEqual([int(n) for n in re.findall(r'colspan="(\d+)"', body)], [3] * 4)
        # Table S2 preserves the four delayed-adoption paths alongside the four other cases.
        supplement = self.content.split('id="app:rewrite-grant-pairs"', 1)[1]
        table = supplement.split('id="tab:rewrite-grant-complete-levels"', 1)[1].split("</table>", 1)[0]
        headings = ("AI service price ratio", "Real wage (%)", "Output per worker (%)",
                    "Consumption per person (%)")
        positions = [table.index(label) for label in headings]
        self.assertEqual(positions, sorted(positions))
        for horizon in ("On impact", "Year 10", "Long run"):
            self.assertEqual(table.count(horizon), 4)
        more = [cells(row) for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", table, re.S)[2:]]
        self.assertEqual([r[0] for r in more[:4]], ["A_1", "A_2", "B_1", "B_2"])
        rows = [r[1:] for r in more[:4]]
        main_table = overview.split("</table>", 1)[0]
        self.assertEqual([int(n) for n in re.findall(r'colspan="(\d+)"', main_table)], [3] * 4)
        main_rows = [cells(row) for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", main_table, re.S)[2:]]
        self.assertEqual([r[:2] for r in main_rows], [("0.90", "1.5"), ("0.90", "7.5"),
                                                     ("1.50", "1.5"), ("1.50", "7.5")])
        # Table 3 records the month and price at adoption. S2 retains the price at the grant.
        self.assertIn("Months to adoption", main_table)
        self.assertIn("At adoption", main_table)
        self.assertEqual([len(row) for row in main_rows], [15] * 4)
        self.assertEqual([r[2:4] for r in main_rows],
                         [("9.0", "0.499"), ("1.7", "0.500"), ("29.5", "0.214"), ("4.4", "0.214")])
        self.assertEqual([r[4:] for r in main_rows], [r[1:] for r in rows])
        for row in rows:
            self.assertEqual(len(row), 12)
        for i in (0, 2):
            for col in (0, 2, 3, 5, 6, 8, 11):
                self.assertEqual(rows[i][col], rows[i + 1][col])
        self.assertEqual([row[0] for row in rows], ["—"]*4)
        self.assertEqual([row[2] for row in rows[::2]], ["0.025", "0.00047"])
        self.assertEqual([row[7] for row in rows], ["+10.0", "+19.1", "+5.6", "+40.1"])
        self.assertEqual([row[4] for row in rows[-2:]], ["-0.02", "+14.6"])
        self.assertEqual([row[5] for row in rows[:2]], ["+26.5", "+26.5"])
        self.assertEqual([row[9:11] for row in rows[-2:]], [("-0.6", "+1.7"), ("+3.1", "+22.6")])
        self.assertEqual(sum(row.count(r"\infty") for row in rows), 6)
        growth = horizons.split("</table>", 1)[0]
        rates = [cells(row) for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", growth, re.S)]
        self.assertEqual(rates[0][1:], ("First year", "First decade", "Long run"))
        self.assertEqual(rates[1][1:], ("0.90", "1.50") * 3)
        self.assertEqual(len(rates), 22)
        self.assertIn("Panel A. Low research productivity", rates[2][0])
        self.assertIn("Panel B. High research productivity", rates[12][0])
        low, high = rates[3:12], rates[13:22]
        self.assertEqual([r[0] for r in low], [r[0] for r in high])
        for slow, fast in zip(low, high, strict=True):
            self.assertEqual(len(slow), 7)
            self.assertEqual(slow[-2:], fast[-2:])
        self.assertIn("Marginal cost relative to", low[0][0])
        self.assertIn("price divided by marginal cost", low[1][0])
        self.assertEqual(low[1][2], "—")
        self.assertIn("AI service price relative to", low[2][0])
        self.assertEqual(low[2][2], "—")
        self.assertEqual(low[1][-2:], ("80.20", "1.49"))
        self.assertEqual(high[3][1:3], ("0.116", "0.129"))
        self.assertEqual(high[3][-1], r"\infty")
        self.assertIn(r"\sigma(x)", low[4][0])
        self.assertEqual(low[4][1:], ("12.85", "—", "1.43", "2.11", "0.95", "1.50"))
        self.assertEqual(high[4][1:], ("1.78", "2.75", "1.08", "1.52", "0.95", "1.50"))
        self.assertEqual(high[5][-2:], ("61.1", "0.0"))
        self.assertEqual(high[6][1:], ("6.93", "3.53", "2.75", "4.37", "1.00", "3.13"))
        self.assertEqual(high[7][1:], ("0.48", "-0.11", "1.82", "2.36", "1.00", "2.42"))
        self.assertEqual(high[8][1:], ("1.38", "1.17", "1.94", "2.73", "1.00", "3.13"))
        # Check price = unit cost times markup at each cell's printed precision.
        def bounds(value):
            half = 0.5 * 10 ** (-len(value.partition(".")[2]))
            return float(value) - half, float(value) + half

        for panel in (low, high):
            for column in range(1, 7):
                if panel[1][column] == "—":
                    self.assertEqual(panel[3][column], "0.000")
                    continue
                cost, markup, price = (bounds(r[column]) for r in panel[:3])
                self.assertLessEqual(cost[0] * markup[0], price[1])
                self.assertGreaterEqual(cost[1] * markup[1], price[0])
        for i, panel in enumerate((low, high)):
            self.assertEqual(panel[2][3:], (rows[i][1], rows[i+2][1], rows[i][2], rows[i+2][2]))
        self.assertEqual([row[0] for row in more[4:]], ["C_1", "C_2", "D_1", "D_2"])
        self.assertEqual([row[1] for row in more[4::2]], ["4.307", "2.183"])
        self.assertEqual([row[3] for row in more[4::2]], ["0.802", "0.015"])
        self.assertEqual([row[8] for row in more[4:]], ["-10.8", "-7.5", "-6.4", "+23.0"])
        self.assertEqual(table.count(r"\infty"), 12)
        notes = web.flatten(ROOT / "replication_experiments.tex", ROOT, [])
        for group in "abcd":
            self.assertNotIn(f'id="fig:rewrite-grant-paths-{group}"', supplement)
            self.assertIn(r"\label{fig:rewrite-grant-paths-" + group + "}", notes)
        self.assertIn("unbounded ratio of levels", supplement)
        self.assertNotIn("Experiment B", self.content[start:discussion])
        self.assertNotIn('id="app:rewrite-competitive-transition"', self.content)
        self.assertNotIn('href="#app:rewrite-competitive-transition"', self.content)
        self.assertNotIn('id="tab:rewrite-market-growth"', self.content)
        for name in ("appendix_competitive_transition", "grant_recovery"):
            source = f"sections_rewrite/{name}.tex"
            self.assertNotIn(source, self.meta["source_files"])
            self.assertNotIn(source, self.meta["supplement"]["source_files"])
        archived = (ROOT / "sections_rewrite/grant_recovery.tex").read_text(encoding="utf-8")
        self.assertIn(r"\label{tab:rewrite-market-growth}", archived)
        self.assertEqual(archived.count(r"\multicolumn{2}"), 2)
        self.assertEqual(len(re.findall(r"^\d\.\d\d & ", archived, re.M)), 8)
        for number in ("18.2", "87.3", "212.3"):
            self.assertIn(number, archived)
        self.assertNotIn("fig:rewrite-welfare-consumption", self.content)
        closing = self.content[welfare:discussion].split("<p>")[-1]
        for detail in ("prefers competition in the first case", "-2.40", "+2.07"):
            self.assertIn(detail, closing)
        self.assertIn('id="fig:rewrite-welfare-grid"', self.content[welfare:discussion])
        self.assertNotIn('id="fig:rewrite-growth-sensitivity"', self.content[start:discussion])
        self.assertNotIn("sections_rewrite/growth_sensitivity.tex", self.meta["source_files"])
        self.assertIn('href="#subsec:rewrite-rsi-dynamics"', self.content[discussion:])
        self.assertNotIn("sections_rewrite/grant_growth.tex", self.meta["source_files"])
        main = self.meta["source_files"]
        self.assertIn("sections_rewrite/numerical_simulations.tex", main)
        for name in ("08_rsi_design", "12_rsi_high_productivity", "13_rsi_low_productivity",
                     "14_competitive_to_monopoly", "16_welfare"):
            self.assertNotIn(f"sections_rewrite/{name}.tex", main)
        notes = web.flatten(ROOT / "replication_experiments.tex", ROOT, [])
        old = notes.split(r"\label{app:rewrite-rsi-paths}", 1)[1]
        self.assertIn(r"\label{tab:rewrite-first-decade}", old)
        for suffix in ("complements", "comparison"):
            self.assertIn(r"\label{fig:rewrite-rsi-growth-" + suffix + "}", old)
        for number in ("13.89", "56", "44", "4.97", "2.74", "6.74", "1.61", "4.42"):
            self.assertIn(number, old)
        for regime in ("half", "research"):
            for variable in ("accumulation", "prices", "distribution"):
                key = r"\label{fig:rewrite-rsi-" + regime + "-" + variable + "}"
                self.assertEqual(old.count(key), 1)
        self.assertIn(r"\label{fig:rewrite-monopoly-growth-reversal-technology}", notes)
        self.assertTrue((ROOT / "replication/experiments.pdf").read_bytes().startswith(b"%PDF-"))

    def test_elasticity_is_discussed_with_the_transition_figures_and_table(self):
        body = self.content.split('id="subsec:rewrite-rsi-dynamics"', 1)[1].split(
            'id="subsec:rewrite-sensitivity"', 1)[0]
        self.assertNotIn('id="subsec:rewrite-elasticity-transition"', self.content)
        self.assertNotIn('id="fig:rewrite-elasticity-paths"', self.content)
        discussion = body.rsplit("</figure>", 1)[1]
        for target, number in (("fig:rewrite-grant-late", "7"),
                               ("fig:rewrite-grant-delayed-growth", "8")):
            self.assertIn(f'href="#{target}">{number}</a>', discussion)
        for phrase in ("still substitutes in all four economies", "eventually become complements",
                       "only in the two economies where some tasks require human labor"):
            self.assertIn(phrase, discussion)
        appendix = self.content.split('id="tab:rewrite-transition-horizons"', 1)[1].split("<figure ", 1)[0]
        self.assertIn("The long-run elasticity equals", appendix)

    def test_sensitivity_reports_growth_in_output_per_worker_and_wages(self):
        body = self.content.split('id="subsec:rewrite-sensitivity"', 1)[1].split(
            'id="subsec:rewrite-welfare"', 1)[0]
        self.assertEqual(body.count("<table "), 2)
        self.assertEqual(body.count("<figure "), 1)
        self.assertIn('href="#app:rewrite-ces-sensitivity">online appendix</a>', body)
        self.assertIn('href="#fig:rewrite-bound-paths">9</a>', body)
        self.assertIn('href="#tab:rewrite-growth-sensitivity">4</a>', body)
        self.assertIn('href="#tab:rewrite-elasticity-sensitivity">5</a>', body)
        self.assertIn('href="#tab:rewrite-transition-horizons">Table S3 in the online appendix</a>', body)
        self.assertIn('0.263', body)
        self.assertLess(body.index('id="tab:rewrite-growth-sensitivity"'), body.index('id="fig:rewrite-bound-paths"'))
        self.assertLess(body.index('id="fig:rewrite-bound-paths"'), body.index('id="tab:rewrite-elasticity-sensitivity"'))
        for key, pairs in (("growth", 2), ("elasticity", 3)):
            table = body.split(f'id="tab:rewrite-{key}-sensitivity"', 1)[1].split("</table>", 1)[0]
            self.assertEqual(table.count("g_{Y/N}"), pairs)
            self.assertEqual(table.count("g_w"), pairs)
        for detail in ("0.88", "0.92", "1.48", "1.52", "8.39", "5.86"):
            self.assertIn(detail, table)

    def test_welfare_comparison_is_in_the_reader(self):
        headings = {item["id"]: item for item in self.meta["sections"]}
        self.assertEqual(headings["subsec:rewrite-welfare"]["number"], "5.4")
        self.assertEqual(headings["app:rewrite-welfare-numerics"]["number"], "S4.2")
        for label in ("eq:rewrite-welfare-equivalent", "tab:rewrite-grant-complete-levels",
                      "app:rewrite-welfare-numerics"):
            self.assertIn(f'id="{label}"', self.content)
        self.assertEqual(headings["subsec:rewrite-welfare"]["title"], "Welfare comparison")
        welfare = self.content.split('id="subsec:rewrite-welfare"', 1)[1].split(
            'id="sec:rewrite-discussion"', 1)[0]
        opening = welfare.split("</p>", 1)[0]
        for detail in ("creates a market for AI services", "household strictly prefers monopoly to continued competition",
                       "whenever a monopoly equilibrium exists",
                       "quantify these welfare gains", "firms already use AI", "consumption gains from research"):
            self.assertIn(detail, opening)
        self.assertIn('href="#subsec:rewrite-rsi-dynamics">5.2</a>', opening)
        self.assertIn('href="#prop:rewrite-delayed-adoption">7</a>', opening)
        self.assertNotIn("B_1", opening)
        self.assertNotIn("18 years", opening)
        self.assertIn('href="#app:rewrite-welfare-numerics">consumption-equivalent variation</a> (CEV)', welfare)
        self.assertNotIn('id="tab:rewrite-welfare"', self.content)
        self.assertNotIn("sections_rewrite/grant_consumption_welfare.tex", self.meta["source_files"])
        self.assertNotIn("<table ", welfare)
        self.assertIn('href="#fig:rewrite-welfare-grid">10</a>', welfare)
        self.assertIn('href="#subsec:rewrite-rsi-dynamics">5.2</a>', welfare)
        self.assertIn(r"\tag{47}", welfare)
        self.assertNotIn("subsec:rewrite-market-structure-complements", headings)
        self.assertEqual(headings["subsec:rewrite-competition-policy"]["number"], "4.3")
        self.assertEqual(headings["app:rewrite-competitive-proofs"]["number"], "S1.3")
        competitive_proofs = self.content.split('id="app:rewrite-competitive-proofs"', 1)[1].split(
            'id="app:rewrite-intermediate-goods"', 1)[0]
        policy = self.content.split('id="subsec:rewrite-competition-policy"', 1)[1].split(
            'id="sec:rewrite-quantitative"', 1)[0]
        self.assertIn('id="prop:rewrite-complements-welfare"', policy)
        self.assertIn('href="#proof:rewrite-complements-welfare"', policy)
        self.assertIn('href="#proof:rewrite-complements-welfare">online appendix</a>', policy)
        self.assertNotIn('id="prop:rewrite-complements-welfare"', competitive_proofs)
        self.assertIn('id="proof:rewrite-complements-welfare"', competitive_proofs)
        for kind in ("prop", "proof"):
            self.assertEqual(self.content.count(f'id="{kind}:rewrite-complements-welfare"'), 1)
            self.assertNotIn(f"{kind}:rewrite-relative-welfare", self.content)
        results = welfare.split('id="eq:rewrite-welfare-equivalent"', 1)[1].split(
            'id="fig:rewrite-welfare-grid"', 1)[0]
        self.assertNotIn('href="#app:rewrite-welfare-numerics"', results)
        self.assertNotIn("#tab:rewrite-market-growth", results)
        self.assertNotIn("18 years", results)
        for detail in (r"\sigma=1.10", "65.8", "year 49", "-2.9", "+11.3"):
            self.assertNotIn(detail, results)
        self.assertRegex(results, r'</p>\s*<p>Figure\s+<a href="#fig:rewrite-welfare-grid">10</a>')
        for detail in ("initial AI efficiency", "limiting elasticity of substitution",
                       "both below and above the competitive adoption threshold",
                       "recompute the initial competitive balanced growth path",
                       "from the same stocks", "circles mark the four economies"):
            self.assertIn(detail, results)
        figure, interpretation = welfare.split('id="fig:rewrite-welfare-grid"', 1)[1].split("</figure>", 1)
        for detail in ("Figure 10:", "prefers monopoly below the solid curve",
                       "competition above it", "already use AI above the dashed curve",
                       "25 values", "29 values", "vertical axis is logarithmic"):
            self.assertIn(detail, figure)
        self.assertEqual(welfare.count("<figure "), 1)
        self.assertNotIn("fig:rewrite-grant-consumption-interest", self.content)
        self.assertNotIn("fig-rewrite-grant-consumption-interest.svg", self.content)
        for detail in ("B_0=100", "9.83", "9.4 years", "20.8 years", "approximately 45 years", "-1.82"):
            self.assertNotIn(detail, interpretation)
        gains, regions, slope, timing = re.findall(r"<p>(.*?)</p>", interpretation, re.S)
        self.assertIn('href="#fig:rewrite-grant-delayed-growth">8</a>', gains)
        for detail in ("welfare gains", "labor remains a bottleneck", "permanent acceleration",
                       "same in both economies"):
            self.assertIn(detail, gains)
        self.assertIn('href="#prop:rewrite-complements-welfare">8</a>', regions)
        for detail in ("below the dashed curve", "Between the two curves", "Above the solid curve",
                       "some tasks require human labor", "AI can perform every task"):
            self.assertIn(detail, regions)
        for detail in ("wider the range", "4.31", "2.18", "more elastic",
                       "reassign more tasks", "13.61", "prefers competition"):
            self.assertIn(detail, slope)
        for detail in ("indifference curve upward", "initial markup unchanged", "10.33",
                       "72 years", "six and a half years", "4.2", "0.2", "-2.40", "+2.07"):
            self.assertIn(detail, timing)
        archived = (ROOT / "sections_rewrite/numerical_simulations.tex").read_text(encoding="utf-8")
        example = archived.split("% Figure 10 and the B0=100 example, retained for review.", 1)[1].split(
            "% End of the Figure 10 example.", 1)[0].strip()
        self.assertTrue(all(line.startswith("%") for line in example.splitlines()))
        for detail in ("consumption_and_interest.pdf", "B_0=100", "9.83", "9.4 years",
                       "20.8 years", "approximately 45 years", "-1.82", "3.13"):
            self.assertIn(detail, example)
        self.assertNotIn("seven elasticities and five levels", welfare)
        grant_table = self.content.split('id="tab:rewrite-grant-all-design"', 1)[1].split("</table>", 1)[0]
        self.assertNotIn("130.35", grant_table)
        self.assertRegex(grant_table, r"(?s)D_2(?:(?!</tr>).)*\+130\.13")
        bound = self.content.split('id="app:rewrite-welfare-numerics"', 1)[1].split(
            'id="app:rewrite-ces-sensitivity"', 1)[0]
        notes = web.flatten(ROOT / "replication_experiments.tex", ROOT, [])
        example = notes.split(r"\label{app:extra-welfare-bound}", 1)[1].split(r"\label{app:extra-sensitivity}", 1)[0]
        self.assertNotIn("Welfare bound under complementarity", bound)
        for number in ("13.61", "0.65", "73.6", "26.4"):
            self.assertIn(number, example)
            if number != "13.61":
                self.assertNotIn(number, welfare)
        self.assertIn("1,450 transitions", bound)
        self.assertIn("46 points on the indifference curves", bound)
        conclusion = self.content.split('id="sec:rewrite-conclusion"', 1)[1].split(
            'id="app:rewrite-task-aggregation"', 1)[0]
        self.assertIn("monopoly pricing restricts its use immediately", conclusion)
        self.assertIn("the benefits of research may take years to materialize", conclusion)
        self.assertIn("the household prefers competition, however productive AI research may be", conclusion)
        self.assertIn('href="#ref-buenodemesquitaetal2026"', conclusion)
        self.assertIn('href="#ref-gan2026"', conclusion)
        supplement = self.content.index('id="subsec:rewrite-monopoly-growth-reversal"')
        end = len(self.content)
        for number in ("60.7", "65.0"):
            self.assertIn(number, self.content[supplement:end])
            self.assertNotIn(number, self.content.split('id="subsec:rewrite-welfare"')[1]
                             .split('id="sec:rewrite-discussion"')[0])

    def test_grant_welfare_map_and_cev_checks(self):
        folder = ROOT / "numerical_rewrite" / "welfare_initial_efficiency"

        def rows(filename):
            with (folder / filename).open(encoding="utf-8", newline="") as handle:
                return list(csv.DictReader(handle))

        grid = rows("CEV.csv")
        self.assertEqual(len(grid), 1450)
        cev = {}
        for row in grid:
            key = tuple(float(row[k]) for k in ("chi", "sigma_inf", "B0"))
            self.assertNotIn(key, cev)
            cev[key] = float(row["CEV_percent"])
            self.assertLess(abs(cev[key] - float(row["check_Euler_CEV_percent"])), 2e-5)
            if not int(row["used_before_grant"]):
                self.assertGreater(cev[key], 0)
        self.assertEqual({r[0] for r in cev}, {1.5, 7.5})
        for chi in (1.5, 7.5):
            self.assertEqual(len({s for c, s, b in cev if c == chi}), 25)
            self.assertEqual(len({b for c, s, b in cev if c == chi}), 29)
        initial = min(b for c, s, b in cev)
        prior = min((b for c, s, b in cev), key=lambda b: abs(b - 13.61))
        for stock, targets in [(initial, (11.60, 20.35, 14.57, 136.77)),
                               (prior, (-2.40, 2.07, 11.83, 130.13))]:
            self.assertEqual(tuple(round(cev[ch, s, stock], 2)
                                   for s in (0.9, 1.5) for ch in (1.5, 7.5)), targets)
        self.assertEqual(round(cev[1.5, 1.5, 100], 2), -1.82)
        roots = rows("indifference.csv")
        self.assertEqual(len(roots), 46)
        for row in roots:
            self.assertGreater(float(row["B0_indifference"]), float(row["B_adoption"]))
        refined = rows("horizon_check.csv")
        self.assertEqual(len(refined), 126)
        for row in refined:
            self.assertLess(abs(float(row["CEV_pct_1440"]) - float(row["CEV_pct_2880"])), 3e-5)

    def test_uncited_sensitivity_exercises_are_in_supplementary_material(self):
        appendix = self.content.split('id="app:rewrite-ces-sensitivity"', 1)[1].split(
            'id="subsec:rewrite-monopoly-growth-reversal"', 1)[0]
        material = web.flatten(ROOT / "replication_experiments.tex", ROOT, [])
        extra = material.split(r"\label{app:extra-sensitivity}", 1)[1].split(r"\label{app:extra-grant-paths}", 1)[0]
        for key in ("subsec:rewrite-long-run-growth", "subsec:rewrite-interpreting-simulations",
                    "fig:rewrite-growth-sensitivity", "fig:rewrite-ces-sensitivity", "tab:rewrite-matched-growth"):
            self.assertNotIn(f'id="{key}"', appendix)
            self.assertEqual(extra.count(r"\label{" + key + "}"), 1)
        self.assertLess(extra.index(r"\label{fig:rewrite-growth-sensitivity}"),
                        extra.index(r"\label{fig:rewrite-ces-sensitivity}"))
        self.assertEqual(extra.count(r"\begin{figure}"), 2)
        for key in ("growth-horizons", "bound-sensitivity"):
            self.assertIn(f'id="tab:rewrite-{key}"', appendix)
        for detail in ("7.41137", "1.49898", "48.65", "17 months", "7.73",
                       "factor prices are identical across elasticities", "klumpmcadamwillman2012"):
            self.assertIn(detail, extra)
        self.assertIn('href="#subsec:rewrite-sensitivity">5.3</a>', appendix)
        for detail in ("first-decade growth", "4.22", "4.53", "1.48", "1.52", "8.39"):
            self.assertIn(detail, appendix)
        self.assertNotIn("The reference bundle need not be an equilibrium", extra)
        self.assertIn(r"REPLICATION.md\#ces-normalization", extra)
        guide = (ROOT / "REPLICATION.md").read_text(encoding="utf-8")
        normalization = guide.split("### CES normalization", 1)[1].split("\n### ", 1)[0]
        for detail in ("1.4887", "1.5284", "7.73%", "8.39%"):
            self.assertIn(detail, normalization)
            if detail in ("1.4887", "1.5284"):
                self.assertNotIn(detail, appendix)

    def test_delayed_adoption_and_welfare_proofs_in_online_appendix(self):
        policy = self.content.split('id="subsec:rewrite-competition-policy"', 1)[1].split(
            'id="sec:rewrite-quantitative"', 1)[0]
        proofs = self.content.split('id="app:rewrite-competitive-proofs"', 1)[1].split(
            'id="app:rewrite-intermediate-goods"', 1)[0]
        self.assertNotIn("sections_rewrite/appendix_delayed_adoption.tex", self.meta["source_files"])
        self.assertIn("sections_rewrite/appendix_delayed_adoption.tex", self.meta["supplement"]["source_files"])
        self.assertLess(policy.index('id="prop:rewrite-delayed-adoption"'),
                        policy.index('id="prop:rewrite-complements-welfare"'))
        before, after = proofs.rsplit('<div class="proof">', 1)
        self.assertIn('id="proof:rewrite-complements-welfare"', after)
        self.assertEqual(self.content.count('id="prop:rewrite-delayed-adoption"'), 1)
        self.assertEqual(self.content.count('id="proof:rewrite-delayed-adoption"'), 1)
        self.assertIn('href="#proof:rewrite-delayed-adoption"', policy)
        self.assertIn('href="#prop:rewrite-delayed-adoption">7</a>', before)
        self.assertIn('id="proof:rewrite-delayed-adoption"', before)
        statement = html.unescape(policy.split('id="prop:rewrite-delayed-adoption"', 1)[1].split(
            '</div>', 1)[0])
        self.assertIn(r"0<B_0<\mathcal B^{\mathrm{ad}}<\overline B<\infty", statement)
        self.assertIn("Whenever a monopoly equilibrium exists", statement)
        self.assertIn("strictly prefers monopoly to continued competition", statement)
        self.assertNotIn(r"\chi", statement)
        proof = before.split('id="proof:rewrite-delayed-adoption"', 1)[1].split('</div>', 1)[0]
        self.assertEqual(re.findall(r"Step (\d+)\.", proof), ["1", "2"])
        self.assertIn("Research before the first sale.", proof)
        self.assertIn("Household welfare.", proof)
        self.assertNotIn("eq:rewrite-delay-", self.content)
        self.assertIn('href="#prop:rewrite-complements-welfare">8</a>', after)

    def test_competitive_pricing_and_research_incentives(self):
        competition = self.content.split('id="subsec:rewrite-competitive-equilibrium"', 1)[1].split(
            'id="subsec:rewrite-monopoly-threshold"', 1)[0]
        self.assertIn("imitation is instantaneous and costless", competition)
        self.assertIn("without compensating the developer", competition)
        self.assertIn("leaving the innovator unable to recover its research expenditure", competition)
        self.assertIn(r"M=0,\qquad B=B_0,\qquad p_X=1/B_0,\qquad \Pi=0", competition)
        remainder = self.content.split('id="subsec:rewrite-monopoly-threshold"', 1)[1].split(
            'id="sec:rewrite-quantitative"', 1)[0]
        comparison, policy = remainder.split('id="subsec:rewrite-competition-policy"', 1)
        self.assertIn("Long-run price under monopoly", comparison)
        self.assertIn("Price under competition", comparison)
        self.assertIn("Welfare and research incentives", policy)
        closing = policy.split('id="prop:rewrite-complements-welfare"', 1)[1]
        opening = self.content.split('id="sec:rewrite-quantitative"', 1)[1].split(
            'id="subsec:rewrite-rsi-activation"', 1)[0]
        self.assertEqual(opening.count("<p>"), 2)
        for section, number in (("rsi-activation", "5.1"), ("rsi-dynamics", "5.2"),
                                ("sensitivity", "5.3"), ("welfare", "5.4")):
            self.assertIn(f'href="#subsec:rewrite-{section}">{number}</a>', opening)
        for phrase in ("four economies in which firms would never adopt AI under continued competition",
                       "Each economy starts on a competitive balanced growth path",
                       "unexpectedly receives perpetual monopoly rights",
                       "Research begins immediately",
                       "the value of the labor it saves",
                       "under continued competition from the date of the grant",
                       "the adjustments that precede adoption",
                       "describes the experiment and the choice of parameters",
                       "the paths of output per worker, wages, and consumption",
                       "the sensitivity of productivity and wage growth",
                       "evaluates household welfare",
                       "firms already use AI when the monopoly is granted"):
            self.assertIn(phrase, opening)
        design = self.content.split('id="subsec:rewrite-rsi-activation"', 1)[1].split(
            'id="subsec:rewrite-rsi-dynamics"', 1)[0]
        self.assertRegex(design, r'href="https://github\.com/oliverpardo1979/ai-growth-and-labor/archive/[a-f0-9]{40}\.zip"[^>]*>replication package</a>')
        self.assertIn("contains the code and data for the simulations", design)
        transition = self.content.split('id="subsec:rewrite-rsi-dynamics"', 1)[1].split(
            'id="subsec:rewrite-sensitivity"', 1)[0]
        self.assertIn("Without the grant, firms never adopt AI", transition)
        self.assertIn("immediately after the grant, firms purchase no AI services", transition)
        self.assertIn("Ten years after the grant, firms in all four economies buy AI services", transition)
        self.assertIn('href="#prop:rewrite-delayed-adoption">7</a>', closing)
        self.assertIn('href="#prop:rewrite-complements-welfare">8</a>', closing)
        self.assertLess(closing.index('href="#ref-kydlandprescott1977"'),
                        closing.index('href="#ref-kremer1998"'))

    def test_multiple_intermediate_goods_and_their_growth_threshold(self):
        headings = {item["id"]: item for item in self.meta["sections"]}
        for key, number, title in (
            ("subsec:rewrite-task-aggregation", "2.3", "Task allocation and aggregation"),
            ("subsec:rewrite-final-production", "2.4", "Final-good production"),
            ("subsec:rewrite-developer", "2.5", "The AI developer"),
            ("subsec:rewrite-equilibrium", "2.6", "Equilibrium"),
            ("sec:rewrite-regimes", "3", "Equilibrium characterization"),
            ("sec:rewrite-discussion", "6", "Extensions"),
            ("subsec:rewrite-goods-growth", "6.1", "Multiple intermediate goods"),
            ("subsec:rewrite-labor-mobility", "6.2", "Labor mobility frictions"),
            ("subsec:rewrite-wage-transition", "6.3", "Wages during the transition"),
            ("subsec:rewrite-productivity-floor", "6.4", "AI productivity and long-run wages"),
            ("app:rewrite-productivity-floor", "S6", "AI productivity and long-run wages"),
            ("app:rewrite-wage-verification", "S2.3", "Research optimality during the wage transition"),
            ("app:rewrite-mobile-labor", "S2.1", "Aggregate growth with mobile labor"),
            ("app:rewrite-fixed-labor", "S2.2", "Wage growth with immobile labor"),
            ("app:rewrite-intermediate-goods", "S2", "Multiple intermediate goods"),
        ):
            with self.subTest(key=key):
                self.assertEqual(headings[key]["number"], number)
                self.assertEqual(headings[key]["title"], title)
        self.assertEqual({h["number"] for h in headings.values()
                          if h["number"].startswith(("6.", "S2."))}, {"6.1", "6.2", "6.3", "6.4", "S2.1", "S2.2", "S2.3"})
        goods = self.content.split('id="sec:rewrite-discussion"', 1)[1].split(
            'id="subsec:rewrite-productivity-floor"', 1)[0]
        self.assertEqual(goods.count('class="theorem proposition"'), 2)
        wages = html.unescape(goods.split('id="subsec:rewrite-labor-mobility"', 1)[1])
        for phrase in ('Proposition 10 (Wage growth across activities)',
                       'id="eq:rewrite-sectoral-wages"', r'\tag{50}',
                       r'g_{w_C}\to\gamma+', r'g_{w_S}\to\gamma+',
                       r'1+(1-\alpha)(\varepsilon-1)', r'\sigma_{\infty,S}-1',
                       'href="#proof:rewrite-sectoral-wage-growth">online appendix</a>'):
            self.assertIn(phrase, wages)
        self.assertNotIn('class="theorem corollary"', goods)
        self.assertIn("Proposition 9 (Labor bottlenecks and aggregate growth)", goods)
        for key, number in (("ces", 7), ("output", 9), ("critical-frontier", 33),
                            ("goods-growth-test", 49)):
            self.assertIn(f'href="#eq:rewrite-{key}">({number})</a>', goods)
        for key, number in (("intermediate-aggregator", 48), ("goods-growth-test", 49)):
            self.assertIn(f'id="eq:rewrite-{key}"', goods)
            self.assertIn(r"\tag{" + str(number) + "}", goods)
        cases = html.unescape(goods).split("<ol>", 1)[1].split("</ol>", 1)[0].split("<li>")[1:]
        self.assertEqual(len(cases), 2)
        self.assertIn('id="prop:rewrite-bounded-bottleneck"', cases[0])
        self.assertIn(r"\varepsilon\leq1", cases[0])
        self.assertIn(r"\varepsilon<1", cases[0])
        self.assertIn("even without an upper bound on AI efficiency", cases[0])
        for text in ('id="prop:rewrite-goods-ai"', r"\varepsilon>1", r"g_{Y/N}\to g>\gamma",
                     "if and only if", r"\sum_{j=1}^J\lambda_j",
                     r"\frac{\overline B}{\mathcal B_j}", r"^{(1-\alpha)(\varepsilon-1)}>1",
                     "nonempty open set of initial conditions", r"\sigma_{\infty,j}<1"):
            self.assertIn(text, cases[1])
        self.assertIn(r"\mathcal B_s\,\lambda_s^{-1/[(1-\alpha)(\varepsilon-1)]}",
                      html.unescape(goods))
        self.assertIn('href="#proof:rewrite-essential-good">online appendix</a>', goods)
        for old in ("17_discussion.tex", "07_labor_heterogeneity.tex", "intermediate_growth_frontier.tex"):
            self.assertNotIn("sections_rewrite/" + old, self.meta["source_files"])

    def test_wage_transition_and_verification(self):
        section = self.content.split('id="subsec:rewrite-wage-transition"', 1)[1].split(
            'id="subsec:rewrite-productivity-floor"', 1)[0]
        for detail in ('id="fig:rewrite-wage-transition"', 'Figure 11:',
                       'href="#app:rewrite-wage-verification"', '4.9', '13.7'):
            self.assertIn(detail, section)
        app = self.content.split('id="app:rewrite-wage-verification"', 1)[1].split(
            'id="app:rewrite-grant-pairs"', 1)[0]
        self.assertIn('replication/immobile_labor', app)
        self.assertIn('href="#subsec:rewrite-wage-transition"', app)

    def test_productivity_floor_and_online_proof(self):
        intro = self.content.split('id="sec:rewrite-introduction"', 1)[1].split(
            'id="sec:rewrite-model"', 1)[0]
        self.assertIn('href="#subsec:rewrite-productivity-floor">6.4</a>', intro)
        self.assertIn("still leave workers earning less than they would without AI", intro)
        section = self.content.split('id="subsec:rewrite-productivity-floor"', 1)[1].split(
            'id="sec:rewrite-conclusion"', 1)[0]
        for detail in ("Proposition 11 (Growth and wages under bounded comparative advantage)",
                       'id="prop:rewrite-productivity-floor"', 'id="eq:rewrite-floor-threshold"',
                       r"\tag{51}", 'href="#proof:rewrite-productivity-floor">Section\xa0S6 of the online appendix</a>'):
            self.assertIn(detail, section)
        self.assertIn("Suppose that both equilibria exist.", section)
        self.assertIn("lowers the long-run wage per unit of effective labor", section)
        self.assertIn('href="#subsec:rewrite-rsi-dynamics">5.2</a>', section)
        self.assertNotIn("6.4.1", section)
        self.assertNotIn(r"\frac{w_t^M}{w_t^C}", section)
        self.assertNotIn(r"\frac{w_t^m}{w_t^0}", section)
        proof = self.content.split('id="app:rewrite-productivity-floor"', 1)[1]
        self.assertIn('href="#prop:rewrite-productivity-floor">11</a>', proof)
        self.assertIn('href="#eq:rewrite-floor-threshold">(51)</a>', proof)
        self.assertIn(r"\frac{w_t^M}{w_t^C}", proof)
        self.assertIn(r"\frac{m^*}{m}", proof)
        self.assertNotIn(r"\frac{w_t^m}{w_t^0}", proof)

    def test_global_research_lemma_and_both_applications(self):
        lemma = "lem:rewrite-global-research"
        self.assertEqual(self.content.count(f'id="{lemma}"'), 1)
        wage_check = self.content.split('id="app:rewrite-wage-verification"', 1)[1].split(
            'id="app:rewrite-grant-pairs"', 1)[0]
        self.assertIn(f'href="#{lemma}">S3</a>', wage_check)
        self.assertIn("replication/immobile_labor", wage_check)
        notes = web.flatten(ROOT / "replication_experiments.tex", ROOT, [])
        check = notes.split(r"\label{app:extra-delayed-research}", 1)[1].split(
            r"\label{app:extra-welfare-bound}", 1)[0]
        self.assertIn(r"\ref{oa-" + lemma + "}", check)
        self.assertIn("replication/research_optimality", check)
        self.assertNotIn('id="app:extra-delayed-research"', self.content)

    def test_each_online_appendix_unit_supports_a_paper_link(self):
        main = web.flatten(ROOT / "main_rewrite.tex", ROOT, [])
        targets = {key for key, _, _ in web.APPENDIX_LINK.findall(main)}
        online = web.flatten(ROOT / "online_appendix.tex", ROOT, [])
        units = re.split(r"\\(?:sub)?section\{", online)[1:]
        self.assertTrue(units)
        for section in units:
            # Section headings with subsections and the bibliography are not standalone material.
            if not re.search(r"\\begin\{(?:proof|table|figure)\}|\\label\{app:rewrite-(?:algorithm|welfare-numerics|wage-verification)\}", section):
                continue
            self.assertTrue(targets.intersection(re.findall(r"\\label\{([^}]+)\}", section)), section[:80])

    def test_propositions_nine_and_ten_in_section_s2(self):
        proof = self.content.split('id="app:rewrite-intermediate-goods"', 1)[1].split(
            'id="app:rewrite-grant-pairs"', 1)[0]
        self.assertEqual(proof.count('class="proof"'), 2)
        self.assertIn('id="proof:rewrite-essential-good"', proof)
        self.assertIn('id="proof:rewrite-sectoral-wage-growth"', proof)
        self.assertIn('href="#prop:rewrite-sectoral-wage-growth">10</a>', proof)
        for key, number in (("prop:rewrite-essential-good", "9"),
                            ("prop:rewrite-bounded-bottleneck", "9(i)"),
                            ("prop:rewrite-capped-substitutes-existence", "2(iii)"),
                            ("eq:rewrite-goods-growth-test", "(49)"),
                            ("eq:rewrite-equilibrium-dynamics", "(28)"),
                            ("prop:rewrite-task-aggregation", "1"),
                            ("prop:rewrite-human-tasks", "1(i)"),
                            ("lem:rewrite-developer-verification", "S2")):
            self.assertIn(f'href="#{key}">{number}</a>', proof)
        mobile, fixed = proof.split('id="proof:rewrite-sectoral-wage-growth"', 1)
        self.assertEqual(re.findall(r"<em>Step (\d+)\.", mobile), list("123456"))
        self.assertEqual(re.findall(r"<em>Step (\d+)\.", fixed), list("1234"))
        self.assertIn("Existence near the limit", fixed)
        self.assertNotIn('id="proof:rewrite-essential-good"', self.content.split(
            'id="additional-results"', 1)[0])

    def test_shifted_technology_and_research_verification_survive_conversion(self):
        proof = html.unescape(self.content.split('id="proof:rewrite-essential-good"', 1)[1]
                              .split('id="app:rewrite-grant-pairs"', 1)[0])
        for fragment in (r"X_j+\xi_j H_j", r"V_j=X_j+\xi_jH_j",
                         r"V_j\geq\xi_jH_j", r"(z^{-1}-\xi_j)^{1-s_j}",
                         r"\limsup_{T\to\infty}", r"\lambda_j b_j^\theta",
                         r"\theta=(1-\alpha)(\varepsilon-1)",
                         r"\mathcal R_J(b)", r"\varphi=\nu/(1+\nu)",
                         r"-G_*r_*/v<0", r"X_t^*(b)=K_ta(h_t,b)",
                         r"\frac{B_0}{\overline B-B_0}<0", r"wN/Y=(1-\alpha)\ell\to0"):
            with self.subTest(expression=fragment):
                self.assertIn(fragment, proof)

    def test_supplement_is_integrated_with_separate_provenance(self):
        seen = []
        source = web.flatten(ROOT / "online_appendix.tex", ROOT, seen)
        provenance = self.meta["supplement"]
        self.assertEqual(provenance["source_files"], [p.relative_to(ROOT).as_posix() for p in seen])
        self.assertEqual(provenance["source_sha256"], web.hashlib.sha256(source.encode("utf-8")).hexdigest())
        self.assertIn('id="additional-results"', self.content)
        self.assertIn('href="paper/online-appendix.pdf"', self.content)
        self.assertNotIn('href="#paper-', self.content)
        self.assertEqual(len([f for f in self.meta["figures"] if str(f["number"]).startswith("S")]), 1)
        self.assertNotIn('id="fig:rewrite-competitive-sigma15-revenue"', self.content)

    def test_relocated_proofs_and_numerical_details_are_supplementary(self):
        main = web.flatten(ROOT / "main_rewrite.tex", ROOT, [])
        supplement = web.flatten(ROOT / "online_appendix.tex", ROOT, [])
        headings = {item["id"]: item for item in self.meta["sections"]}
        for key, number in {"app:rewrite-intermediate-goods": "S2",
                            "app:rewrite-numerical-details": "S4"}.items():
            with self.subTest(key=key):
                label = r"\label{" + key + "}"
                self.assertNotIn(label, main)
                self.assertIn(label, supplement)
                self.assertEqual(headings[key]["number"], number)
        self.assertIn('id="additional-results"><h1>Online appendix</h1>', self.content)
        self.assertEqual(self.content.count('id="ref-kierzenkashampine2001"'), 1)

    def test_main_paper_links_to_the_supplement_by_section_and_proof(self):
        main, supplement = self.content.split('id="additional-results"', 1)
        self.assertIn('href="https://oliverpardo1979.github.io/ai-growth-and-labor/paper/online-appendix.pdf"', main)
        self.assertIn("Replication package (ZIP)", main)
        self.assertEqual([h["number"] for h in self.meta["sections"]
                          if h["level"] == 1 and re.fullmatch("[A-Z]", h["number"])], ["A"])
        for key, number in {
            **{"proof:rewrite-" + proof: "online appendix" for proof in (
                "limiting-return", "equilibrium-regimes", "adoption-wages", "wage-growth-maximizer",
                "competitive-equilibrium", "monopoly-threshold", "monopoly-bottleneck",
                "competitive-monopoly-growth", "delayed-adoption", "complements-welfare",
                "essential-good", "sectoral-wage-growth")},
            "proof:rewrite-productivity-floor": "Section\xa0S6 of the online appendix",
            "lem:rewrite-monopoly-choice": "Lemma S1",
            "app:rewrite-welfare-numerics": "S4.2",
        }.items():
            with self.subTest(key=key):
                self.assertNotIn(f'id="{key}"', main)
                self.assertIn(f'id="{key}"', supplement)
                text = main.split(f'href="#{key}">', 1)[1].split("</a>", 1)[0]
                if number in ("online appendix", "Lemma S1", "Section\xa0S6 of the online appendix"):
                    self.assertEqual(text, number)
                elif number == "S4.2":
                    self.assertEqual(text, "consumption-equivalent variation")
                else:
                    self.assertIn(number, text.split())
        # Lemma S2 is cited in the proofs in the online appendix.
        self.assertNotIn('href="#lem:rewrite-developer-verification"', main)
        self.assertIn('id="lem:rewrite-developer-verification"', supplement)
        self.assertIn('href="#lem:rewrite-developer-verification">S2</a>', supplement)
        design = main.split('id="subsec:rewrite-rsi-activation"', 1)[1].split(
            'id="subsec:rewrite-rsi-dynamics"', 1)[0]
        self.assertIn('href="#app:rewrite-algorithm">online appendix</a>', design)
        self.assertIn('href="#app:rewrite-grant-pairs">four additional economies</a>', design)
        self.assertIn('id="app:rewrite-algorithm"', supplement)
        self.assertNotIn('id="app:rewrite-ces-sensitivity"', main)
        self.assertIn('id="app:rewrite-ces-sensitivity"', supplement)
        self.assertNotIn("Appendix B.", main)
        self.assertNotIn("Appendix C.", main)

    def test_replication_details_are_linked_from_the_online_appendix(self):
        self.assertIn('href="https://github.com/oliverpardo1979/ai-growth-and-labor/blob/main/REPLICATION.md"',
                      self.content)
        guide = (ROOT / "COMPETITIVE_TRANSITION.md").read_text(encoding="utf-8")
        for name in ("simulate_competitive_to_monopoly.py", "report_competitive_to_monopoly.py",
                     "report_competitive_main_comparison.py"):
            self.assertIn(f"scripts/{name}", guide)
        implementation = (ROOT / "REPLICATION.md").read_text(encoding="utf-8")
        for detail in ("32", "log1p", "expm1", "1,001", "801", "Gauss-Legendre"):
            self.assertIn(detail, implementation)

    def test_growth_reversal_method_is_linked_from_the_illustration(self):
        main = web.flatten(ROOT / "main_rewrite.tex", ROOT, [])
        supplement = web.flatten(ROOT / "online_appendix.tex", ROOT, [])
        notes = web.flatten(ROOT / "replication_experiments.tex", ROOT, [])
        label = r"\label{app:rewrite-growth-reversal-numerics}"
        self.assertNotIn(label, main)
        self.assertNotIn(label, supplement)
        self.assertIn(label, notes)
        self.assertLess(notes.index(r"\label{subsec:rewrite-monopoly-growth-reversal}"),
                        notes.index(label))
        experiment = self.content.index('id="subsec:rewrite-monopoly-growth-reversal"')
        self.assertIn('href="#subsec:rewrite-monopoly-growth-reversal"', self.content[:experiment])
        extra = 'paper/supplementary-material.pdf'
        self.assertIn(f'href="{extra}"', self.content[:experiment])
        self.assertIn(f'/{extra}#page=2"', self.content[experiment:])
        self.assertIn(extra, supplement)
        self.assertIn('paper/online-appendix.pdf', notes)
        self.assertNotIn('Section R3 of the', supplement)
        self.assertIn(r'\eta=0.20<\min\{\alpha,1/\sigma\}=0.33', notes)
        self.assertIn(f'href="{extra}#page=7"', (ROOT / 'docs/index.html').read_text(encoding='utf-8'))

    def test_accuracy_table_retains_eight_cases_without_mesh_column(self):
        table = (ROOT / "sections_rewrite/rsi_illustrative_accuracy.tex").read_text(encoding="utf-8")
        self.assertNotIn("Mesh points", table)
        rows = [line for line in table.splitlines() if re.match(r"[17]\.5 &", line)]
        self.assertEqual(len(rows), 8)
        self.assertTrue(all(line.count(" & ") == 4 for line in rows))

    def test_author_note_is_linked_and_distinct_from_ai_declaration(self):
        byline = self.content.index('id="author-byline">Oliver Pardo<sup>')
        self.assertIn('href="#author-note"', self.content)
        note = self.content.index('id="author-note" role="doc-footnote"')
        intro = self.content.index('id="sec:rewrite-introduction"')
        self.assertLess(byline, note)
        self.assertLess(note, intro)
        self.assertEqual(self.content.count('href="mailto:pardoo@javeriana.edu.co"'), 1)
        for text in ("Work in Progress Seminar", "two anonymous referees", "solely responsible"):
            self.assertIn(text, self.content[note:intro])
        declaration = self.content.index("Use of artificial intelligence")
        references = self.content.index('id="references"')
        self.assertLess(self.content.index('id="app:rewrite-task-aggregation"'), declaration)
        self.assertLess(references, self.content.index('id="proof:rewrite-complements-welfare"'))
        self.assertLess(references, self.content.index('id="app:rewrite-intermediate-goods"'))
        for text in ("OpenAI Codex", "Anthropic", "Claude"):
            self.assertIn(text, self.content[declaration:references])

    def test_textual_endpoints_and_replication_are_retained(self):
        for text in ("Much of the concern about artificial intelligence", "Use of artificial intelligence",
                     "Some goods may be easier to replace", "Replication files", "Step 6. Optimal research, market clearing and growth."):
            self.assertIn(text, self.content)
        notes = web.flatten(ROOT / "replication_experiments.tex", ROOT, [])
        self.assertIn("Accuracy and equilibrium checks", notes)
        self.assertIn("Supplementary Material", notes)
        self.assertIn("ref-romer1990", self.content)
        self.assertIn("Journal of Political Economy", self.content)


if __name__ == "__main__":
    unittest.main()
