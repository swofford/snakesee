"""Tests for layout mode cycling in SnakeseeApp."""

from pathlib import Path
from unittest.mock import patch

import pytest
from textual.widgets import DataTable

from snakesee.models import RuleTimingStats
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


def _many_stats(count: int = 60) -> list[RuleTimingStats]:
    """Build timing statistics for ``count`` rules."""
    return [RuleTimingStats(rule=f"rule_{i}", durations=[10.0, 20.0 + i]) for i in range(count)]


@pytest.mark.parametrize("size", [(80, 24), (171, 58)])
async def test_stats_is_full_width_bottom_row(
    snakemake_dir: Path, tmp_path: Path, size: tuple[int, int]
) -> None:
    """Rule Statistics spans the body below the other tables."""
    app = SnakeseeApp(workflow_dir=tmp_path)
    async with app.run_test(size=size) as pilot:
        await pilot.pause()
        stats = app.query_one("#stats").region
        assert stats.width == app.query_one("#body").region.width
        assert stats.y >= app.query_one("#right").region.bottom
        await pilot.press("q")


async def test_stats_layout_shows_only_stats(snakemake_dir: Path, tmp_path: Path) -> None:
    """The stats layout shows and focuses one table; leaving it restores the focus."""
    app = SnakeseeApp(workflow_dir=tmp_path)
    async with app.run_test() as pilot:
        await pilot.press("tab")
        await pilot.pause()
        assert app.layout_mode == LayoutMode.STATS
        assert [table.id for table in app.query(DataTable) if table.region.height > 0] == ["stats"]
        assert app.focused is app.query_one("#stats")
        await pilot.press("tab")
        await pilot.pause()
        assert app.focused is app.query_one("#running")
        await pilot.press("q")


async def test_stats_layout_keeps_filter_focus(snakemake_dir: Path, tmp_path: Path) -> None:
    """Changing the layout does not take the focus from an open filter box."""
    app = SnakeseeApp(workflow_dir=tmp_path)
    async with app.run_test() as pilot:
        await pilot.press("slash", "tab")
        await pilot.pause()
        assert app.layout_mode == LayoutMode.STATS
        assert app.focused is app.query_one("#filter")


async def test_columns_spread_with_width(snakemake_dir: Path, tmp_path: Path) -> None:
    """Rule names keep 24 characters, and widening adds space between all columns."""
    app = SnakeseeApp(workflow_dir=tmp_path)
    async with app.run_test(size=(120, 40)) as pilot:
        await app.workers.wait_for_complete()
        with patch.object(app._data, "get_filtered_stats", return_value=_many_stats()):
            app._refresh_panels()
            await pilot.pause()
            table = app.query_one("#stats", DataTable)
            before = [column.width for column in table.columns.values()]
            assert before[0] == 24
            assert table.virtual_size.width == table.scrollable_content_region.width
            await pilot.resize_terminal(155, 40)
            await pilot.pause()
            after = [column.width for column in table.columns.values()]
            # 35 more characters, divided over the 7 gaps
            assert after == [24, *(width + 5 for width in before[1:])]
            assert table.virtual_size.width == table.scrollable_content_region.width
            assert table.row_count == 60


async def test_rule_width_in_every_table(snakemake_dir: Path, tmp_path: Path) -> None:
    """Each Rule column has room for 24 characters, and each table is filled exactly."""
    app = SnakeseeApp(workflow_dir=tmp_path)
    async with app.run_test(size=(180, 40)) as pilot:
        await app.workers.wait_for_complete()
        await pilot.pause()
        for table in app.query(DataTable):
            assert table.virtual_size.width == table.scrollable_content_region.width
            for column in table.columns.values():
                if str(column.label) == "Rule":
                    assert column.width >= 24


async def test_rule_width_yields_and_grows(snakemake_dir: Path, tmp_path: Path) -> None:
    """The Rule column shrinks before others are cut off, and never truncates a name."""
    app = SnakeseeApp(workflow_dir=tmp_path)
    async with app.run_test(size=(80, 24)) as pilot:
        await app.workers.wait_for_complete()
        with patch.object(app._data, "get_inferred_pending_rules") as pending:
            table = app.query_one("#pending", DataTable)
            for rule in ("align", "a_rule_name_that_is_longer_than_24"):
                pending.return_value = {rule: 2}
                app._refresh_panels()
                await pilot.pause()
                widths = [column.width for column in table.columns.values()]
                assert widths[0] >= len(rule)
                fits = table.virtual_size.width <= table.scrollable_content_region.width
                assert fits == (rule == "align")


async def test_refresh_keeps_scroll_and_cursor(snakemake_dir: Path, tmp_path: Path) -> None:
    """A refresh keeps the scroll position, even with the cursor out of view."""
    app = SnakeseeApp(workflow_dir=tmp_path)
    async with app.run_test(size=(120, 40)) as pilot:
        await app.workers.wait_for_complete()
        with patch.object(app._data, "get_filtered_stats", return_value=_many_stats()) as stats:
            app._refresh_panels()
            await pilot.pause()
            table = app.query_one("#stats", DataTable)
            assert table.show_vertical_scrollbar
            table.move_cursor(row=5)
            await pilot.pause()
            table.scroll_to(y=30, animate=False)
            await pilot.pause()
            assert table.scroll_y == 30
            for _ in range(3):
                app._refresh_panels()
                await pilot.pause()
                assert (table.scroll_y, table.cursor_row) == (30, 5)
            # With fewer rows, both are limited to what is left
            stats.return_value = _many_stats(3)
            app._refresh_panels()
            await pilot.pause()
            assert (table.scroll_y, table.cursor_row) == (0, 2)
