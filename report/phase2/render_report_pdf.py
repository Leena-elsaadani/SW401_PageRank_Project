#!/usr/bin/env python3
"""Render the Phase 2 Markdown report and its referenced figures to a 4–6 page PDF.

Requires Matplotlib (listed in benchmarks/requirements.txt). The Markdown file
is the editable report source; figure assets remain in the experiment folders.
"""

from __future__ import annotations

import re
import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import image as mpimg
from matplotlib.axes import Axes
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "report/phase2/phase2_final_report.md"
OUTPUT = ROOT / "report/phase2/phase2_final_report.pdf"
PAGE_MIN = 4
PAGE_MAX = 6
PAGE_WIDTH_IN = 8.27
PAGE_HEIGHT_IN = 11.69
AXES_WIDTH = 0.85
AXES_HEIGHT = 0.89
FIGURE_MAX_HEIGHT = 0.24


def parse_report() -> list[tuple[str, Any]]:
    """Parse the small Markdown subset used by this report."""
    lines = SOURCE.read_text(encoding="utf-8").splitlines()
    blocks: list[tuple[str, Any]] = []
    paragraph: list[str] = []
    index = 0

    def flush_paragraph() -> None:
        if paragraph:
            value = " ".join(line.strip() for line in paragraph).strip()
            if value:
                blocks.append(("paragraph", value))
            paragraph.clear()

    while index < len(lines):
        line = lines[index].strip()
        if not line:
            flush_paragraph()
            index += 1
            continue

        image = re.fullmatch(r"!\[([^\]]*)\]\(([^)]+)\)", line)
        if image:
            flush_paragraph()
            image_path = (SOURCE.parent / image.group(2)).resolve()
            if not image_path.is_file():
                raise FileNotFoundError(image_path)
            blocks.append(("image", (image.group(1), image_path)))
            index += 1
            continue

        if line.startswith("|"):
            flush_paragraph()
            rows: list[list[str]] = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                cells = [cell.strip() for cell in lines[index].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", cell) for cell in cells):
                    rows.append(cells)
                index += 1
            blocks.append(("table", rows))
            continue

        if line.startswith("#"):
            flush_paragraph()
            level = len(line) - len(line.lstrip("#"))
            blocks.append((f"heading{level}", line[level:].strip()))
            index += 1
            continue

        paragraph.append(line)
        index += 1

    flush_paragraph()
    return blocks


def clean_inline(text: str) -> str:
    return text.replace("**", "").replace("`", "").replace("  ", " ")


@dataclass
class ReportRenderer:
    pdf: PdfPages
    page: int = 0
    figure: Figure | None = None
    axes: Axes | None = None
    y: float = 0.985

    def start_page(self) -> None:
        if self.axes is not None and self.figure is not None:
            self.axes.text(
                0.5,
                0.035,
                f"SW401 • Phase 2 • 12 December 2026                                      {self.page}",
                ha="center",
                va="center",
                fontsize=7,
                color="#666666",
                transform=self.axes.transAxes,
            )
            self.pdf.savefig(self.figure, bbox_inches="tight")
            plt.close(self.figure)

        self.page += 1
        self.figure = plt.figure(
            figsize=(PAGE_WIDTH_IN, PAGE_HEIGHT_IN), facecolor="white"
        )
        self.axes = self.figure.add_axes(
            [0.075, 0.06, AXES_WIDTH, AXES_HEIGHT]
        )
        self.axes.set_axis_off()
        self.y = 0.985
        self.axes.text(
            0.5,
            0.995,
            "SW401  |  PARALLEL AND DISTRIBUTED DATA PROCESSING",
            ha="center",
            va="top",
            fontsize=7,
            color="#68717c",
            transform=self.axes.transAxes,
        )

    def ensure_space(self, height: float) -> None:
        if self.y - height < 0.06:
            self.start_page()

    def add_text(
        self,
        value: str,
        *,
        fontsize: float = 7.8,
        weight: str = "normal",
        color: str = "#20262d",
        gap: float = 0.009,
    ) -> None:
        assert self.axes is not None
        value = clean_inline(value)
        wrap_width = 124 if fontsize >= 8 else 140
        wrapped = textwrap.wrap(
            value,
            width=wrap_width,
            break_long_words=False,
            break_on_hyphens=False,
        ) or [""]
        height = len(wrapped) * 0.0115 + gap
        self.ensure_space(height)
        self.axes.text(
            0,
            self.y,
            "\n".join(wrapped),
            ha="left",
            va="top",
            fontsize=fontsize,
            weight=weight,
            color=color,
            linespacing=1.28,
            transform=self.axes.transAxes,
        )
        self.y -= height

    def add_table(self, rows: list[list[str]]) -> None:
        assert self.axes is not None
        if not rows:
            return
        rows = [[clean_inline(cell) for cell in row] for row in rows]
        height = min(0.30, 0.030 * len(rows))
        self.ensure_space(height + 0.01)
        table = self.axes.table(
            cellText=rows[1:],
            colLabels=rows[0],
            cellLoc="left",
            colLoc="left",
            bbox=[0, self.y - height, 1, height],
        )
        table.auto_set_font_size(False)
        table.set_fontsize(5.9 if len(rows[0]) >= 7 else 6.6)
        for (row, _column), cell in table.get_celld().items():
            cell.set_edgecolor("#c5d0da")
            cell.set_linewidth(0.35)
            cell.PAD = 0.025
            if row == 0:
                cell.set_facecolor("#e6eef4")
                cell.set_text_props(weight="bold", color="#173b54")
            else:
                cell.set_facecolor("#fbfcfd" if row % 2 else "#f2f6f8")
        self.y -= height + 0.01

    def add_image(self, caption: str, path: Path) -> None:
        assert self.axes is not None
        image = mpimg.imread(path)
        pixel_height, pixel_width = image.shape[:2]
        aspect = pixel_width / pixel_height
        max_height = 0.33 if path.name == "phase2_dataflow.png" else FIGURE_MAX_HEIGHT
        axes_physical_aspect = (
            PAGE_HEIGHT_IN * AXES_HEIGHT / (PAGE_WIDTH_IN * AXES_WIDTH)
        )
        height = min(max_height, 0.86 / (aspect * axes_physical_aspect))
        width = height * aspect * axes_physical_aspect
        self.ensure_space(height + 0.035)
        left = (1 - width) / 2
        self.axes.imshow(
            image,
            extent=(left, left + width, self.y - height, self.y),
            aspect="auto",
            transform=self.axes.transAxes,
            zorder=2,
        )
        self.y -= height + 0.006
        self.add_text(caption, fontsize=6.8, color="#52616c", gap=0.006)

    def render(self, blocks: list[tuple[str, Any]]) -> None:
        self.start_page()
        for kind, value in blocks:
            if kind == "heading1" and value == "Distributed-Memory PageRank with MPI":
                assert self.axes is not None
                self.ensure_space(0.06)
                self.axes.text(
                    0,
                    self.y,
                    value,
                    ha="left",
                    va="top",
                    fontsize=19,
                    weight="bold",
                    color="#143a5a",
                    transform=self.axes.transAxes,
                )
                self.y -= 0.055
            elif kind == "heading1":
                self.add_text(value, fontsize=11.2, weight="bold", color="#174b70", gap=0.007)
                self.y -= 0.005
            elif kind == "heading2":
                self.add_text(value, fontsize=9.6, weight="bold", color="#1b5278", gap=0.004)
                self.y -= 0.004
            elif kind == "heading3":
                self.add_text(value, fontsize=8.8, weight="bold", color="#30495c", gap=0.002)
            elif kind == "paragraph":
                self.add_text(value)
            elif kind == "table":
                self.add_table(value)
            elif kind == "image":
                self.add_image(*value)

        assert self.figure is not None and self.axes is not None
        self.axes.text(
            0.5,
            0.035,
            f"SW401 • Phase 2 • 12 December 2026                                      {self.page}",
            ha="center",
            va="center",
            fontsize=7,
            color="#666666",
            transform=self.axes.transAxes,
        )
        self.pdf.savefig(self.figure, bbox_inches="tight")
        plt.close(self.figure)


def main() -> None:
    blocks = parse_report()
    metadata = {
        "Title": "Distributed-Memory PageRank with MPI — Phase 2",
        "Author": "SW401 Phase 2 project team",
        "Subject": "Implementation and performance evaluation",
    }
    with PdfPages(OUTPUT, metadata=metadata) as pdf:
        ReportRenderer(pdf).render(blocks)

    page_count = len(re.findall(rb"/Type\s*/Page\b", OUTPUT.read_bytes()))
    if not PAGE_MIN <= page_count <= PAGE_MAX:
        raise RuntimeError(f"Expected {PAGE_MIN}–{PAGE_MAX} pages; rendered {page_count}")
    figure_count = sum(kind == "image" for kind, _ in blocks)
    print(f"PDF: {OUTPUT} ({page_count} pages; {figure_count} figures)")


if __name__ == "__main__":
    main()
