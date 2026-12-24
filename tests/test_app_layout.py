"""Tests for layout mode cycling in SnakeseeApp."""

from pathlib import Path

import pytest
from textual.widgets import DataTable

from snakesee.tui.app import LayoutMode
from snakesee.tui.app import SnakeseeApp


async def test_tab_cycles_layout(snakemake_dir: Path, tmp_path: Path) -> None:
    """Pressing Tab cycles to the next LayoutMode and updates the CSS class."""
    app = SnakeseeApp(workflow_dir=tmp_path)
    async with app.run_test() as pilot:
        modes = list(LayoutMode)
        initial_idx = modes.index(app.layout_mode)
        await pilot.press("tab")
        await pilot.pause()
        new_idx = modes.index(app.layout_mode)
        assert new_idx == (initial_idx + 1) % len(modes)
        assert app.has_class(f"-{app.layout_mode.value}")
        await pilot.press("q")


async def test_layout_initial_class(snakemake_dir: Path, tmp_path: Path) -> None:
    """The CSS class for the initial layout mode is set on mount."""
    app = SnakeseeApp(workflow_dir=tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        assert app.has_class(f"-{app.layout_mode.value}")
        await pilot.press("q")


async def test_tab_full_cycle(snakemake_dir: Path, tmp_path: Path) -> None:
    """N tab presses cycle back to the original mode where N = len(LayoutMode)."""
    app = SnakeseeApp(workflow_dir=tmp_path)
    async with app.run_test() as pilot:
        original = app.layout_mode
        for _ in range(len(LayoutMode)):
            await pilot.press("tab")
            await pilot.pause()
        assert app.layout_mode == original
        await pilot.press("q")


@pytest.mark.parametrize("size", [(80, 24), (171, 58)])
async def test_full_layout_shows_every_table(
    snakemake_dir: Path, tmp_path: Path, size: tuple[int, int]
) -> None:
    """Both table rows fit inside the body, and every table has a title."""
    app = SnakeseeApp(workflow_dir=tmp_path)
    async with app.run_test(size=size) as pilot:
        await pilot.pause()
        body = app.query_one("#body").region
        for table in app.query(DataTable):
            assert table.region.height > 0
            assert body.contains_region(table.region), f"#{table.id} is off screen"
            assert table.border_title
        await pilot.press("q")


async def test_pending_title_marks_estimates(snakemake_dir: Path, tmp_path: Path) -> None:
    """The pending title says "estimated" only without Snakemake's own job counts."""
    app = SnakeseeApp(workflow_dir=tmp_path)
    async with app.run_test() as pilot:
        await pilot.pause()
        pending = app.query_one("#pending", DataTable)
        assert app._data._estimator is not None
        app._data._estimator.expected_job_counts = None
        app._refresh_panels()
        assert pending.border_title == "Pending (estimated)"
        app._data._estimator.expected_job_counts = {"align": 2}
        app._refresh_panels()
        assert pending.border_title == "Pending"
        await pilot.press("q")
