"""Conversion-contract tests; no network or LaTeX installation is required."""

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
                                 if h["level"] == 2 and h["number"].startswith("S5.")]
        self.assertEqual(numerical_subsections, ["S5.1", "S5.2", "S5.3", "S5.4"])

    def test_uncapped_unit_construction_is_integrated_into_its_proof(self):
        self.assertNotIn("sections_rewrite/appendix_uncapped_unit.tex", self.meta["source_files"])
        self.assertNotIn('id="app:rewrite-uncapped-unit"', self.content)
        proof_start = self.content.index('id="proof:rewrite-uncapped-unit-bgp"')
        next_proof = self.content.index('id="proof:rewrite-research-scale"')
        integrated = self.content[proof_start:next_proof]
        for label in ("static-shares", "production", "output-growth",
                      "capital-inference", "investment", "research-share", "consumption",
                      "deviations", "local-spectrum", "local-projection", "local-similarity",
                      "local-polynomial", "developer-verification"):
            with self.subTest(label=label):
                self.assertIn(f'id="eq:rewrite-uncapped-unit-{label}"', integrated)
        self.assertIn(r'<span class="math display">\[\Delta\equiv(1-\alpha)(1-\eta-\omega_X)&gt;0.\]</span>',
                      integrated)
        for label in ("feedback", "distribution", "comparative-statics", "output-row",
                      "research-row", "efficiency-row", "jacobian-k", "jacobian-b",
                      "jacobian-c", "jacobian-q"):
            with self.subTest(inactive_label=label):
                self.assertNotIn(f'id="eq:rewrite-uncapped-unit-{label}"', self.content)

    def test_proofs_are_grouped_by_economic_problem(self):
        headings = {h["id"]: h for h in self.meta["sections"]}
        labels = ("app:rewrite-task-aggregation", "app:rewrite-developer-proofs",
                  "app:rewrite-bounded-proofs", "app:rewrite-competitive-proofs")
        positions = []
        for number, label in enumerate(labels, 1):
            self.assertEqual(headings[label]["number"], f"A.{number}")
            positions.append(self.content.index(f'id="{label}"'))
        self.assertEqual(positions, sorted(positions))
        self.assertEqual(headings["app:rewrite-uncapped-proofs"]["number"], "S4")
        supplementary = self.content.index('id="additional-results"')
        self.assertNotIn('id="prop:rewrite-low-cap-complements"', self.content)
        self.assertNotIn("sections_rewrite/appendix_low_cap_complements.tex",
                         self.meta["supplement"]["source_files"])
        bounded_results = self.content.index('id="app:rewrite-additional-bounded-results"')
        uncapped_proofs = self.content.index('id="app:rewrite-uncapped-proofs"')
        self.assertLess(supplementary, bounded_results)
        section_s3 = self.content[bounded_results:uncapped_proofs]
        self.assertIn("Remark S1 (Initial conditions and the efficiency bound)", section_s3)
        self.assertIn('id="rem:rewrite-efficiency-nonattainment"', section_s3)
        self.assertIn('id="proof:rewrite-efficiency-nonattainment"', section_s3)
        self.assertEqual(self.content.count('id="eq:rewrite-cap-gap"'), 1)
        tasks, developer, bounded = positions[:3]
        self.assertIn('id="eq:rewrite-cap-gap"', self.content[developer:bounded])
        allocation = self.content.split('id="subsec:rewrite-task-aggregation"', 1)[1].split(
            'id="subsec:rewrite-final-production"', 1)[0]
        production = self.content.split('id="subsec:rewrite-final-production"', 1)[1].split(
            'id="subsec:rewrite-developer"', 1)[0]
        proof = self.content[tasks:developer]
        self.assertIn('href="#app:rewrite-task-aggregation">A.1</a>', allocation)
        self.assertIn('href="#ref-jonestonetti2026"', allocation)
        self.assertIn('href="#ref-jonesetal2026rsi"', allocation)
        self.assertIn('id="lem:rewrite-task-aggregation"', allocation)
        self.assertIn('id="eq:rewrite-ces"', allocation)
        equation = allocation.index('id="eq:rewrite-task-elasticity"')
        figure = allocation.index('id="fig:rewrite-task-elasticity"')
        self.assertLess(equation, figure)
        self.assertIn('Figure 1:', allocation[figure:].split('</figure>', 1)[0])
        self.assertIn('href="#fig:rewrite-task-elasticity">1</a>', allocation[figure:])
        for part in (allocation, production, proof):
            self.assertIn('href="#eq:rewrite-ces">(7)</a>', part)
        self.assertIn('href="#lem:rewrite-task-aggregation">1</a>', proof)
        self.assertIn('href="#eq:rewrite-task-elasticity">(8)</a>', proof)
        self.assertIn('id="lem:rewrite-limiting-return"', self.content[:tasks])
        bounded_proofs = self.content[bounded:positions[3]]
        self.assertIn('id="proof:rewrite-limiting-return"', bounded_proofs)
        self.assertIn('href="#lem:rewrite-limiting-return">2</a>', bounded_proofs)

    def test_adoption_corollary_and_proof_are_linked(self):
        start = self.content.index('id="subsec:rewrite-equilibrium-existence"')
        end = self.content.index('id="subsec:rewrite-substitution-wage-growth"', start)
        section = self.content[start:end]
        self.assertIn('id="cor:rewrite-adoption-wages"', section)
        self.assertIn('href="#proof:rewrite-adoption-wages"', section)
        figure = section.split('id="fig:rewrite-frontier-regimes"', 1)[1].split('</figure>', 1)[0]
        self.assertIn('href="#eq:rewrite-adoption-threshold">(34)</a>', figure)
        self.assertIn('href="#eq:rewrite-critical-frontier">(33)</a>', figure)
        first = self.content.index('id="proof:rewrite-equilibrium-regimes"')
        second = self.content.index('id="proof:rewrite-wage-growth-maximizer"', first)
        proof = self.content[first:second]
        self.assertIn('id="proof:rewrite-adoption-wages"', proof)
        self.assertIn('href="#cor:rewrite-adoption-wages">1</a>', proof)
        self.assertIn('href="#cor:rewrite-monopoly-bottleneck">2</a>', self.content)
        self.assertIn('href="#cor:rewrite-competitive-monopoly-growth">3</a>', self.content)

    def test_competitive_section_exercises_and_appendix_are_present(self):
        headings = {item["id"]: item for item in self.meta["sections"]}
        for key, number in {
            "sec:rewrite-competition": "4",
            "sec:rewrite-quantitative": "5",
            "subsec:rewrite-rsi-dynamics": "5.2",
            "subsec:rewrite-welfare": "5.3",
            "app:rewrite-rsi-paths": "S6",
            "subsec:rewrite-rsi-half-decline": "S6.1",
            "subsec:rewrite-rsi-research-share": "S6.2",
            "app:rewrite-ces-sensitivity": "S5.4",
            "sec:rewrite-discussion": "6",
            "subsec:rewrite-monopoly-growth-reversal": "S2",
            "sec:rewrite-conclusion": "7",
            "app:rewrite-competitive-transition": "S1",
        }.items():
            with self.subTest(key=key):
                self.assertEqual(headings[key]["number"], number)
        self.assertNotIn("subsec:rewrite-long-run-growth", headings)
        self.assertFalse(any(h["number"] == "5.4" for h in headings.values()))
        self.assertEqual(headings["app:rewrite-ces-sensitivity"]["title"],
                         "Sensitivity of long-run growth rates")
        figure_ids = {item["id"] for item in self.meta["figures"]}
        self.assertIn('id="tab:rewrite-first-decade"', self.content)
        self.assertNotIn('id="eq:rewrite-normalized-ces"', self.content)
        self.assertNotIn('href="#eq:rewrite-normalized-ces"', self.content)
        for key in ("fig:rewrite-growth-sensitivity", "fig:rewrite-ces-sensitivity",
                    "fig:rewrite-monopoly-growth-reversal-growth",
                    "fig:rewrite-monopoly-growth-reversal-technology",
                    "fig:rewrite-competitive-high-levels",
                    "fig:rewrite-competitive-low-distribution"):
            self.assertIn(key, figure_ids)
        self.assertEqual(self.content.count('class="theorem corollary"'), 4)

    def test_transition_and_welfare_figures_are_in_the_right_experiments(self):
        start = self.content.index('id="subsec:rewrite-rsi-dynamics"')
        self.assertNotIn('id="subsec:rewrite-competitive-transition"', self.content)
        self.assertNotIn('id="fig:rewrite-competitive-sigma15-levels"', self.content)
        welfare = self.content.index('id="subsec:rewrite-welfare"')
        discussion = self.content.index('id="sec:rewrite-discussion"')
        transition = self.content[start:welfare]
        self.assertEqual(transition.count("<h3"), 4)
        self.assertEqual(transition.count("<figure "), 4)
        self.assertEqual(transition.count("<table "), 1)
        self.assertNotIn("tab:rewrite-grant-decade", self.content)
        self.assertNotIn("fig:rewrite-grant-selected", transition)
        self.assertNotIn("gross investment", transition)
        self.assertNotIn("six economies", transition)
        self.assertNotIn("first 24 months", transition.lower())
        levels = transition.index('id="tab:rewrite-grant-qualitative"')
        self.assertIn('href="#tab:rewrite-grant-qualitative">3</a>', transition[:levels])
        self.assertIn("the price of AI services, real wages, output per worker, and consumption per person",
                      transition[:levels])
        self.assertIn("logarithmic scale", transition[:levels])
        self.assertIn("Dotted lines show competitive paths", transition[:levels])
        self.assertIn("Table 3:", transition[levels:])
        sections = transition.split('<h3 ')
        self.assertIn('id="tab:rewrite-grant-qualitative"', sections[0])
        for n, (suffix, fig, group) in enumerate((
                ("delayed-adoption", "late", "A"),
                ("bottleneck", "bottleneck", "B"),
                ("ai-dominated", "growth", "C"),
                ("delayed-growth", "delayed-growth", "D")), start=1):
            part = sections[n]
            self.assertIn(f'id="subsubsec:rewrite-grant-{suffix}"', part)
            self.assertIn(f"5.2.{n}</span>", part)
            self.assertEqual(part.count("<figure "), 1)
            self.assertIn(f'id="fig:rewrite-grant-{fig}"', part)
            self.assertIn(f'href="#fig:rewrite-grant-{fig}">{n + 5}</a>', part)
            self.assertIn(f"Figure {n + 5}:", part)
            for num in (1, 2):
                self.assertIn(f"{group}_{num}", part)
        for phrase in ("open circles", "rates are annual", "net real interest rate",
                       "nine months", "less than two months"):
            self.assertIn(phrase, sections[1])
        for phrase in ("scale effect outweighs the substitution effect", "7.5",
                       "lower investment", "same monopoly balanced growth path"):
            self.assertIn(phrase, sections[2])
        for phrase in ("logarithmic vertical scale", "within five years", "3.13", "2.42"):
            self.assertIn(phrase, sections[3])
        for phrase in ("logarithmic vertical scale", "29 months", "four months", "14.6",
                       "3.13", "2.42", "first decade", "just before or just after the grant"):
            self.assertIn(phrase, sections[4])
        self.assertIn('href="#fig:rewrite-grant-delayed-growth">9</a>', transition[:levels])
        self.assertIn('href="#eq:rewrite-critical-frontier">(33)</a>', sections[3])
        design = self.content.split('id="subsec:rewrite-rsi-activation"', 1)[1].split(
            'id="subsec:rewrite-rsi-dynamics"', 1)[0]
        self.assertIn('href="#eq:rewrite-critical-frontier">(33)</a>', design)
        self.assertIn('href="#eq:rewrite-adoption-threshold">(34)</a>', design)
        self.assertIn('online-appendix.pdf">online appendix</a>', design)
        self.assertIn("eight economies", design)
        self.assertIn("only research productivity differs", design)

        def cells(row):
            raw = re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", row, re.S)
            return tuple(re.sub("<[^>]+>", "", c).strip().removeprefix(r"\(").removesuffix(r"\)")
                         for c in raw)

        economies = ("A_1", "A_2", "B_1", "B_2", "C_1", "C_2", "D_1", "D_2")
        params = design.split('id="tab:rewrite-rsi-parameters"', 1)[1].split("</table>", 1)[0]
        self.assertIn("Panel A. Parameters and initial stocks common to all economies", params)
        self.assertIn("Panel B. Parameters and initial stocks specific to each economy", params)
        rows = re.findall(r"<tr\b[^>]*>(.*?)</tr>", params, re.S)
        for row, expected in zip(rows[-6:], (economies, ("0.90",)*4 + ("1.50",)*4,
                                             ("1.5", "7.5")*4,
                                             ("0.428",)*2 + ("13.610",)*4 + ("0.428",)*2,
                                             ("4.587",)*2 + ("6.235",)*2 + ("6.535",)*2 + ("5.037",)*2,
                                             ("No",)*2 + ("Yes",)*4 + ("No",)*2), strict=True):
            self.assertEqual(cells(row)[1:], expected)
        self.assertNotIn('id="tab:rewrite-first-decade"', transition)
        for suffix, groups, cases in (("grant-qualitative", [3, 3, 3, 3], 8),
                                      ("market-growth", [2, 2], 8)):
            body = self.content.split(f'id="tab:rewrite-{suffix}"', 1)[1].split("</table>", 1)[0]
            self.assertEqual(body.count("<tr"), 2 + cases)
            self.assertEqual([int(n) for n in re.findall(r'colspan="(\d+)"', body)], groups)
        table = transition[levels:].split("</table>", 1)[0]
        headings = ("AI service price ratio", "Real wage (%)", "Output per worker (%)",
                    "Consumption per person (%)")
        positions = [table.index(label) for label in headings]
        self.assertEqual(positions, sorted(positions))
        for horizon in ("On impact", "Year 10", "Long run"):
            self.assertEqual(table.count(horizon), 4)
        rows = [cells(row) for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", table, re.S)[2:]]
        self.assertEqual(tuple(row[0] for row in rows), economies)
        for row in rows:
            self.assertEqual(len(row), 13)
        for i in (0, 2, 4, 6):
            for col in (1, 3, 4, 6, 7, 9, 12):
                self.assertEqual(rows[i][col], rows[i + 1][col])
        self.assertEqual([row[1] for row in rows[::2]], ["—", "4.307", "2.183", "—"])
        self.assertEqual([row[3] for row in rows[::2]], ["0.025", "0.802", "0.015", "0.00047"])
        self.assertEqual([row[8] for row in rows], ["+10.0", "+19.1", "-10.8", "-7.5", "-6.4", "+23.0", "+5.6", "+40.1"])
        self.assertEqual([row[5] for row in rows[-2:]], ["-0.02", "+14.6"])
        self.assertEqual([row[10:12] for row in rows[-2:]], [("-0.6", "+1.7"), ("+3.1", "+22.6")])
        self.assertEqual(table.count(r"\infty"), 12)
        self.assertEqual(sections[0].count(r"\infty"), 13)  # twelve cells plus the note
        self.assertIn("unbounded ratio of levels", sections[0])
        self.assertNotIn("Experiment B", self.content[start:discussion])
        s1 = self.content.index('id="app:rewrite-competitive-transition"')
        s2 = self.content.index('id="subsec:rewrite-monopoly-growth-reversal"')
        recovery = 'id="tab:rewrite-market-growth"'
        self.assertEqual(self.content.count(recovery), 1)
        self.assertIn(recovery, self.content[s1:s2])
        for number in ("18.2", "87.3", "212.3"):
            self.assertIn(number, self.content[s1:s2])
        source = "sections_rewrite/grant_recovery.tex"
        self.assertNotIn(source, self.meta["source_files"])
        self.assertIn(source, self.meta["supplement"]["source_files"])
        self.assertNotIn("fig:rewrite-welfare-consumption", self.content)
        self.assertIn('the household may prefer competition in the economy where research is less productive',
                      self.content[welfare:discussion])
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
        supplement = self.content.index('id="app:rewrite-rsi-paths"')
        old = self.content[supplement:]
        self.assertIn('id="tab:rewrite-first-decade"', old)
        for suffix in ("complements", "comparison"):
            self.assertIn(f'id="fig:rewrite-rsi-growth-{suffix}"', old)
        for number in ("13.89", "56", "44", "4.97", "2.74", "6.74", "1.61", "4.42"):
            self.assertIn(number, old)
        for regime in ("half", "research"):
            for variable in ("accumulation", "prices", "distribution"):
                key = f'id="fig:rewrite-rsi-{regime}-{variable}"'
                self.assertGreater(self.content.index(key), supplement)
                self.assertEqual(self.content.count(key), 1)

    def test_welfare_comparison_is_in_the_reader(self):
        headings = {item["id"]: item for item in self.meta["sections"]}
        self.assertEqual(headings["subsec:rewrite-welfare"]["number"], "5.3")
        self.assertEqual(headings["app:rewrite-welfare-numerics"]["number"], "S5.3")
        for label in ("eq:rewrite-welfare-equivalent", "tab:rewrite-grant-qualitative",
                      "app:rewrite-welfare-numerics"):
            self.assertIn(f'id="{label}"', self.content)
        self.assertEqual(headings["subsec:rewrite-welfare"]["title"], "Welfare comparison")
        welfare = self.content.split('id="subsec:rewrite-welfare"', 1)[1].split(
            'id="sec:rewrite-discussion"', 1)[0]
        opening = welfare.split("</p>", 1)[0]
        for detail in ("lifetime utility", "all eight economies", "prefers continued competition", "B_1"):
            self.assertIn(detail, opening)
        self.assertIn('href="#tab:rewrite-grant-qualitative">3</a>', opening)
        self.assertNotIn("18 years", opening)
        self.assertIn('href="#app:rewrite-welfare-numerics">consumption-equivalent variation</a> (CEV)', welfare)
        self.assertNotIn('id="tab:rewrite-welfare"', self.content)
        self.assertNotIn("sections_rewrite/grant_consumption_welfare.tex", self.meta["source_files"])
        self.assertNotIn("<table ", welfare)
        self.assertIn('href="#fig:rewrite-welfare-grid">10</a>', welfare)
        self.assertIn('href="#tab:rewrite-grant-qualitative">3</a>', welfare)
        self.assertIn('href="#prop:rewrite-complements-welfare">6</a>', welfare)
        self.assertNotIn("subsec:rewrite-market-structure-complements", headings)
        self.assertEqual(headings["subsec:rewrite-competition-policy"]["number"], "4.3")
        self.assertEqual(headings["app:rewrite-competitive-proofs"]["number"], "A.4")
        competitive_proofs = self.content.split('id="app:rewrite-competitive-proofs"', 1)[1].split(
            'Declaration of AI use', 1)[0]
        policy = self.content.split('id="subsec:rewrite-competition-policy"', 1)[1].split(
            'id="sec:rewrite-quantitative"', 1)[0]
        self.assertIn('id="prop:rewrite-complements-welfare"', policy)
        self.assertIn('href="#proof:rewrite-complements-welfare"', policy)
        self.assertIn('href="#app:rewrite-competitive-proofs"', policy)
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
        regions, rest = results.split("Greater substitutability between labor and AI", 1)
        self.assertRegex(regions, r'</p>\s*<p>Figure\s+<a href="#fig:rewrite-welfare-grid">10</a>')
        self.assertEqual(regions.count("</p>"), 2)
        intro, rest_regions = regions.split("At the points above the curve", 1)
        above, below = rest_regions.split("At the points below the curve", 1)
        substitution, productivity = rest.split("The monopolist restricts the supply of AI services", 1)
        self.assertIn('href="#fig:rewrite-welfare-grid">10</a>', intro)
        self.assertIn(r"\mathrm{CEV}=0", intro)
        self.assertIn("prefers monopoly", above)
        self.assertIn(r"\mathrm{CEV}&gt;0", above)
        self.assertIn("leaves long-run growth unchanged", above)
        self.assertIn("prefers continued competition", below)
        self.assertIn(r"\mathrm{CEV}&lt;0", below)
        self.assertIn('href="#prop:rewrite-complements-welfare">6</a>', below)
        self.assertIn("additional simulations with initial AI efficiency below this threshold", below)
        self.assertIn("prefers monopoly even when labor and AI are complements", below)
        for detail in ("a smaller markup", "the incentive to invest in research",
                       "the less productive research needs to be"):
            self.assertIn(detail, substitution)
        for detail in ("For a given research expenditure", "consumption gains arrive sooner",
                       "identical long-run consumption gains", "where it is more productive"):
            self.assertIn(detail, productivity)
        self.assertNotIn("<p>", welfare.rsplit("</figure>", 1)[1])
        bound = self.content.split('id="app:rewrite-welfare-numerics"', 1)[1].split(
            'id="app:rewrite-ces-sensitivity"', 1)[0]
        for number in ("13.61", "0.65", "73.6", "26.4"):
            self.assertIn(number, bound)
            self.assertNotIn(number, welfare)
        self.assertIn("consumption losses during the transition", self.content)
        supplement = self.content.index('id="subsec:rewrite-monopoly-growth-reversal"')
        end = self.content.index('id="app:rewrite-growth-reversal-numerics"')
        for number in ("60.7", "65.0"):
            self.assertIn(number, self.content[supplement:end])
            self.assertNotIn(number, self.content.split('id="subsec:rewrite-welfare"')[1]
                             .split('id="sec:rewrite-discussion"')[0])

    def test_sensitivity_figures_and_previous_links_in_online_appendix_s54(self):
        appendix = self.content.split('id="app:rewrite-ces-sensitivity"', 1)[1].split(
            'id="app:rewrite-rsi-paths"', 1)[0]
        for anchor in ("subsec:rewrite-long-run-growth", "subsec:rewrite-interpreting-simulations",
                       "fig:rewrite-growth-sensitivity", "fig:rewrite-ces-sensitivity"):
            self.assertEqual(appendix.count(f'id="{anchor}"'), 1)
        self.assertLess(appendix.index('id="fig:rewrite-growth-sensitivity"'),
                        appendix.index('id="fig:rewrite-ces-sensitivity"'))
        self.assertEqual(appendix.count("<figure "), 2)
        for detail in ("91 times", "100 times", "48.65", "17 months", "1.48", "1.52",
                       "7.73", "8.39", "factor prices are identical across elasticities",
                       'href="#ref-klumpmcadamwillman2012"'):
            self.assertIn(detail, appendix)
        self.assertNotIn("The reference bundle need not be an equilibrium", appendix)
        caption = appendix.split('id="fig:rewrite-ces-sensitivity"', 1)[1].split("</figure>", 1)[0]
        self.assertIn("REPLICATION.md#ces-normalization", caption)
        guide = (ROOT / "REPLICATION.md").read_text(encoding="utf-8")
        normalization = guide.split("### CES normalization", 1)[1].split("\n### ", 1)[0]
        for detail in ("1.4887", "1.5284", "7.73%", "8.39%"):
            self.assertIn(detail, normalization)
            if detail in ("1.4887", "1.5284"):
                self.assertNotIn(detail, appendix)

    def test_delayed_adoption_and_welfare_proofs_in_main_appendix(self):
        policy = self.content.split('id="subsec:rewrite-competition-policy"', 1)[1].split(
            'id="sec:rewrite-quantitative"', 1)[0]
        proofs = self.content.split('id="app:rewrite-competitive-proofs"', 1)[1].split(
            'Declaration of AI use', 1)[0]
        self.assertIn("sections_rewrite/appendix_delayed_adoption.tex", self.meta["source_files"])
        self.assertLess(policy.index('id="prop:rewrite-delayed-adoption"'),
                        policy.index('id="prop:rewrite-complements-welfare"'))
        before, after = proofs.rsplit('<div class="proof">', 1)
        self.assertIn('id="proof:rewrite-complements-welfare"', after)
        self.assertEqual(self.content.count('id="prop:rewrite-delayed-adoption"'), 1)
        self.assertEqual(self.content.count('id="proof:rewrite-delayed-adoption"'), 1)
        self.assertIn('href="#proof:rewrite-delayed-adoption"', policy)
        self.assertIn('href="#prop:rewrite-delayed-adoption">5</a>', before)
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
        self.assertIn('href="#prop:rewrite-complements-welfare">6</a>', after)

    def test_competitive_pricing_and_research_incentives(self):
        competition = self.content.split('id="subsec:rewrite-competitive-equilibrium"', 1)[1].split(
            'id="subsec:rewrite-monopoly-threshold"', 1)[0]
        self.assertIn("without royalties or other compensation to its developer", competition)
        self.assertIn("no supplier invests in research", competition)
        remainder = self.content.split('id="subsec:rewrite-monopoly-threshold"', 1)[1].split(
            'id="sec:rewrite-quantitative"', 1)[0]
        comparison, policy = remainder.split('id="subsec:rewrite-competition-policy"', 1)
        self.assertIn("Long-run price under monopoly", comparison)
        self.assertIn("Price under competition", comparison)
        self.assertIn("Welfare and research incentives", policy)
        closing = policy.split('id="prop:rewrite-complements-welfare"', 1)[1]
        opening = self.content.split('id="sec:rewrite-quantitative"', 1)[1].split(
            'id="subsec:rewrite-rsi-activation"', 1)[0]
        self.assertIn("More productive research brings forward the consumption gains", opening)
        design = self.content.split('id="subsec:rewrite-rsi-activation"', 1)[1].split(
            'id="subsec:rewrite-rsi-dynamics"', 1)[0]
        for part in (closing, design):
            self.assertIn('href="#prop:rewrite-delayed-adoption">5</a>', part)
            self.assertIn('href="#prop:rewrite-complements-welfare">6</a>', part)
        self.assertLess(closing.index('href="#ref-kydlandprescott1977"'),
                        closing.index('href="#ref-kremer1998"'))

    def test_growth_and_wages_with_multiple_activities(self):
        headings = {item["id"]: item for item in self.meta["sections"]}
        for key, number, title in (
            ("subsec:rewrite-task-aggregation", "2.3", "Task allocation and aggregation"),
            ("subsec:rewrite-final-production", "2.4", "Final-good production"),
            ("subsec:rewrite-developer", "2.5", "The AI developer"),
            ("subsec:rewrite-equilibrium", "2.6", "Equilibrium"),
            ("sec:rewrite-regimes", "3", "Equilibrium characterization"),
            ("sec:rewrite-discussion", "6", "Extensions"),
            ("sec:rewrite-uncapped", "6.1", "Unbounded AI efficiency"),
            ("subsec:rewrite-labor-bottleneck", "6.2", "Multiple intermediate goods"),
            ("subsec:rewrite-labor-reallocation", "6.3", "Labor mobility frictions"),
            ("app:rewrite-uncapped-proofs", "S4", "Proofs and derivations for the extensions"),
            ("app:rewrite-uncapped-details", "S4.1", "Unbounded AI efficiency"),
            ("app:rewrite-intermediate-goods", "S4.2", "Multiple intermediate goods"),
            ("sec:rewrite-labor-heterogeneity", "S4.3", "Labor mobility frictions"),
        ):
            with self.subTest(key=key):
                self.assertEqual(headings[key]["number"], number)
                self.assertEqual(headings[key]["title"], title)
        discussion = self.content.split('id="sec:rewrite-discussion"', 1)[1].split(
            'id="sec:rewrite-conclusion"', 1)[0]
        _, rest = discussion.split('id="subsec:rewrite-labor-bottleneck"', 1)
        goods, wages = rest.split('id="subsec:rewrite-labor-reallocation"', 1)
        self.assertNotIn("subsec:rewrite-interpreting-simulations", headings)
        self.assertEqual(discussion.count('<h2 '), 3)
        opening = wages.split("<p>", 1)[1].split("</p>", 1)[0]
        self.assertIn('href="#subsec:rewrite-labor-bottleneck">6.2</a>', opening)
        self.assertIn("workers can move freely across activities and therefore earn a common wage", opening)
        self.assertIn("even in activities where labor and AI are complements", opening)
        self.assertIn("capital can move freely across activities but workers cannot", opening)
        self.assertIn("the monopolist charges the same price per unit of AI services across activities.", goods)
        self.assertIn('href="#ref-groh2026">Groh (2026)</a> discusses how information about the tasks', goods)
        self.assertIn("may enable providers to price discriminate.</p>", goods)
        self.assertEqual(self.content.count('id="ref-groh2026"'), 1)
        notation = goods.split("<p>Labor and AI are complements in ", 1)[1].split("</p>", 1)[0]
        self.assertIn("In this subsection and the next, growth rates refer to long-run averages whenever they exist.", notation)
        self.assertNotIn(r"\(g_V\)", goods)
        self.assertNotIn(r"\log(V_t/V_0)", html.unescape(goods))
        self.assertNotIn('href="#app:rewrite-intermediate-goods"', goods)
        self.assertIn("I consider two activities", wages)
        self.assertNotIn("I compare two economies", wages)
        self.assertNotIn("What if workers can switch activities?", wages)
        self.assertNotIn("exceed a finite threshold", wages)
        self.assertIn("accounts for a vanishing share of aggregate output.", wages)
        self.assertNotIn("the economy collapses to the baseline model", wages)
        self.assertNotIn(r"Z_S+Z_C", wages)
        self.assertNotIn('href="#subsec:rewrite-labor-reallocation"', goods)
        self.assertIn('href="#subsec:rewrite-labor-bottleneck">6.2</a>', self.content)
        self.assertIn('href="#subsec:rewrite-labor-reallocation">6.3</a>', self.content)
        self.assertIn('href="#prop:rewrite-heterogeneous-wages">9</a>', wages)
        self.assertIn('href="#cor:rewrite-goods-output">4</a>', self.content)
        for detail in ("1.86", "1.23", "3.13", "open- and closed-weight models", "58.42"):
            self.assertNotIn(detail, discussion)
        for key in ("prop:rewrite-heterogeneous-wages", "eq:rewrite-heterogeneous-wage-growth"):
            self.assertIn(f'id="{key}"', wages)
        self.assertNotIn('href="#sec:rewrite-labor-heterogeneity"', wages)
        self.assertNotIn("describes how firms allocate capital and AI services between activities", wages)
        self.assertRegex(wages, r'href="#proof:rewrite-heterogeneous-wages">online appendix</a>')
        self.assertNotIn('href="#proof:rewrite-mobile-labor-threshold"', wages)
        mobile = self.content.split('id="subsec:rewrite-mobile-labor"', 1)[1].split(
            'id="app:rewrite-algorithm"', 1)[0]
        self.assertIn('id="proof:rewrite-mobile-labor-threshold"', mobile)
        self.assertIn('id="eq:rewrite-mobile-threshold"', mobile)
        self.assertIn("Reduction to the single-activity model with mobile labor", mobile)
        self.assertIn(r"L_C=X_C=K_C=0", mobile)
        self.assertIn('href="#proof:rewrite-essential-good"', goods)
        self.assertIn("denote the limiting net return on capital as capital per unit", goods)
        for key in ("prop:rewrite-essential-good", "prop:rewrite-bounded-bottleneck",
                    "prop:rewrite-complementary-goods", "prop:rewrite-goods-ai"):
            self.assertIn(f'id="{key}"', goods)
        self.assertEqual(goods.count('class="theorem proposition"'), 1)
        cases = goods.split('class="theorem proposition"', 1)[1].split("</ol>", 1)[0]
        self.assertEqual(cases.count("<li>"), 4)
        definitions = html.unescape(goods.split('class="theorem proposition"', 1)[0])
        for detail in (r"\mathcal R_J(B)", r"\mathcal B_J(\varepsilon)", r"\mathcal C=\{j:\sigma_j<1\}",
                       r"\mathcal S=\{j:\sigma_j>1\}", r"\underline{\sigma}=\min_{j\in\mathcal S}\sigma_j",
                       "limiting net return on capital", "capital per unit of effective labor tends to infinity",
                       r"\rho+\gamma",
                       "The more readily final-good producers can substitute across intermediate goods, the lower this threshold."):
            self.assertIn(detail, definitions)
        for detail in (r"b_j", r"b_\varepsilon", "At zero labor input"):
            self.assertNotIn(detail, html.unescape(goods))
        derivation = html.unescape(self.content.split('id="subsec:rewrite-complementary-goods"', 1)[1].split(
            'id="subsec:rewrite-essential-growth"', 1)[0])
        for detail in (r"\sum_{j\in\mathcal S}\lambda_j b_j^\theta", r"(1-\alpha)^2 b_\varepsilon",
                       r"\mathcal R_J(B)=\alpha", "above on every feasible path",
                       r"\theta\downarrow0", r"b_\varepsilon\to0", r"\theta\to\infty",
                       r"b_\varepsilon\to\max_j b_j"):
            self.assertIn(detail, derivation)
        parts = html.unescape(cases).split("<li>")[1:]
        for part, heading, condition in zip(parts, (
            "Complementarity across goods.", "Unit elasticity.",
            "Substitution with a labor bottleneck.", "AI-dominated growth.",
        ), (r"\varepsilon<1", r"\varepsilon=1", r"\overline B\leq\mathcal B_J(\varepsilon)",
            r"\mathcal B_J(\varepsilon)<\overline B<\infty")):
            self.assertIn(heading, part)
            self.assertIn(condition, part)
        self.assertNotIn(r"\overline B<\infty", html.unescape(cases).split("<li>", 1)[0])
        self.assertIn(r"g_{Y/N}\leq\gamma", parts[0])
        self.assertIn("even without an upper bound on AI efficiency", parts[0])
        self.assertNotIn("bounded above along every feasible path", parts[0])
        self.assertIn(r"\overline B<\infty", parts[1])
        for part in parts[1:3]:
            self.assertIn(r"g_{Y/N}=\gamma", part)
            self.assertIn("in every equilibrium", part)
        for detail in ("nonempty open set", r"g_{Y/N}=\mathcal R_J(\overline B)-\rho>\gamma",
                       r"g_w=\gamma+\frac{g_{Y/N}-\gamma}{\min\{\underline{\sigma},\,\alpha+(1-\alpha)\varepsilon\}}",
                       r"\gamma<g_w<g_{Y/N}", r"\frac{w_tN_t}{Y_t}\to0"):
            self.assertIn(detail, parts[3])
        appendix = self.content.split('id="app:rewrite-labor-heterogeneity"', 1)[1].split(
            'id="app:rewrite-algorithm"', 1)[0]
        anchors = ["proof:rewrite-essential-good", "proof:rewrite-goods-output",
                   "app:rewrite-joint-demand", "proof:rewrite-heterogeneous-wages",
                   "proof:rewrite-mobile-labor-threshold"]
        positions = [appendix.index(f'id="{key}"') for key in anchors]
        self.assertEqual(positions, sorted(positions))
        self.assertIn('href="#prop:rewrite-essential-good">8</a>', appendix[positions[3]:positions[4]])
        self.assertNotIn('>8</a> below', appendix[positions[3]:positions[4]])
        proof = html.unescape(appendix[positions[0]:positions[2]])
        for detail in (r"\nu=\min\{\theta,\underline{\sigma}-1\}", r"\frac{g_{Y/N}-\gamma}{1+\nu}",
                       r"\frac{L_j}{N}", r"\dot k\leq m_h k^\alpha-dk", r"\mathcal I=\{j:\nu_j=\nu\}",
                       r"\sum_{i\in\mathcal I}\lambda_i d_i", "their union at equality"):
            self.assertIn(detail, proof)
        cap_free, capped = proof.split("For the rest of the proof", 1)
        self.assertIn(r"\limsup_{T\to\infty}\frac{1}{T}\log\frac{Y_T/N_T}{Y_0/N_0}\leq\gamma", cap_free)
        self.assertIn(r"y\leq m_h k^\alpha", cap_free)
        self.assertNotIn(r"\overline B", cap_free)
        self.assertIn(r"X\leq\overline B Y", capped)
        self.assertIn(r"\prod_{j=1}^J\left(\frac{Y_j}{\lambda_j Y}\right)^{\lambda_j}", capped)
        self.assertNotIn(r"\theta\omega_{Lj}", proof)
        self.assertNotIn(r"\sigma_j=1", proof)
        self.assertNotIn("Unit elasticity within an activity", self.content)
        self.assertIn(r"c_\ell z^{1+\nu}", proof)
        self.assertNotIn("a_2", proof)
        interpretation = html.unescape(goods.split("</ol>", 1)[1])
        for detail in (r"\varepsilon\downarrow1", r"\varepsilon\to\infty", "limiting output per unit of capital"):
            self.assertNotIn(detail, interpretation)
        complements = interpretation.index("regardless of how efficient AI becomes")
        substitutes = interpretation.index(r"\varepsilon>1", complements)
        corollary = interpretation.index('id="cor:rewrite-goods-output"')
        proof_link = interpretation.index('href="#proof:rewrite-goods-output"')
        baumol = interpretation.index("cost disease despite")
        employment = interpretation.index("The decline in expenditure shares")
        allocation = interpretation.index("The same comparison that determines wage growth")
        positions = [complements, substitutes, corollary, proof_link, baumol, employment, allocation]
        self.assertEqual(positions, sorted(positions))
        self.assertIn(r"\mathcal B_J(\varepsilon)<\overline B<\infty", interpretation[substitutes:corollary])
        self.assertIn("AI substitutes for labor in only one activity", interpretation[substitutes:corollary])
        self.assertNotIn("Remarkably, activities", interpretation)
        self.assertNotIn("Why can the production of good", interpretation)
        self.assertNotIn("two forces determine the allocation", interpretation)
        self.assertIn("cost disease and employment", interpretation[substitutes:corollary])
        self.assertIn("unit labor costs and relative prices", interpretation[baumol:employment])
        self.assertIn('href="#eq:rewrite-goods-expenditure"', interpretation[baumol:employment])
        self.assertIn("share of the aggregate wage bill", interpretation[employment:allocation])
        self.assertIn(r"1-\alpha", interpretation[employment:allocation])
        for detail in (r"\underline{\sigma}<\alpha+(1-\alpha)\varepsilon", "least substitutable",
                       "retain positive employment shares", "When the inequality is reversed",
                       "almost all workers eventually produce goods", "vanishing share of aggregate expenditure"):
            self.assertIn(detail, interpretation[allocation:])
        self.assertNotIn(r"g_{Y/N}-g_w=", interpretation)
        self.assertIn("declines at rate", proof)
        self.assertIn(r"\nu_j(g_w-\gamma)", proof)
        self.assertNotRegex(goods, r"\\sigma_j\s*=\s*1(?![\d.])")
        for retired in ("two equally weighted goods", "I use the Cobb", r"\theta", "G_T"):
            self.assertNotIn(retired, goods)
        self.assertNotIn('href="#prop:rewrite-essential-growth"', goods)
        self.assertNotIn("the quantity of at least one other good", goods)
        self.assertNotIn('href="#subsec:rewrite-essential-growth"', goods)
        self.assertNotIn("shows that without the efficiency bound", goods)
        self.assertIn('id="eq:rewrite-goods-expenditure"', goods)
        self.assertIn('href="#eq:rewrite-goods-expenditure"', goods)
        for expression in (r"\frac{Y_j}{Y}=\lambda_j p_j^{-\varepsilon}",
                           r"\frac{p_jY_j}{Y}=\lambda_j p_j^{1-\varepsilon}"):
            self.assertIn(expression, definitions)
        self.assertNotIn("firms can produce the final good using only goods", goods)
        self.assertIn("final-good producers use every intermediate good", goods)
        self.assertIn('id="cor:rewrite-goods-output"', goods)
        self.assertIn('id="eq:rewrite-complementary-output-growth"', goods)
        self.assertIn('href="#proof:rewrite-goods-output"', goods)
        result = interpretation[corollary:proof_link]
        for detail in (r"\alpha+(1-\alpha)\varepsilon\leq\underline{\sigma}", r"\frac{p_hY_h}{Y}\to0",
                       "retains a positive share of employment in the limit",
                       r"g_{p_h}=g_w-g_{Y_h/L_h}=(1-\alpha)(g_w-\gamma)>0",
                       r"g_{Y_h/N}=g_{Y_h/L_h}=\gamma+\alpha(g_w-\gamma)>\gamma"):
            self.assertIn(detail, result)
        heading, body = proof.split('id="proof:rewrite-goods-output"', 1)
        proof = heading.rsplit('<div class="proof">', 1)[1] + body.split('</div>', 1)[0]
        for detail in ('href="#cor:rewrite-goods-output"', 'href="#eq:rewrite-goods-expenditure"',
                       'href="#eq:rewrite-complementary-output-growth"',
                       r"\frac{wL_j}{p_jY_j}=\frac{1-\alpha}{1+zX_j/H_j}",
                       r"g_{Y_h/L_h}=\alpha g_w+(1-\alpha)\gamma",
                       r"g_{p_h}=g_w-g_{Y_h/L_h}=(1-\alpha)(g_w-\gamma)>0",
                       r"p_hY_h/Y=\lambda_h p_h^{1-\varepsilon}\to0",
                       r"\theta=(1-\alpha)(\varepsilon-1)\leq\underline{\sigma}-1",
                       "including at equality", r"Y_h/N=(Y_h/L_h)(L_h/N)", r"g_{Y_h/N}=g_{Y_h/L_h}"):
            self.assertIn(detail, proof)
        for key, part in (("bounded-bottleneck", "i"), ("goods-unit", "ii"),
                          ("complementary-goods", "iii"), ("goods-ai", "iv")):
            self.assertIn(f'href="#prop:rewrite-{key}">8({part})</a>', self.content)
        premise = html.unescape(cases).split("<li>", 1)[0]
        self.assertIn("Suppose labor and AI are complements in some activities and substitutes in all remaining activities.", premise)
        self.assertNotIn(r"\sigma_j\ne1", premise)
        self.assertIn(r"\sigma_j\ne1", derivation)
        for item in ("Substitution across goods and long-run growth",
                     r"\varepsilon<1", r"\varepsilon=1", r"\varepsilon>1",
                     r"\overline B\leq\mathcal B_J(\varepsilon)",
                     r"\mathcal B_J(\varepsilon)<\overline B<\infty", "nonempty open set"):
            self.assertIn(item, html.unescape(goods))
        for item in ("fig:rewrite-intermediate-frontier", "11.85", "The special case in Figure"):
            self.assertNotIn(item, self.content)
        for item in (r"\mathcal C=\{h\}", r"\tfrac{2}{3}(g_{Y/N}-\gamma)", r">\mathcal B(\sigma)"):
            self.assertNotIn(item, html.unescape(goods))
        self.assertNotIn("fig:rewrite-intermediate-frontier", {f["id"] for f in self.meta["figures"]})
        self.assertNotIn("sections_rewrite/intermediate_growth_frontier.tex", self.meta["source_files"])
        self.assertNotIn("tab:rewrite-essential-bottleneck", self.content)
        self.assertNotIn("Table 4:", discussion)
        scope = discussion + self.content.split('id="app:rewrite-intermediate-goods"', 1)[1].split(
            'id="app:rewrite-numerical-details"', 1)[0]
        visible = html.unescape(re.sub(r"<[^>]+>", " ", scope))
        self.assertNotRegex(visible, r"(?i)\b(?:essentiality|essential|indispensable)\b")
        for old in ("17_discussion.tex", "07_labor_heterogeneity.tex"):
            self.assertNotIn("sections_rewrite/" + old, self.meta["source_files"])

    def test_technical_details_and_formal_example_are_in_section_s4(self):
        headings = {item["id"]: item for item in self.meta["sections"]}
        for key, number in {
            "app:rewrite-uncapped-details": "S4.1",
            "subsec:rewrite-uncapped-complements": "S4.1.1",
            "subsec:rewrite-uncapped-unit-bgp": "S4.1.2",
            "subsec:rewrite-uncapped": "S4.1.3",
            "sec:rewrite-labor-heterogeneity": "S4.3",
            "subsec:rewrite-sector-specific-labor": "S4.3.1",
            "subsec:rewrite-mobile-labor": "S4.3.2",
            "app:rewrite-intermediate-goods": "S4.2",
            "subsec:rewrite-complementary-goods": "S4.2.1",
            "subsec:rewrite-essential-growth": "S4.2.2",
        }.items():
            with self.subTest(key=key):
                self.assertEqual(headings[key]["number"], number)
        appendix = self.content.index('id="app:rewrite-uncapped-details"')
        self.assertGreater(appendix, self.content.index('id="additional-results"'))
        ordered = ["app:rewrite-uncapped-details", "proof:rewrite-research-scale",
                   "app:rewrite-intermediate-goods", "proof:rewrite-essential-good",
                   "proof:rewrite-goods-output", "prop:rewrite-essential-growth",
                   "proof:rewrite-essential-growth", "sec:rewrite-labor-heterogeneity",
                   "proof:rewrite-heterogeneous-wages", "proof:rewrite-mobile-labor-threshold",
                   "app:rewrite-numerical-details"]
        positions = [self.content.index(f'id="{key}"') for key in ordered]
        self.assertEqual(positions, sorted(positions))
        self.assertEqual(headings["app:rewrite-uncapped-proofs"]["number"], "S4")

    def test_unbounded_efficiency_proposition_and_supplementary_proofs(self):
        section = self.content.split('id="sec:rewrite-uncapped"', 1)[1].split(
            'id="subsec:rewrite-labor-bottleneck"', 1)[0]
        self.assertEqual(section.count('class="theorem proposition"'), 1)
        self.assertIn('id="prop:rewrite-uncapped"', section)
        self.assertRegex(section, r'href="#app:rewrite-uncapped-details">online appendix</a>')
        parts = html.unescape(section.split("</ol>", 1)[0]).split("<li>")[1:]
        self.assertEqual(len(parts), 3)
        supplement = self.content.split('id="app:rewrite-uncapped-proofs"', 1)[1].split(
            'id="app:rewrite-numerical-details"', 1)[0]
        for part, (label, number, condition) in zip(parts, (
            ("uncapped-complements-bounds", "7(i)", r"\limsup"),
            ("uncapped-unit-bgp", "7(ii)", r"\eta+\omega_X<1"),
            ("research-scale", "7(iii)", r"\eta>\alpha"),
        )):
            with self.subTest(label=label):
                self.assertIn(f'id="prop:rewrite-{label}"', part)
                self.assertIn(condition, part)
                self.assertIn(f'id="proof:rewrite-{label}"', supplement)
                self.assertIn(f'href="#prop:rewrite-{label}">{number}</a>', supplement)
        self.assertIn(r"g_{Y/N}=g_w=\gamma+\frac{\eta\omega_X}{1-\eta-\omega_X}(n+\gamma)", parts[1])
        self.assertIn(r"\frac{wN}{Y}=(1-\alpha)\omega_L>0", parts[1])
        self.assertIn(r"\eta\leq\alpha", section)
        self.assertIn('id="proof:rewrite-uncapped-unit-local"', supplement)

    def test_supplement_is_integrated_with_separate_provenance(self):
        seen = []
        source = web.flatten(ROOT / "online_appendix.tex", ROOT, seen)
        provenance = self.meta["supplement"]
        self.assertEqual(provenance["source_files"], [p.relative_to(ROOT).as_posix() for p in seen])
        self.assertEqual(provenance["source_sha256"], web.hashlib.sha256(source.encode("utf-8")).hexdigest())
        self.assertIn('id="additional-results"', self.content)
        self.assertIn('href="paper/online-appendix.pdf"', self.content)
        self.assertNotIn('href="#paper-', self.content)
        self.assertEqual(len([f for f in self.meta["figures"] if str(f["number"]).startswith("S")]), 21)
        self.assertIn('id="fig:rewrite-competitive-sigma15-revenue"', self.content)

    def test_relocated_proofs_and_numerical_details_are_supplementary(self):
        main = web.flatten(ROOT / "main_rewrite.tex", ROOT, [])
        supplement = web.flatten(ROOT / "online_appendix.tex", ROOT, [])
        headings = {item["id"]: item for item in self.meta["sections"]}
        for key, number in {"app:rewrite-additional-bounded-results": "S3",
                            "app:rewrite-uncapped-proofs": "S4",
                            "app:rewrite-numerical-details": "S5"}.items():
            with self.subTest(key=key):
                label = r"\label{" + key + "}"
                self.assertNotIn(label, main)
                self.assertIn(label, supplement)
                self.assertEqual(headings[key]["number"], number)
        self.assertIn("Additional proofs and simulations", self.content)
        self.assertEqual(self.content.count('id="ref-kierzenkashampine2001"'), 1)

    def test_main_paper_links_to_the_supplement_by_section_and_proof(self):
        main, supplement = self.content.split('id="additional-results"', 1)
        self.assertIn('href="https://oliverpardo1979.github.io/ai-growth-and-labor/paper/online-appendix.pdf"', main)
        self.assertEqual([h["number"] for h in self.meta["sections"]
                          if h["level"] == 1 and re.fullmatch("[A-Z]", h["number"])], ["A"])
        for key, number in {
            "app:rewrite-uncapped-details": "online appendix",
            "proof:rewrite-essential-good": "online appendix",
            "proof:rewrite-goods-output": "online appendix",
            "proof:rewrite-heterogeneous-wages": "online appendix",
            "app:rewrite-welfare-numerics": "S5.3",
        }.items():
            with self.subTest(key=key):
                self.assertNotIn(f'id="{key}"', main)
                self.assertIn(f'id="{key}"', supplement)
                text = main.split(f'href="#{key}">', 1)[1].split("</a>", 1)[0]
                if number == "online appendix":
                    self.assertEqual(text, number)
                elif number == "S5.3":
                    self.assertEqual(text, "consumption-equivalent variation")
                else:
                    self.assertIn(number, text.split())
        design = main.split('id="subsec:rewrite-rsi-activation"', 1)[1].split(
            'id="subsec:rewrite-rsi-dynamics"', 1)[0]
        self.assertIn('online-appendix.pdf">online appendix</a>', design)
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

    def test_growth_reversal_method_accompanies_the_supplementary_experiment(self):
        main = web.flatten(ROOT / "main_rewrite.tex", ROOT, [])
        supplement = web.flatten(ROOT / "online_appendix.tex", ROOT, [])
        label = r"\label{app:rewrite-growth-reversal-numerics}"
        self.assertNotIn(label, main)
        self.assertIn(label, supplement)
        self.assertNotIn(r"\ref{paper-app:rewrite-growth-reversal-numerics}", supplement)
        experiment = self.content.index('id="subsec:rewrite-monopoly-growth-reversal"')
        method = self.content.index('id="app:rewrite-growth-reversal-numerics"')
        self.assertGreater(method, experiment)
        self.assertIn('href="#app:rewrite-growth-reversal-numerics"', self.content)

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
        intro = self.content.index('Advances in artificial intelligence')
        self.assertLess(byline, note)
        self.assertLess(note, intro)
        self.assertEqual(self.content.count('href="mailto:pardoo@javeriana.edu.co"'), 1)
        for text in ("Work in Progress Seminar", "two anonymous referees", "solely responsible"):
            self.assertIn(text, self.content[note:intro])
        declaration = self.content.index("Declaration of AI use")
        references = self.content.index('id="references"')
        self.assertLess(self.content.index('id="proof:rewrite-complements-welfare"'), declaration)
        self.assertLess(references, self.content.index('id="app:rewrite-intermediate-goods"'))
        for text in ("OpenAI Codex", "Anthropic", "Claude"):
            self.assertIn(text, self.content[declaration:references])

    def test_textual_endpoints_and_replication_are_retained(self):
        for text in ("Advances in artificial intelligence", "Declaration of AI use",
                     "Accuracy and equilibrium checks", "Replication files", "Step 4. Reconstruction of nearby equilibria."):
            self.assertIn(text, self.content)
        self.assertIn("ref-romer1990", self.content)
        self.assertIn("Journal of Political Economy", self.content)


if __name__ == "__main__":
    unittest.main()
