"""Tests del extractor de secciones 10-K."""


class TestHtmlToText:
    def test_removes_html_tags(self):
        from luzia_finance.sec_edgar.extractor import html_to_text

        html = "<p>Hello <b>world</b></p>"
        result = html_to_text(html)
        assert "<p>" not in result
        assert "<b>" not in result
        assert "Hello" in result
        assert "world" in result

    def test_removes_script_content(self):
        from luzia_finance.sec_edgar.extractor import html_to_text

        html = "<html><script>alert('x')</script><p>Content</p></html>"
        result = html_to_text(html)
        assert "alert" not in result
        assert "Content" in result

    def test_removes_style_content(self):
        from luzia_finance.sec_edgar.extractor import html_to_text

        html = "<html><style>.foo { color: red; }</style><p>Text</p></html>"
        result = html_to_text(html)
        assert "color" not in result
        assert "Text" in result

    def test_preserves_paragraph_text(self):
        from luzia_finance.sec_edgar.extractor import html_to_text

        html = "<p>Apple Inc. operates in consumer electronics.</p>"
        result = html_to_text(html)
        assert "Apple Inc." in result
        assert "consumer electronics" in result

    def test_collapses_excess_whitespace(self):
        from luzia_finance.sec_edgar.extractor import html_to_text

        html = "<p>Line one</p>\n\n\n\n<p>Line two</p>"
        result = html_to_text(html)
        assert "\n\n\n" not in result


class TestExtractSections:
    def _make_10k_html(self, include_sections=True) -> str:
        if not include_sections:
            return "<html><body><p>No sections here. Just some text.</p></body></html>"
        return """<html><body>
<p>FORM 10-K ANNUAL REPORT</p>
<p>Item 1. Business</p>
<p>Apple Inc. designs, manufactures and markets smartphones, personal computers and tablets.</p>
<p>Item 1A. Risk Factors</p>
<p>The company faces significant competition and macroeconomic risks.</p>
<p>Item 7. Management Discussion and Analysis</p>
<p>Net sales increased 2% to $391.0 billion compared to the prior year.</p>
<p>Item 7A. Quantitative Disclosures About Market Risk</p>
<p>The company is exposed to interest rate and foreign currency risk.</p>
</body></html>"""

    def test_returns_dict(self):
        from luzia_finance.sec_edgar.extractor import extract_sections

        result = extract_sections(self._make_10k_html())
        assert isinstance(result, dict)
        assert len(result) > 0

    def test_extracts_item_1(self):
        from luzia_finance.sec_edgar.extractor import extract_sections

        sections = extract_sections(self._make_10k_html())
        assert "Item 1" in sections

    def test_extracts_item_1a(self):
        from luzia_finance.sec_edgar.extractor import extract_sections

        sections = extract_sections(self._make_10k_html())
        assert "Item 1A" in sections

    def test_extracts_item_7(self):
        from luzia_finance.sec_edgar.extractor import extract_sections

        sections = extract_sections(self._make_10k_html())
        assert "Item 7" in sections

    def test_item_1_contains_business_text(self):
        from luzia_finance.sec_edgar.extractor import extract_sections

        sections = extract_sections(self._make_10k_html())
        assert "Apple Inc." in sections.get("Item 1", "")

    def test_item_1a_contains_risk_text(self):
        from luzia_finance.sec_edgar.extractor import extract_sections

        sections = extract_sections(self._make_10k_html())
        assert "competition" in sections.get("Item 1A", "")

    def test_fallback_to_full_document_when_no_sections(self):
        from luzia_finance.sec_edgar.extractor import extract_sections

        sections = extract_sections(self._make_10k_html(include_sections=False))
        assert "Full Document" in sections

    def test_fallback_full_document_has_content(self):
        from luzia_finance.sec_edgar.extractor import extract_sections

        html = (
            "<html><body><p>This is financial data with no sections.</p></body></html>"
        )
        sections = extract_sections(html)
        assert sections["Full Document"].strip() != ""

    def test_section_text_is_truncated_at_max(self):
        from luzia_finance.sec_edgar.extractor import (
            _MAX_SECTION_CHARS,
            extract_sections,
        )

        long_text = "word " * 100_000
        html = f"<html><body><p>Item 1. Business</p><p>{long_text}</p></body></html>"
        sections = extract_sections(html)
        for content in sections.values():
            assert len(content) <= _MAX_SECTION_CHARS
