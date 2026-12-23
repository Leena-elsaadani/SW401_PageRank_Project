#!/usr/bin/env python3
"""Render the integrated SW401 Markdown report and local figures to PDF.

Requires Matplotlib (listed in benchmarks/requirements.txt). The Markdown file
is the editable report source; figure assets remain in the experiment folders.
"""

from __future__ import annotations

import re
import argparse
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


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "report/FINAL_INTEGRATED_REPORT.md"
OUTPUT = ROOT / "report/FINAL_INTEGRATED_REPORT.pdf"
PAGE_MIN = 1
PAGE_MAX = 100
PAGE_WIDTH_IN = 8.27
PAGE_HEIGHT_IN = 11.69
AXES_WIDTH = 0.85
AXES_HEIGHT = 0.89
FIGURE_MAX_HEIGHT = 0.30


def parse_report(source: Path | None = None) -> list[tuple[str, Any]]:
    """Parse the small Markdown subset used by this report."""
    source = source or SOURCE
    lines = source.read_text(encoding="utf-8").splitlines()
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

        if line.startswith("```"):
            flush_paragraph()
            code: list[str] = []
            index += 1
            while index < len(lines) and not lines[index].strip().startswith("```"):
                code.append(lines[index].rstrip())
                index += 1
            if index == len(lines):
                raise ValueError("Unclosed fenced code block in report Markdown")
            blocks.append(("code", "\n".join(code)))
            index += 1
            continue

        if line == "$$":
            flush_paragraph()
            expression: list[str] = []
            index += 1
            while index < len(lines) and lines[index].strip() != "$$":
                expression.append(lines[index].strip())
                index += 1
            if index == len(lines):
                raise ValueError("Unclosed display equation in report Markdown")
            blocks.append(("equation", " ".join(expression)))
            index += 1
            continue

        equation = re.fullmatch(r"\$\$(.+)\$\$", line)
        if equation:
            flush_paragraph()
            blocks.append(("equation", equation.group(1)))
            index += 1
            continue

        image = re.fullmatch(r"!\[([^\]]*)\]\(([^)]+)\)", line)
        if image:
            flush_paragraph()
            image_path = (source.parent / image.group(2)).resolve()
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

        if line.startswith(">"):
            flush_paragraph()
            blocks.append(("quote", line.lstrip("> ")))
            index += 1
            continue

        if re.match(r"^(?:[-*+] |\d+[.)] )", line):
            flush_paragraph()
            items: list[str] = []
            while index < len(lines) and re.match(r"^\s*(?:[-*+] |\d+[.)] )", lines[index]):
                items.append(re.sub(r"^\s*(?:[-*+] |\d+[.)] )", "", lines[index].strip()))
                index += 1
            blocks.append(("list", items))
            continue

        paragraph.append(line)
        index += 1

    flush_paragraph()
    return blocks


def clean_inline(text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1 (\2)", text)
    text = text.replace("**", "").replace("__", "").replace("`", "")
    return text.replace("  ", " ")


@dataclass
class ReportRenderer:
    pdf: PdfPages
    preview_dir: Path | None = None
    page: int = 0
    figure: Figure | None = None
    axes: Axes | None = None
    y: float = 0.985

    def save_current_page(self) -> None:
        if self.axes is None or self.figure is None:
            return
        self.axes.text(
            0.5,
            0.035,
            f"SW401 • Integrated Project Report                                      {self.page}",
            ha="center",
            va="center",
            fontsize=7,
            color="#666666",
            transform=self.axes.transAxes,
        )
        self.pdf.savefig(self.figure, bbox_inches="tight")
        if self.preview_dir is not None:
            self.preview_dir.mkdir(parents=True, exist_ok=True)
            self.figure.savefig(self.preview_dir / f"page-{self.page:02d}.png", dpi=110,
                                bbox_inches="tight")
        plt.close(self.figure)

    def start_page(self) -> None:
        if self.axes is not None and self.figure is not None:
            self.save_current_page()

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

    def add_code(self, value: str) -> None:
        assert self.axes is not None
        lines: list[str] = []
        for source_line in value.splitlines() or [""]:
            source_line = source_line.expandtabs(4)
            lines.extend(textwrap.wrap(source_line, width=118,
                                       break_long_words=False,
                                       break_on_hyphens=False) or [""])
        height = len(lines) * 0.0135 + 0.018
        self.ensure_space(height)
        self.axes.text(0.01, self.y, "\n".join(lines), ha="left", va="top",
                       fontsize=6.4, family="monospace", color="#172b3a",
                       linespacing=1.25,
                       bbox={"boxstyle": "round,pad=0.3", "facecolor": "#f2f5f7",
                             "edgecolor": "#d2dce3", "linewidth": 0.5},
                       transform=self.axes.transAxes)
        self.y -= height

    def add_table(self, rows: list[list[str]]) -> None:
        assert self.axes is not None
        if not rows:
            return
        rows = [[clean_inline(cell) for cell in row] for row in rows]
        header, body = rows[0], rows[1:]
        if not body:
            self.add_text(" | ".join(header), fontsize=7.0, weight="bold", color="#173b54")
            return
        wrap_width = max(16, 112 // len(header))
        while body:
            assert self.axes is not None
            if self.y < 0.17:
                self.start_page()
                continue
            chunk: list[list[str]] = []
            row_lines: list[int] = []
            available_height = min(0.46, self.y - 0.09)
            used_height = 0.0
            formatted_header = [textwrap.fill(cell, wrap_width) for cell in header]
            header_lines = max(cell.count("\n") + 1 for cell in formatted_header)
            header_height = 0.026 * header_lines + 0.010
            used_height += header_height
            for row in body:
                formatted = [textwrap.fill(cell, wrap_width) for cell in row]
                line_count = max(cell.count("\n") + 1 for cell in formatted)
                row_height = 0.026 * line_count + 0.010
                if chunk and used_height + row_height > available_height:
                    break
                chunk.append(formatted)
                row_lines.append(line_count)
                used_height += row_height
            if not chunk:
                self.start_page()
                continue
            visible = [formatted_header, *chunk]
            line_counts = [header_lines, *row_lines]
            total_lines = sum(line_counts)
            table_height = used_height
            table = self.axes.table(cellText=visible[1:], colLabels=visible[0],
                                    cellLoc="left", colLoc="left",
                                    bbox=[0, self.y - table_height, 1, table_height])
            table.auto_set_font_size(False)
            table.set_fontsize(5.8 if len(header) >= 7 else 6.1)
            for (row, _column), cell in table.get_celld().items():
                cell.set_edgecolor("#c5d0da")
                cell.set_linewidth(0.35)
                cell.PAD = 0.025
                if row < len(line_counts):
                    cell.set_height(table_height * line_counts[row] / total_lines)
                if row == 0:
                    cell.set_facecolor("#e6eef4")
                    cell.set_text_props(weight="bold", color="#173b54")
                else:
                    cell.set_facecolor("#fbfcfd" if row % 2 else "#f2f6f8")
            self.y -= table_height + 0.012
            body = body[len(chunk):]
            if body and self.y < 0.25:
                self.start_page()

    def add_image(self, caption: str, path: Path) -> None:
        assert self.axes is not None
        image = mpimg.imread(path)
        pixel_height, pixel_width = image.shape[:2]
        aspect = pixel_width / pixel_height
        if path.name in {"tcp_query_tests.png", "topk_integration_tests.png",
                         "topk_localjobrunner_output.png"}:
            max_height = 0.42
        elif path.name == "phase2_dataflow.png":
            max_height = 0.26
        else:
            max_height = FIGURE_MAX_HEIGHT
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
            if kind == "heading1" and self.page == 1:
                assert self.axes is not None
                self.ensure_space(0.06)
                self.axes.text(
                    0,
                    self.y,
                    value,
                    ha="left",
                    va="top",
                    fontsize=23,
                    weight="bold",
                    color="#143a5a",
                    transform=self.axes.transAxes,
                )
                self.y -= 0.075
            elif kind == "heading2" and value.lower().startswith("abstract") and self.page == 1:
                self.start_page()
                self.add_text(value, fontsize=12, weight="bold", color="#174b70", gap=0.01)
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
            elif kind == "quote":
                self.add_text(value, fontsize=7.4, color="#465a6b", gap=0.012)
            elif kind == "list":
                for item in value:
                    self.add_text("• " + item, fontsize=7.7, gap=0.004)
            elif kind == "code":
                self.add_code(value)
            elif kind == "equation":
                assert self.axes is not None
                self.ensure_space(0.045)
                self.axes.text(0.5, self.y, f"${value}$", ha="center",
                               va="top", fontsize=10, color="#183a53",
                               transform=self.axes.transAxes)
                self.y -= 0.05
            elif kind == "table":
                self.add_table(value)
            elif kind == "image":
                self.add_image(*value)

        self.save_current_page()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=SOURCE,
                        help="Markdown source (default: FINAL_INTEGRATED_REPORT.md)")
    parser.add_argument("--output", type=Path, default=OUTPUT,
                        help="output PDF path (default: FINAL_INTEGRATED_REPORT.pdf)")
    parser.add_argument("--preview-dir", type=Path,
                        help="also save per-page PNG previews here for visual review")
    args = parser.parse_args()
    source = args.source.resolve()
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    blocks = parse_report(source)
    metadata = {
        "Title": "SW401 Integrated Project: Parallel and Distributed PageRank",
        "Author": "SW401 project team",
        "Subject": "Sequential, OpenMP, MPI, Hadoop Streaming and optional bonuses",
    }
    with PdfPages(output, metadata=metadata) as pdf:
        ReportRenderer(pdf, preview_dir=args.preview_dir).render(blocks)

    page_count = len(re.findall(rb"/Type\s*/Page\b", output.read_bytes()))
    if not PAGE_MIN <= page_count <= PAGE_MAX:
        raise RuntimeError(f"Expected {PAGE_MIN}–{PAGE_MAX} pages; rendered {page_count}")
    figure_count = sum(kind == "image" for kind, _ in blocks)
    print(f"PDF: {output} ({page_count} pages; {figure_count} figures)")


if __name__ == "__main__":
    main()
