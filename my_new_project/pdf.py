"""
📊 BACKTEST PDF REPORT GENERATOR  v2.0
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Professional dark-themed PDF report with PIXEL-PERFECT layout.
Uses direct canvas drawing so nothing scatters or overflows.

LAYOUT:
  Page 1 → Header + 5 KPI cards + Equity chart + Drawdown + Quick stats
  Page 2 → Monthly returns + Donut + P&L histogram + Metrics table
  Page 3 → Full trade log table
  Page 4 → AI Decision log (only if decision_log supplied)

HOW TO USE:
    from backtest_report import BacktestReportGenerator

    results  = engine.run(data, strategy)
    reporter = BacktestReportGenerator()
    reporter.generate(
        results       = results,
        strategy_name = "GeminiAI Swing Trader",
        symbol        = "EURUSD",
        decision_log  = ai_strategy.get_decision_log(),
    )
"""

import io
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import pandas as pd

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas as rl_canvas


# ============================================================================
# COLOUR PALETTE
# ============================================================================
C_BG    = colors.HexColor("#0D1117")
C_CARD  = colors.HexColor("#161B22")
C_CARD2 = colors.HexColor("#1A2332")
C_BORDER= colors.HexColor("#21262D")
C_FAINT = colors.HexColor("#30363D")
C_GREEN = colors.HexColor("#00E676")
C_RED   = colors.HexColor("#FF5252")
C_YELLOW= colors.HexColor("#FFD600")
C_CYAN  = colors.HexColor("#18FFFF")
C_TEXT  = colors.HexColor("#E6EDF3")
C_MUTED = colors.HexColor("#8B949E")

M_BG    = "#0D1117"
M_GREEN = "#00E676"
M_RED   = "#FF5252"
M_GRID  = "#21262D"
M_TEXT  = "#8B949E"
M_CYAN  = "#18FFFF"

PAGE_W, PAGE_H = A4
MAR_L  = 14*mm
MAR_R  = 14*mm
MAR_T  = 14*mm
MAR_B  = 14*mm
INNER_W = PAGE_W - MAR_L - MAR_R


# ============================================================================
# MATPLOTLIB CHART BUILDERS  — each returns io.BytesIO
# ============================================================================

def _fig_bytes(fig) -> io.BytesIO:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight",
                facecolor=M_BG, edgecolor="none")
    buf.seek(0)
    plt.close(fig)
    return buf


def chart_equity(equity_df: pd.DataFrame) -> io.BytesIO:
    fig, ax = plt.subplots(figsize=(11, 2.6), facecolor=M_BG)
    ax.set_facecolor(M_BG)
    eq = equity_df["total_equity"].values
    xs = range(len(eq))
    ax.plot(xs, eq, color=M_GREEN, linewidth=1.5, zorder=3)
    ax.fill_between(xs, eq, eq.min(), alpha=0.10, color=M_GREEN)
    ax.axhline(eq[0], color=M_TEXT, linewidth=0.5, linestyle="--", alpha=0.4)
    ax.set_ylabel("Equity ($)", color=M_TEXT, fontsize=7)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"${v:,.0f}"))
    ax.tick_params(colors=M_TEXT, labelsize=6, length=2)
    ax.set_xlim(0, max(len(eq) - 1, 1))
    ax.set_xticklabels([])
    for sp in ax.spines.values():
        sp.set_edgecolor(M_GRID)
    ax.grid(True, color=M_GRID, linewidth=0.4, alpha=0.7)
    peak = int(np.argmax(eq))
    ax.annotate(f"  Peak ${eq[peak]:,.0f}", xy=(peak, eq[peak]),
                color=M_GREEN, fontsize=6, alpha=0.9)
    fig.tight_layout(pad=0.4)
    return _fig_bytes(fig)


def chart_drawdown(equity_df: pd.DataFrame) -> io.BytesIO:
    fig, ax = plt.subplots(figsize=(11, 1.5), facecolor=M_BG)
    ax.set_facecolor(M_BG)
    eq  = equity_df["total_equity"].values
    cm  = np.maximum.accumulate(eq)
    dd  = (eq - cm) / cm * 100
    xs  = range(len(dd))
    ax.fill_between(xs, dd, 0, color=M_RED, alpha=0.40)
    ax.plot(xs, dd, color=M_RED, linewidth=0.8)
    ax.set_ylabel("DD %", color=M_TEXT, fontsize=7)
    ax.tick_params(colors=M_TEXT, labelsize=6, length=2)
    ax.set_xlim(0, max(len(dd) - 1, 1))
    ax.set_xticklabels([])
    for sp in ax.spines.values():
        sp.set_edgecolor(M_GRID)
    ax.grid(True, color=M_GRID, linewidth=0.3, alpha=0.6, axis="y")
    fig.tight_layout(pad=0.4)
    return _fig_bytes(fig)


def chart_monthly(equity_df: pd.DataFrame) -> Optional[io.BytesIO]:
    try:
        eq = equity_df["total_equity"].copy()
        if not isinstance(eq.index[0], (datetime, pd.Timestamp)):
            return None
        monthly = eq.resample("ME").last().pct_change().dropna() * 100
        if len(monthly) < 2:
            return None
        fig, ax = plt.subplots(figsize=(6.5, 2.2), facecolor=M_BG)
        ax.set_facecolor(M_BG)
        bar_c = [M_GREEN if v >= 0 else M_RED for v in monthly.values]
        ax.bar(range(len(monthly)), monthly.values, color=bar_c, alpha=0.85, width=0.6)
        ax.axhline(0, color=M_TEXT, linewidth=0.5, alpha=0.4)
        ax.set_xticks(range(len(monthly)))
        ax.set_xticklabels([d.strftime("%b %y") for d in monthly.index],
                           rotation=45, ha="right", fontsize=5.5, color=M_TEXT)
        ax.set_ylabel("Return %", color=M_TEXT, fontsize=7)
        ax.set_title("Monthly Returns", color=M_TEXT, fontsize=8, pad=5)
        ax.tick_params(colors=M_TEXT, labelsize=6, length=2)
        for sp in ax.spines.values():
            sp.set_edgecolor(M_GRID)
        ax.grid(True, color=M_GRID, linewidth=0.3, alpha=0.6, axis="y")
        fig.tight_layout(pad=0.5)
        return _fig_bytes(fig)
    except Exception:
        return None


def chart_donut(wins: int, losses: int) -> io.BytesIO:
    fig, ax = plt.subplots(figsize=(3.0, 2.5), facecolor=M_BG)
    ax.set_facecolor(M_BG)
    total = max(wins + losses, 1)
    wedges, _ = ax.pie(
        [wins, losses], colors=[M_GREEN, M_RED], startangle=90,
        wedgeprops=dict(width=0.48, edgecolor=M_BG, linewidth=2)
    )
    ax.text(0,  0.08, f"{wins/total*100:.1f}%", ha="center", va="center",
            fontsize=13, color=M_GREEN, fontweight="bold")
    ax.text(0, -0.25, "Win Rate", ha="center", va="center",
            fontsize=7, color=M_TEXT)
    handles = [mpatches.Patch(color=M_GREEN, label=f"Wins ({wins})"),
               mpatches.Patch(color=M_RED,   label=f"Losses ({losses})")]
    ax.legend(handles=handles, fontsize=6, facecolor=M_BG, labelcolor=M_TEXT,
              framealpha=0.3, loc="lower center", bbox_to_anchor=(0.5, -0.08))
    ax.set_title("Win / Loss", color=M_TEXT, fontsize=8, pad=3)
    fig.tight_layout(pad=0.3)
    return _fig_bytes(fig)


def chart_pnl_hist(trades) -> Optional[io.BytesIO]:
    if not trades:
        return None
    pnls  = [t.pnl for t in trades]
    wins  = [p for p in pnls if p >= 0]
    loses = [p for p in pnls if p < 0]
    fig, ax = plt.subplots(figsize=(6.5, 2.5), facecolor=M_BG)
    ax.set_facecolor(M_BG)
    if wins:
        ax.hist(wins,  bins=15, color=M_GREEN, alpha=0.75,
                label="Wins",   edgecolor="none")
    if loses:
        ax.hist(loses, bins=15, color=M_RED,   alpha=0.75,
                label="Losses", edgecolor="none")
    ax.axvline(0, color=M_TEXT, linewidth=0.7, linestyle="--", alpha=0.5)
    ax.set_xlabel("P&L ($)", color=M_TEXT, fontsize=7)
    ax.set_ylabel("Trades",  color=M_TEXT, fontsize=7)
    ax.set_title("P&L Distribution", color=M_TEXT, fontsize=8, pad=5)
    ax.tick_params(colors=M_TEXT, labelsize=6, length=2)
    ax.legend(fontsize=6, facecolor=M_BG, labelcolor=M_TEXT, framealpha=0.3)
    for sp in ax.spines.values():
        sp.set_edgecolor(M_GRID)
    ax.grid(True, color=M_GRID, linewidth=0.3, alpha=0.6)
    fig.tight_layout(pad=0.5)
    return _fig_bytes(fig)


# ============================================================================
# CANVAS DRAWING PRIMITIVES
# ============================================================================

def _rect(c, x, y, w, h, fill=None, stroke=C_BORDER, sw=0.4, r=2):
    if fill:
        c.setFillColor(fill)
    c.setStrokeColor(stroke)
    c.setLineWidth(sw)
    c.roundRect(x, y, w, h, r, fill=1 if fill else 0, stroke=1)


def _text(c, x, y, txt, size=7, color=C_TEXT, bold=False, align="left"):
    font = "Helvetica-Bold" if bold else "Helvetica"
    c.setFont(font, size)
    c.setFillColor(color)
    if align == "center":
        c.drawCentredString(x, y, str(txt))
    elif align == "right":
        c.drawRightString(x, y, str(txt))
    else:
        c.drawString(x, y, str(txt))


def _hline(c, x, y, w, color=C_BORDER, t=0.4):
    c.setStrokeColor(color)
    c.setLineWidth(t)
    c.line(x, y, x + w, y)


def _img(c, buf: io.BytesIO, x, y, w, h):
    buf.seek(0)
    c.drawImage(ImageReader(buf), x, y, width=w, height=h,
                preserveAspectRatio=False, mask="auto")


def _page_bg(c):
    c.setFillColor(C_BG)
    c.rect(0, 0, PAGE_W, PAGE_H, fill=1, stroke=0)


def _footer(c, page_num, total_pages, name):
    fh = 9*mm
    c.setFillColor(C_CARD)
    c.rect(0, 0, PAGE_W, fh, fill=1, stroke=0)
    _hline(c, 0, fh, PAGE_W, color=C_BORDER, t=0.5)
    _text(c, MAR_L, 3*mm,
          f"AI Backtesting Engine v3.1  ·  {name}",
          size=6, color=C_MUTED)
    _text(c, PAGE_W - MAR_R, 3*mm,
          f"Page {page_num} of {total_pages}  ·  {datetime.now().strftime('%Y-%m-%d %H:%M')}",
          size=6, color=C_MUTED, align="right")


def _section(c, x, y, label) -> float:
    """Draw section label + divider. Returns y just below divider."""
    _text(c, x, y, label, size=7.5, color=C_CYAN, bold=True)
    _hline(c, x, y - 2*mm, INNER_W, color=C_FAINT, t=0.4)
    return y - 4*mm


# ============================================================================
# MAIN CLASS
# ============================================================================

class BacktestReportGenerator:
    """
    Pixel-perfect dark PDF report from BacktestEngine results.

    Usage:
        reporter = BacktestReportGenerator(output_dir="reports")
        reporter.generate(
            results       = engine.run(data, strategy),
            strategy_name = "GeminiAI Swing",
            symbol        = "EURUSD",
            decision_log  = ai_strategy.get_decision_log(),
        )
    """

    def __init__(self, output_dir: str = "backtest_reports"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate(
        self,
        results:       Dict,
        strategy_name: str                    = "Strategy",
        symbol:        str                    = "UNKNOWN",
        decision_log:  Optional[pd.DataFrame] = None,
        filename:      Optional[str]           = None,
    ) -> str:
        metrics   = results.get("metrics", {})
        trades    = results.get("trades", [])
        equity_df = results.get("equity_curve", pd.DataFrame())
        timeframe = results.get("timeframe", "Unknown")

        has_dl  = decision_log is not None and not decision_log.empty
        n_pages = 4 if has_dl else 3

        if filename is None:
            safe     = strategy_name.replace(" ", "_").replace("/", "-")
            ts       = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"backtest_{safe}_{symbol}_{ts}.pdf"

        pdf_path = str(self.output_dir / filename)
        c = rl_canvas.Canvas(pdf_path, pagesize=A4)

        # Pre-build all charts once
        eq_buf = chart_equity(equity_df)   if not equity_df.empty else None
        dd_buf = chart_drawdown(equity_df) if not equity_df.empty else None
        mn_buf = chart_monthly(equity_df)  if not equity_df.empty else None
        dn_buf = chart_donut(metrics.get("winning_trades", 0),
                             metrics.get("losing_trades",  0))
        ph_buf = chart_pnl_hist(trades)

        self._page1(c, metrics, eq_buf, dd_buf,
                    strategy_name, symbol, timeframe, n_pages)
        c.showPage()

        self._page2(c, metrics, mn_buf, dn_buf, ph_buf, n_pages, strategy_name)
        c.showPage()

        self._page3(c, trades, n_pages, strategy_name)

        if has_dl:
            c.showPage()
            self._page4(c, decision_log, n_pages, strategy_name)

        c.save()
        print(f"✅ PDF report saved → {pdf_path}")
        return pdf_path

    # ── PAGE 1: Header / KPIs / Equity / Drawdown / Quick stats ──────────

    def _page1(self, c, metrics, eq_buf, dd_buf,
               strategy_name, symbol, timeframe, n_pages):
        _page_bg(c)
        _footer(c, 1, n_pages, strategy_name)

        y = PAGE_H - MAR_T

        # ── Header bar ──
        hdr_h = 20*mm
        _rect(c, MAR_L, y - hdr_h, INNER_W, hdr_h, fill=C_CARD2, stroke=C_BORDER, sw=0.5)
        _text(c, MAR_L + 5*mm, y - 7*mm,
              "BACKTEST REPORT", size=13, color=C_TEXT, bold=True)
        _text(c, MAR_L + 5*mm, y - 13*mm,
              f"{strategy_name}  ·  {symbol}  ·  {timeframe}",
              size=7.5, color=C_MUTED)
        ret     = metrics.get("total_return", 0)
        ret_c   = C_GREEN if ret >= 0 else C_RED
        sign    = "+" if ret >= 0 else ""
        _text(c, PAGE_W - MAR_R - 5*mm, y - 7*mm,
              f"{sign}{ret:.2f}%  Total Return",
              size=10, color=ret_c, bold=True, align="right")
        _text(c, PAGE_W - MAR_R - 5*mm, y - 13*mm,
              f"Win Rate  {metrics.get('win_rate', 0):.1f}%",
              size=7.5, color=C_MUTED, align="right")
        y -= hdr_h + 3*mm

        # ── 5 KPI cards ──
        kpi_h = 17*mm
        gap   = 2*mm
        kw    = (INNER_W - 4*gap) / 5
        sr    = metrics.get("sharpe_ratio", 0)
        pf    = metrics.get("profit_factor", 0)
        kpis  = [
            ("Total Return",
             f"{sign}{ret:.2f}%",
             C_GREEN if ret >= 0 else C_RED),
            ("Sharpe Ratio",
             f"{sr:.3f}",
             C_GREEN if sr >= 1 else C_YELLOW),
            ("Max Drawdown",
             f"{metrics.get('max_drawdown', 0):.2f}%",
             C_RED),
            ("Win Rate",
             f"{metrics.get('win_rate', 0):.1f}%",
             C_CYAN),
            ("Profit Factor",
             f"{pf:.2f}",
             C_GREEN if pf >= 1.5 else C_YELLOW),
        ]
        for i, (lbl, val, col) in enumerate(kpis):
            kx = MAR_L + i * (kw + gap)
            _rect(c, kx, y - kpi_h, kw, kpi_h, fill=C_CARD, stroke=C_BORDER)
            _text(c, kx + kw/2, y - kpi_h*0.45,
                  val, size=11, color=col, bold=True, align="center")
            _text(c, kx + kw/2, y - kpi_h*0.82,
                  lbl, size=5.5, color=C_MUTED, align="center")
        y -= kpi_h + 4*mm

        # ── Equity curve ──
        y = _section(c, MAR_L, y, "EQUITY CURVE")
        if eq_buf:
            eq_h = 52*mm
            _rect(c, MAR_L, y - eq_h, INNER_W, eq_h, fill=C_CARD, stroke=C_BORDER)
            _img(c, eq_buf, MAR_L + 1*mm, y - eq_h + 1*mm,
                 INNER_W - 2*mm, eq_h - 2*mm)
            y -= eq_h + 4*mm

        # ── Drawdown ──
        y = _section(c, MAR_L, y, "DRAWDOWN")
        if dd_buf:
            dd_h = 26*mm
            _rect(c, MAR_L, y - dd_h, INNER_W, dd_h, fill=C_CARD, stroke=C_BORDER)
            _img(c, dd_buf, MAR_L + 1*mm, y - dd_h + 1*mm,
                 INNER_W - 2*mm, dd_h - 2*mm)
            y -= dd_h + 4*mm

        # ── Quick stats row ──
        y = _section(c, MAR_L, y, "QUICK STATS")
        stats = [
            ("Initial Capital", f"${metrics.get('initial_capital', 0):,.2f}"),
            ("Final Equity",    f"${metrics.get('final_equity', 0):,.2f}"),
            ("Total Trades",    str(metrics.get("total_trades", 0))),
            ("Total Fees",      f"${metrics.get('total_fees', 0):,.2f}"),
            ("Avg Bars Held",   f"{metrics.get('avg_bars_held', 0):.1f}"),
            ("Leverage",        f"{metrics.get('leverage_used', 1)}x"),
        ]
        st_w = INNER_W / len(stats)
        st_h = 11*mm
        for i, (lbl, val) in enumerate(stats):
            sx = MAR_L + i * st_w
            _rect(c, sx, y - st_h, st_w - 1*mm, st_h,
                  fill=C_CARD, stroke=C_BORDER)
            _text(c, sx + st_w/2 - 0.5*mm, y - st_h*0.42,
                  val, size=8, color=C_TEXT, bold=True, align="center")
            _text(c, sx + st_w/2 - 0.5*mm, y - st_h*0.80,
                  lbl, size=5.5, color=C_MUTED, align="center")

    # ── PAGE 2: Monthly / Donut / Histogram / Metrics ────────────────────

    def _page2(self, c, metrics, mn_buf, dn_buf, ph_buf, n_pages, strategy_name):
        _page_bg(c)
        _footer(c, 2, n_pages, strategy_name)

        y = PAGE_H - MAR_T

        # Monthly returns
        y = _section(c, MAR_L, y, "MONTHLY RETURNS")
        if mn_buf:
            mn_h = 47*mm
            _rect(c, MAR_L, y - mn_h, INNER_W, mn_h, fill=C_CARD, stroke=C_BORDER)
            _img(c, mn_buf, MAR_L + 2*mm, y - mn_h + 1*mm,
                 INNER_W - 4*mm, mn_h - 2*mm)
            y -= mn_h + 4*mm
        else:
            _text(c, MAR_L, y - 5*mm,
                  "Not enough data for monthly breakdown.", size=7, color=C_MUTED)
            y -= 10*mm

        # Donut + P&L histogram side by side
        y = _section(c, MAR_L, y, "TRADE ANALYSIS")
        ch_h  = 50*mm
        dn_w  = 54*mm
        ph_w  = INNER_W - dn_w - 2*mm

        if dn_buf:
            _rect(c, MAR_L, y - ch_h, dn_w, ch_h, fill=C_CARD, stroke=C_BORDER)
            _img(c, dn_buf, MAR_L + 1*mm, y - ch_h + 1*mm,
                 dn_w - 2*mm, ch_h - 2*mm)
        if ph_buf:
            px = MAR_L + dn_w + 2*mm
            _rect(c, px, y - ch_h, ph_w, ch_h, fill=C_CARD, stroke=C_BORDER)
            _img(c, ph_buf, px + 1*mm, y - ch_h + 1*mm,
                 ph_w - 2*mm, ch_h - 2*mm)
        y -= ch_h + 5*mm

        # Full metrics breakdown in two columns
        y = _section(c, MAR_L, y, "FULL METRICS BREAKDOWN")

        m      = metrics
        row_h  = 5.1*mm
        col_w  = (INNER_W - 4*mm) / 2

        def pc(v): return C_GREEN if v >= 0 else C_RED

        sr  = m.get("sharpe_ratio", 0)
        pf  = m.get("profit_factor", 0)
        ret = m.get("total_return", 0)

        rows = [
            ("Initial Capital",   f"${m.get('initial_capital',0):,.2f}",   C_TEXT),
            ("Final Equity",      f"${m.get('final_equity',0):,.2f}",       C_TEXT),
            ("Total Return",      f"{'+' if ret>=0 else ''}{ret:.2f}%",     pc(ret)),
            ("Sharpe Ratio",      f"{sr:.3f}",
             C_GREEN if sr >= 1 else C_YELLOW),
            ("Max Drawdown",      f"{m.get('max_drawdown',0):.2f}%",        C_RED),
            ("Total Trades",      str(m.get("total_trades", 0)),             C_TEXT),
            ("Winning Trades",    str(m.get("winning_trades", 0)),           C_GREEN),
            ("Losing Trades",     str(m.get("losing_trades", 0)),            C_RED),
            ("Win Rate",          f"{m.get('win_rate',0):.2f}%",            C_TEXT),
            ("Avg Win",           f"${m.get('avg_win',0):,.2f}",            C_GREEN),
            ("Avg Loss",          f"${m.get('avg_loss',0):,.2f}",           C_RED),
            ("Profit Factor",     f"{pf:.3f}",
             C_GREEN if pf >= 1.5 else C_YELLOW),
            ("Total Fees",        f"${m.get('total_fees',0):,.2f}",         C_TEXT),
            ("Stop-Loss Exits",   str(m.get("stop_loss_exits", 0)),          C_TEXT),
            ("Take-Profit Exits", str(m.get("take_profit_exits", 0)),        C_TEXT),
            ("Signal Exits",      str(m.get("signal_exits", 0)),             C_TEXT),
            ("Avg Bars Held",     f"{m.get('avg_bars_held',0):.1f}",        C_TEXT),
            ("Leverage",          f"{m.get('leverage_used',1)}x",            C_TEXT),
            ("Sizing Method",     str(m.get("sizing_method", "N/A")),        C_TEXT),
            ("Timeframe",         str(m.get("timeframe", "N/A")),            C_TEXT),
        ]

        half   = (len(rows) + 1) // 2
        col2_x = MAR_L + col_w + 4*mm

        for col_idx, col_rows in enumerate([rows[:half], rows[half:]]):
            cx = MAR_L if col_idx == 0 else col2_x
            for ri, (lbl, val, col) in enumerate(col_rows):
                ry   = y - ri * row_h
                fill = C_CARD if ri % 2 == 0 else C_BG
                c.setFillColor(fill)
                c.rect(cx, ry - row_h + 1.2*mm, col_w, row_h - 0.6*mm,
                       fill=1, stroke=0)
                _text(c, cx + 2*mm, ry - row_h + 2.6*mm, lbl, size=6.5, color=C_MUTED)
                _text(c, cx + col_w - 2*mm, ry - row_h + 2.6*mm, val,
                      size=6.5, color=col, bold=True, align="right")

    # ── PAGE 3: Trade log ────────────────────────────────────────────────

    def _page3(self, c, trades, n_pages, strategy_name):
        _page_bg(c)
        _footer(c, 3, n_pages, strategy_name)

        y = PAGE_H - MAR_T
        y = _section(c, MAR_L, y, f"TRADE LOG  —  {len(trades)} total trades")

        if not trades:
            _text(c, MAR_L, y - 8*mm,
                  "No trades were executed during this backtest.",
                  size=8, color=C_MUTED)
            return

        cols   = ["#", "Entry Time", "Exit Time", "Side",
                  "Entry $", "Exit $", "P&L $", "P&L %", "Reason"]
        widths = [9*mm, 29*mm, 29*mm, 15*mm,
                  27*mm, 27*mm, 22*mm, 17*mm, 25*mm]
        hdr_h  = 5.5*mm
        row_h  = 5.0*mm

        # Header
        cx = MAR_L
        c.setFillColor(C_CARD2)
        c.rect(MAR_L, y - hdr_h, sum(widths), hdr_h, fill=1, stroke=0)
        _hline(c, MAR_L, y, sum(widths), color=C_CYAN, t=0.7)
        _hline(c, MAR_L, y - hdr_h, sum(widths), color=C_BORDER, t=0.3)
        for col, w in zip(cols, widths):
            _text(c, cx + w/2, y - hdr_h + 1.8*mm,
                  col, size=6, color=C_CYAN, bold=True, align="center")
            cx += w
        y -= hdr_h

        max_rows = int((y - MAR_B - 12*mm) / row_h)

        for i, t in enumerate(trades[:max_rows]):
            pnl_c  = C_GREEN if t.pnl >= 0 else C_RED
            side_c = C_GREEN if t.entry_side.value == "buy" else C_RED
            vals   = [
                str(i + 1),
                str(t.entry_time)[:16],
                str(t.exit_time)[:16],
                t.entry_side.value.upper(),
                f"{t.entry_price:,.5f}",
                f"{t.exit_price:,.5f}",
                f"${t.pnl:+,.2f}",
                f"{t.pnl_percent:+.2f}%",
                t.exit_reason,
            ]
            clrs = [C_TEXT, C_MUTED, C_MUTED, side_c,
                    C_TEXT, C_TEXT, pnl_c, pnl_c, C_MUTED]
            fill = C_CARD if i % 2 == 0 else C_BG
            c.setFillColor(fill)
            c.rect(MAR_L, y - row_h, sum(widths), row_h, fill=1, stroke=0)
            _hline(c, MAR_L, y - row_h, sum(widths), color=C_BORDER, t=0.2)
            cx = MAR_L
            for val, w, col in zip(vals, widths, clrs):
                txt = str(val)
                if len(txt) > 18:
                    txt = txt[:16] + ".."
                _text(c, cx + w/2, y - row_h + 1.6*mm,
                      txt, size=6, color=col, align="center")
                cx += w
            y -= row_h

        if len(trades) > max_rows:
            _text(c, MAR_L, y - 4*mm,
                  f"... and {len(trades)-max_rows} more trades not shown.",
                  size=6.5, color=C_MUTED)

    # ── PAGE 4: AI Decision log ──────────────────────────────────────────

    def _page4(self, c, decision_log, n_pages, strategy_name):
        _page_bg(c)
        _footer(c, 4, n_pages, strategy_name)

        y = PAGE_H - MAR_T
        y = _section(c, MAR_L, y,
                     f"AI DECISION LOG  —  {len(decision_log)} signals")

        has_conf = "confidence" in decision_log.columns
        has_str  = "strength"   in decision_log.columns
        conf_lbl = "Confidence" if has_conf else ("Strength" if has_str else "Score")

        cols   = ["#", "Timestamp", "Price", "Signal", conf_lbl, "Reasoning"]
        widths = [9*mm, 32*mm, 26*mm, 16*mm, 22*mm, 81*mm]
        hdr_h  = 5.5*mm
        row_h  = 5.0*mm

        # Header
        cx = MAR_L
        c.setFillColor(C_CARD2)
        c.rect(MAR_L, y - hdr_h, sum(widths), hdr_h, fill=1, stroke=0)
        _hline(c, MAR_L, y, sum(widths), color=C_CYAN, t=0.7)
        _hline(c, MAR_L, y - hdr_h, sum(widths), color=C_BORDER, t=0.3)
        for col, w in zip(cols, widths):
            _text(c, cx + w/2, y - hdr_h + 1.8*mm,
                  col, size=6, color=C_CYAN, bold=True, align="center")
            cx += w
        y -= hdr_h

        max_rows = int((y - MAR_B - 12*mm) / row_h)

        for i, (_, row) in enumerate(decision_log.head(max_rows).iterrows()):
            sig     = int(row.get("signal", 0))
            sig_txt = "BUY" if sig == 1 else ("SELL" if sig == -1 else "HOLD")
            sig_c   = C_GREEN if sig == 1 else (C_RED if sig == -1 else C_YELLOW)
            conf    = row.get("confidence", row.get("strength", 0))
            conf_s  = f"{conf*100:.1f}%" if conf <= 1 else f"{conf:.1f}%"
            reason  = str(row.get("reasoning", ""))[:52]

            vals  = [str(i+1), str(row.get("timestamp",""))[:16],
                     f"{row.get('price',0):,.5f}", sig_txt, conf_s, reason]
            clrs  = [C_TEXT, C_MUTED, C_TEXT, sig_c, C_TEXT, C_MUTED]
            fill  = C_CARD if i % 2 == 0 else C_BG
            c.setFillColor(fill)
            c.rect(MAR_L, y - row_h, sum(widths), row_h, fill=1, stroke=0)
            _hline(c, MAR_L, y - row_h, sum(widths), color=C_BORDER, t=0.2)
            cx = MAR_L
            for val, w, col in zip(vals, widths, clrs):
                txt = str(val)
                if len(txt) > 30:
                    txt = txt[:28] + ".."
                _text(c, cx + w/2, y - row_h + 1.6*mm,
                      txt, size=6, color=col, align="center")
                cx += w
            y -= row_h

        if len(decision_log) > max_rows:
            _text(c, MAR_L, y - 4*mm,
                  f"... and {len(decision_log)-max_rows} more entries not shown.",
                  size=6.5, color=C_MUTED)


# ============================================================================
# 🚀 FASTAPI WRAPPER FOR PDF REPORT GENERATION
# ============================================================================

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any
import os

# ── Pydantic Models ────────────────────────────────────────────────────────

class PDFGenerationRequest(BaseModel):
    """Request model for PDF report generation"""
    results: Dict[str, Any]  # Backtest results
    strategy_name: str  # Name of the strategy
    symbol: str  # Trading symbol (e.g., BTCUSDT)
    timeframe: str = "1h"  # Timeframe used
    decision_log: Optional[Dict[str, Any]] = None  # AI decision log (optional)
    custom_filename: Optional[str] = None  # Custom output filename


class PDFGenerationResponse(BaseModel):
    """Response model for PDF generation"""
    status: str
    pdf_path: str
    filename: str
    message: str
    file_size_mb: float


# ── FastAPI App ────────────────────────────────────────────────────────────

app = FastAPI(
    title="PDF Report Generator API",
    description="Generate professional backtest PDF reports with charts and trade logs",
    version="2.0.0"
)

# Add CORS middleware
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "PDF Report Generator v2.0"}

@app.post("/generate", response_model=PDFGenerationResponse)
async def generate_pdf_report(request: PDFGenerationRequest):
    """
    Generate a professional PDF backtest report.
    
    Returns a detailed PDF with:
    - Performance metrics (Sharpe, Sortino, max drawdown, etc.)
    - Equity curve and drawdown visualizations
    - Trade log with entry/exit details
    - Monthly returns heatmap
    - AI decision log (if provided)
    """
    try:
        # Create output directory if it doesn't exist
        output_dir = "backtest_reports"
        os.makedirs(output_dir, exist_ok=True)
        
        # Generate filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        if request.custom_filename:
            filename = f"{request.custom_filename}_{timestamp}.pdf"
        else:
            safe_name = request.strategy_name.replace(" ", "_")[:30]
            filename = f"{safe_name}_{request.symbol}_{timestamp}.pdf"
        
        pdf_path = os.path.join(output_dir, filename)
        
        # Generate the PDF
        reporter = BacktestReportGenerator(output_dir=output_dir)
        reporter.generate(
            results=request.results,
            strategy_name=request.strategy_name,
            symbol=request.symbol,
            timeframe=request.timeframe,
            decision_log=request.decision_log,
            output_filename=filename
        )
        
        # Check if file was created successfully
        if not os.path.exists(pdf_path):
            raise HTTPException(
                status_code=500,
                detail=f"PDF generation failed: File not created at {pdf_path}"
            )
        
        # Get file size
        file_size_mb = os.path.getsize(pdf_path) / (1024 * 1024)
        
        return PDFGenerationResponse(
            status="success",
            pdf_path=pdf_path,
            filename=filename,
            message=f"PDF report generated successfully for {request.strategy_name} on {request.symbol}",
            file_size_mb=round(file_size_mb, 2)
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"PDF generation failed: {str(e)}"
        )

@app.get("/reports")
async def list_reports():
    """List all generated PDF reports"""
    try:
        output_dir = "backtest_reports"
        if not os.path.exists(output_dir):
            return {"reports": [], "count": 0}
        
        reports = []
        for filename in os.listdir(output_dir):
            if filename.endswith('.pdf'):
                filepath = os.path.join(output_dir, filename)
                size_mb = os.path.getsize(filepath) / (1024 * 1024)
                created = os.path.getctime(filepath)
                reports.append({
                    "filename": filename,
                    "path": filepath,
                    "size_mb": round(size_mb, 2),
                    "created_timestamp": created
                })
        
        # Sort by creation time (newest first)
        reports.sort(key=lambda x: x["created_timestamp"], reverse=True)
        
        return {"reports": reports, "count": len(reports)}
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to list reports: {str(e)}"
        )

@app.get("/reports/{report_filename}")
async def get_report_info(report_filename: str):
    """Get information about a specific report"""
    try:
        output_dir = "backtest_reports"
        filepath = os.path.join(output_dir, report_filename)
        
        # Security check: ensure file is in the reports directory
        if not os.path.abspath(filepath).startswith(os.path.abspath(output_dir)):
            raise HTTPException(
                status_code=400,
                detail="Invalid report filename"
            )
        
        if not os.path.exists(filepath):
            raise HTTPException(
                status_code=404,
                detail=f"Report not found: {report_filename}"
            )
        
        size_mb = os.path.getsize(filepath) / (1024 * 1024)
        created = os.path.getctime(filepath)
        
        return {
            "filename": report_filename,
            "path": filepath,
            "size_mb": round(size_mb, 2),
            "created_timestamp": created,
            "exists": True
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get report info: {str(e)}"
        )