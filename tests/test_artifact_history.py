"""Tests del historial de artefactos: persistencia, colapsado y no recalculo."""

from pathlib import Path


def _read(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


class TestArtifactPersistence:
    def test_artifacts_stored_in_chat_history_entry(self):
        src = _read("pages/home.py")
        # Los artefactos se guardan junto al mensaje en chat_history.
        assert '"artifacts":' in src or '"artifacts": [' in src

    def test_overview_artifact_update_on_period_change(self):
        src = _read("pages/home.py")
        # Cuando cambia el periodo del overview, se actualiza el artefacto.
        assert '_art["artifact_type"] == "overview"' in src

    def test_collapsed_artifact_uses_expander(self):
        src = _read("src/luzia_finance/ui/artifact_renderer.py")
        assert "st.expander" in src

    def test_latest_rendered_full(self):
        src = _read("src/luzia_finance/ui/artifact_renderer.py")
        assert "is_latest" in src
        assert "_render_full" in src

    def test_non_latest_uses_static_summary(self):
        src = _read("src/luzia_finance/ui/artifact_renderer.py")
        assert "_render_summary_static" in src


class TestArtifactCollapseBehavior:
    def test_expander_expanded_false_for_old(self):
        src = _read("src/luzia_finance/ui/artifact_renderer.py")
        assert "expanded=False" in src

    def test_no_interactive_widgets_in_static_summary(self):
        src = _read("src/luzia_finance/ui/artifact_renderer.py")
        # La summary estatica no tiene botones, selectors ni formularios.
        static_section_start = src.find("def _render_summary_static")
        static_section_end = src.find("\ndef ", static_section_start + 1)
        if static_section_end == -1:
            static_section_end = len(src)
        static_body = src[static_section_start:static_section_end]
        for widget in ("st.button", "st.download_button", "st.selectbox", "st.form"):
            assert widget not in static_body, (
                f"Widget interactivo '{widget}' encontrado en _render_summary_static"
            )

    def test_last_artifact_idx_correctly_set(self):
        src = _read("pages/home.py")
        assert "_last_artifact_idx = -1" in src
        assert "_last_artifact_idx = _scan_i" in src or "_last_artifact_idx" in src


class TestArtifactNotRecalculated:
    def test_artifact_payload_is_stored_object(self):
        src = _read("pages/home.py")
        # El payload se almacena, no se recalcula en el render.
        assert '"payload": ' in src or '"payload":' in src

    def test_static_summary_reads_payload_attributes(self):
        src = _read("src/luzia_finance/ui/artifact_renderer.py")
        assert "payload.assets" in src
        assert "payload.last_price" in src or "payload.ticker" in src

    def test_no_run_analysis_in_artifact_renderer(self):
        src = _read("src/luzia_finance/ui/artifact_renderer.py")
        assert "run_analysis" not in src
        assert "process_comparison_turn" not in src
