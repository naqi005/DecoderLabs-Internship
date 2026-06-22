import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import matplotlib.patches as mpatches
from matplotlib.gridspec import GridSpec
from scipy.signal import argrelextrema
from openpyxl import load_workbook
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side, numbers
from openpyxl.utils import get_column_letter
import warnings
warnings.filterwarnings("ignore")

# ── 1. LOAD & FILTER ──────────────────────────────────────────────────────────
df = pd.read_excel("Dataset for Data Analytics.xlsx")
df["Date"] = pd.to_datetime(df["Date"])
shipped = df[df["OrderStatus"] == "Shipped"].copy()
shipped.sort_values("Date", inplace=True)

# ── 2. WEEKLY AGGREGATION ─────────────────────────────────────────────────────
weekly = (
    shipped.set_index("Date")["TotalPrice"]
    .resample("W")
    .sum()
    .reset_index()
)
weekly.columns = ["Week", "Revenue"]
weekly = weekly[weekly["Revenue"] > 0].reset_index(drop=True)
n = len(weekly)
print(f"Weeks with revenue: {n}")

# ── 3. MOVING AVERAGES ────────────────────────────────────────────────────────
weekly["MA20"]  = weekly["Revenue"].rolling(20, min_periods=1).mean()
weekly["MA50"]  = weekly["Revenue"].rolling(50, min_periods=1).mean()
# MA200 note: only 106 weeks available; stored as NaN where < 200 periods
weekly["MA200"] = weekly["Revenue"].rolling(200, min_periods=200).mean()

# ── 4. RSI (14) — standard Wilder's smoothing, numpy-based (pandas-3 safe) ────
def calc_rsi(series, period=14):
    prices = series.values.astype(float)
    delta  = np.diff(prices)
    gain   = np.where(delta > 0, delta, 0.0)
    loss   = np.where(delta < 0, -delta, 0.0)

    avg_gain = np.full(len(prices), np.nan)
    avg_loss = np.full(len(prices), np.nan)

    # Seed at index `period` using simple mean of first 14 changes
    avg_gain[period] = np.mean(gain[:period])
    avg_loss[period] = np.mean(loss[:period])

    # Wilder's EMA from period+1 onwards
    for i in range(period + 1, len(prices)):
        avg_gain[i] = (avg_gain[i-1] * (period - 1) + gain[i-1]) / period
        avg_loss[i] = (avg_loss[i-1] * (period - 1) + loss[i-1]) / period

    with np.errstate(divide="ignore", invalid="ignore"):
        rs  = np.where(avg_loss == 0, np.inf, avg_gain / avg_loss)
        rsi = 100 - (100 / (1 + rs))
    rsi[:period] = np.nan   # first 14 weeks have no valid RSI — correct TA behaviour

    return pd.Series(rsi, index=series.index)

weekly["RSI14"] = calc_rsi(weekly["Revenue"])

# RSI signals
weekly["RSI_Signal"] = ""
weekly.loc[weekly["RSI14"] > 70, "RSI_Signal"] = "Overbought"
weekly.loc[weekly["RSI14"] < 30, "RSI_Signal"] = "Oversold"

# MA crossover signals
weekly["MA_Signal"] = ""
for i in range(1, n):
    if (weekly["MA20"].iloc[i-1] < weekly["MA50"].iloc[i-1] and
            weekly["MA20"].iloc[i] >= weekly["MA50"].iloc[i]):
        weekly.at[i, "MA_Signal"] = "Golden Cross (Bullish)"
    elif (weekly["MA20"].iloc[i-1] > weekly["MA50"].iloc[i-1] and
            weekly["MA20"].iloc[i] <= weekly["MA50"].iloc[i]):
        weekly.at[i, "MA_Signal"] = "Death Cross (Bearish)"

# ── 5. SUPPORT & RESISTANCE ───────────────────────────────────────────────────
rev = weekly["Revenue"].values

# Resistance: order=7 (major peaks only — significant swing highs)
# Support:    order=5 (catches more bounce points — revenue is spiky so
#             genuine support forms at lower values too)
hi_idx = argrelextrema(rev, np.greater_equal, order=7)[0]
lo_idx = argrelextrema(rev, np.less_equal,   order=5)[0]

def cluster(levels, tol=0.08):
    if len(levels) == 0:
        return []
    lvls = sorted(levels)
    out, grp = [], [lvls[0]]
    for v in lvls[1:]:
        if abs(v - grp[-1]) / grp[-1] < tol:
            grp.append(v)
        else:
            out.append(np.mean(grp))
            grp = [v]
    out.append(np.mean(grp))
    return out

# Filter support: drop near-zero noise weeks (below 10th percentile)
# so only real bounce levels appear on the chart
p10 = np.percentile(rev, 10)
resistance_zones = cluster(rev[hi_idx])
support_zones    = [z for z in cluster(rev[lo_idx]) if z >= p10]

weekly["SR_Tag"] = ""
for i in hi_idx:
    weekly.at[i, "SR_Tag"] = "Resistance Swing High"
for i in lo_idx:
    if rev[i] >= p10:
        weekly.at[i, "SR_Tag"] = "Support Swing Low"

# ── 6. TRENDLINES ─────────────────────────────────────────────────────────────
x = np.arange(n)

# Overall linear regression
z_all = np.polyfit(x, weekly["Revenue"], 1)
weekly["Overall_Trend"] = np.polyval(z_all, x)
trend_dir = "Uptrend" if z_all[0] > 0 else "Downtrend"

# Recent uptrend — last 3 swing lows
if len(lo_idx) >= 2:
    pts = lo_idx[-3:] if len(lo_idx) >= 3 else lo_idx[-2:]
    z_up = np.polyfit(pts, rev[pts], 1)
    weekly["Uptrend_Line"] = np.polyval(z_up, x)
else:
    weekly["Uptrend_Line"] = np.nan

# Recent downtrend — last 3 swing highs
if len(hi_idx) >= 2:
    pts = hi_idx[-3:] if len(hi_idx) >= 3 else hi_idx[-2:]
    z_dn = np.polyfit(pts, rev[pts], 1)
    weekly["Downtrend_Line"] = np.polyval(z_dn, x)
else:
    weekly["Downtrend_Line"] = np.nan

# ── 7. CHART (2 panels: Revenue + RSI, no volume) ────────────────────────────
fig = plt.figure(figsize=(18, 11), facecolor="#0d1117")
gs  = GridSpec(2, 1, figure=fig, height_ratios=[3, 1], hspace=0.06)
ax1 = fig.add_subplot(gs[0])                  # Revenue + MAs + S/R + trendlines
ax2 = fig.add_subplot(gs[1], sharex=ax1)      # RSI

for ax in [ax1, ax2]:
    ax.set_facecolor("#0d1117")
    ax.tick_params(colors="#c9d1d9", labelsize=8)
    for spine in ax.spines.values():
        spine.set_edgecolor("#30363d")
    ax.yaxis.label.set_color("#c9d1d9")

dates = weekly["Week"].values

# — Revenue line
ax1.plot(dates, weekly["Revenue"], color="#58a6ff", lw=1.5, label="Weekly Revenue", zorder=4)
ax1.fill_between(dates, weekly["Revenue"], alpha=0.08, color="#58a6ff")

# — Moving Averages
ax1.plot(dates, weekly["MA20"],  color="#f0a500", lw=1.2, label="MA20",  zorder=3)
ax1.plot(dates, weekly["MA50"],  color="#ff6b6b", lw=1.2, label="MA50",  zorder=3)
ax1.plot(dates, weekly["MA200"], color="#a371f7", lw=1.2, label="MA200 (insuff. data)",
         zorder=3, linestyle="--")

# — Trendlines
ax1.plot(dates, weekly["Overall_Trend"], color="#ffffff", lw=1.0,
         linestyle="--", label=f"Overall Trend ({trend_dir})", zorder=3, alpha=0.6)
if not weekly["Uptrend_Line"].isna().all():
    ax1.plot(dates, weekly["Uptrend_Line"], color="#3fb950", lw=1.0,
             linestyle=":", label="Uptrend Line", zorder=3, alpha=0.8)
if not weekly["Downtrend_Line"].isna().all():
    ax1.plot(dates, weekly["Downtrend_Line"], color="#f85149", lw=1.0,
             linestyle=":", label="Downtrend Line", zorder=3, alpha=0.8)

# — Support zones
for lvl in support_zones:
    ax1.axhline(lvl, color="#3fb950", lw=0.8, linestyle="--", alpha=0.5)
    ax1.text(dates[-1], lvl, f"  S ${lvl:,.0f}", color="#3fb950",
             fontsize=7, va="center", ha="left")

# — Resistance zones
for lvl in resistance_zones:
    ax1.axhline(lvl, color="#f85149", lw=0.8, linestyle="--", alpha=0.5)
    ax1.text(dates[-1], lvl, f"  R ${lvl:,.0f}", color="#f85149",
             fontsize=7, va="center", ha="left")

# — Swing high/low markers
ax1.scatter(dates[hi_idx], rev[hi_idx], color="#f85149", s=45,
            zorder=5, label="Swing High (Resistance)", marker="v")
ax1.scatter(dates[lo_idx], rev[lo_idx], color="#3fb950", s=45,
            zorder=5, label="Swing Low (Support)", marker="^")

ax1.set_title("Stock Market Technical Analysis — Weekly Sales Revenue\n"
              "DecodeLabs Project 1  |  All Products Combined  |  Shipped Orders",
              color="#c9d1d9", fontsize=13, pad=10, fontweight="bold")
ax1.set_ylabel("Revenue ($)", color="#c9d1d9")
ax1.legend(loc="upper left", fontsize=7.5, facecolor="#161b22",
           edgecolor="#30363d", labelcolor="#c9d1d9", ncol=3)
ax1.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"${v:,.0f}"))
ax1.grid(True, color="#21262d", linewidth=0.5)
plt.setp(ax1.get_xticklabels(), visible=False)

# — RSI panel
rsi        = weekly["RSI14"].values
valid_mask = ~np.isnan(rsi)
rsi_valid  = rsi.copy()

# Thick, bright RSI line with dot markers so it is always visible
ax2.plot(dates[valid_mask], rsi[valid_mask],
         color="#f5c518", lw=2.2, label="RSI(14)", zorder=5)
ax2.scatter(dates[valid_mask], rsi[valid_mask],
            color="#f5c518", s=12, zorder=6)

# Fill area between RSI line and midline (50) to show momentum direction clearly
ax2.fill_between(dates[valid_mask], rsi[valid_mask], 50,
                 where=(rsi[valid_mask] >= 50),
                 color="#3fb950", alpha=0.18, label="Above midline (bullish)")
ax2.fill_between(dates[valid_mask], rsi[valid_mask], 50,
                 where=(rsi[valid_mask] < 50),
                 color="#f85149", alpha=0.18, label="Below midline (bearish)")

# Shade extreme zones
ax2.fill_between(dates[valid_mask], 70, 100,
                 color="#f85149", alpha=0.08)
ax2.fill_between(dates[valid_mask], 0, 30,
                 color="#3fb950", alpha=0.08)

# Threshold lines
ax2.axhline(70, color="#f85149", lw=1.1, linestyle="--", alpha=0.9, label="Overbought (70)")
ax2.axhline(50, color="#8b949e", lw=0.8, linestyle=":",  alpha=0.7, label="Midline (50)")
ax2.axhline(30, color="#3fb950", lw=1.1, linestyle="--", alpha=0.9, label="Oversold (30)")

# Label every 10th RSI value so numbers are visible on the line
for i in range(14, len(rsi), 10):
    if not np.isnan(rsi[i]):
        ax2.annotate(f"{rsi[i]:.0f}",
                     xy=(dates[i], rsi[i]),
                     xytext=(0, 6), textcoords="offset points",
                     color="#f5c518", fontsize=6.5, ha="center", fontweight="bold")

# Warm-up zone (first 14 weeks — no RSI data, correct TA behaviour)
ax2.axvspan(dates[0], dates[14], color="#ffffff", alpha=0.04, zorder=1)
ax2.text(dates[7], 50, "Warm-up\n(14 wks)", color="#555e6a",
         fontsize=6.5, ha="center", va="center", style="italic")

# Current RSI label on right edge
last_rsi = rsi[valid_mask][-1]
ax2.text(dates[-1], last_rsi, f"  {last_rsi:.1f}", color="#f5c518",
         fontsize=9, va="center", fontweight="bold")

ax2.set_ylim(0, 100)
ax2.set_yticks([0, 30, 50, 70, 100])
ax2.set_ylabel("RSI(14)", color="#c9d1d9")
ax2.legend(loc="upper right", fontsize=7.5, facecolor="#161b22",
           edgecolor="#30363d", labelcolor="#c9d1d9", ncol=3)
ax2.grid(True, color="#21262d", linewidth=0.5)
ax2.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
ax2.xaxis.set_major_locator(mdates.MonthLocator(interval=3))
plt.setp(ax2.get_xticklabels(), rotation=30, ha="right", color="#c9d1d9", fontsize=8)

plt.tight_layout()
plt.savefig("Technical_Analysis_Chart.png", dpi=150, bbox_inches="tight",
            facecolor="#0d1117")
plt.close()
print("Chart saved.")

# ── 8. EXCEL OUTPUT ───────────────────────────────────────────────────────────
wb = load_workbook("Dataset for Data Analytics.xlsx")

# Remove old analysis sheets if re-running
for name in ["Weekly_Analysis", "SR_Levels", "Signals"]:
    if name in wb.sheetnames:
        del wb[name]

# ── Sheet: Weekly_Analysis ────────────────────────────────────────────────────
ws_wa = wb.create_sheet("Weekly_Analysis")

hdr_fill   = PatternFill("solid", fgColor="1F4E79")
hdr_font   = Font(color="FFFFFF", bold=True, size=10)
green_fill = PatternFill("solid", fgColor="E2EFDA")
red_fill   = PatternFill("solid", fgColor="FFDDD5")
yellow_fill= PatternFill("solid", fgColor="FFF9C4")
center     = Alignment(horizontal="center", vertical="center")
thin = Side(style="thin", color="D0D0D0")
border = Border(left=thin, right=thin, top=thin, bottom=thin)

headers = ["Week", "Revenue ($)", "MA20", "MA50", "MA200*",
           "RSI(14)", "RSI Signal", "MA Signal", "SR Tag"]

for c, h in enumerate(headers, 1):
    cell = ws_wa.cell(1, c, h)
    cell.fill = hdr_fill
    cell.font = hdr_font
    cell.alignment = center
    cell.border = border

for r, row in weekly.iterrows():
    vals = [
        row["Week"].strftime("%Y-%m-%d"),
        round(row["Revenue"], 2),
        round(row["MA20"], 2),
        round(row["MA50"], 2),
        round(row["MA200"], 2) if not pd.isna(row["MA200"]) else "N/A (< 200 wks)",
        round(row["RSI14"], 2) if not pd.isna(row["RSI14"]) else "",
        row["RSI_Signal"],
        row["MA_Signal"],
        row["SR_Tag"],
    ]
    for c, v in enumerate(vals, 1):
        cell = ws_wa.cell(r + 2, c, v)
        cell.alignment = center
        cell.border = border
        if c == 7 and v == "Overbought":
            cell.fill = red_fill
        elif c == 7 and v == "Oversold":
            cell.fill = green_fill
        elif c == 8 and "Bullish" in str(v):
            cell.fill = green_fill
        elif c == 8 and "Bearish" in str(v):
            cell.fill = red_fill
        elif c == 9 and "Resistance" in str(v):
            cell.fill = red_fill
        elif c == 9 and "Support" in str(v):
            cell.fill = green_fill
        elif c == 6 and not pd.isna(row["RSI14"]):
            if row["RSI14"] > 70:
                cell.fill = red_fill
            elif row["RSI14"] < 30:
                cell.fill = green_fill
            elif 40 <= row["RSI14"] <= 60:
                cell.fill = yellow_fill

col_widths = [14, 14, 12, 12, 22, 10, 16, 26, 26]
for i, w in enumerate(col_widths, 1):
    ws_wa.column_dimensions[get_column_letter(i)].width = w

note = ws_wa.cell(n + 3, 1,
    "* MA200 requires 200 data points. Only 106 weeks available — use MA20/MA50 for this dataset.")
note.font = Font(italic=True, color="888888", size=9)

# ── Sheet: SR_Levels ──────────────────────────────────────────────────────────
ws_sr = wb.create_sheet("SR_Levels")

for c, h in enumerate(["Level Type", "Price Zone ($)", "Interpretation"], 1):
    cell = ws_sr.cell(1, c, h)
    cell.fill = hdr_fill
    cell.font = hdr_font
    cell.alignment = center
    cell.border = border

r = 2
for lvl in sorted(resistance_zones, reverse=True):
    ws_sr.cell(r, 1, "Resistance").fill = PatternFill("solid", fgColor="FFDDD5")
    ws_sr.cell(r, 1).font = Font(bold=True, color="C00000")
    ws_sr.cell(r, 1).alignment = center
    ws_sr.cell(r, 2, round(lvl, 2)).alignment = center
    ws_sr.cell(r, 3, "Price ceiling — watch for selling pressure / reversal").alignment = center
    for c in range(1, 4):
        ws_sr.cell(r, c).border = border
    r += 1

for lvl in sorted(support_zones, reverse=True):
    ws_sr.cell(r, 1, "Support").fill = PatternFill("solid", fgColor="E2EFDA")
    ws_sr.cell(r, 1).font = Font(bold=True, color="375623")
    ws_sr.cell(r, 1).alignment = center
    ws_sr.cell(r, 2, round(lvl, 2)).alignment = center
    ws_sr.cell(r, 3, "Price floor — watch for buying interest / bounce").alignment = center
    for c in range(1, 4):
        ws_sr.cell(r, c).border = border
    r += 1

for i, w in enumerate([18, 18, 48], 1):
    ws_sr.column_dimensions[get_column_letter(i)].width = w

# ── Sheet: Signals ────────────────────────────────────────────────────────────
ws_sig = wb.create_sheet("Signals")

for c, h in enumerate(["Week", "Signal Type", "Revenue ($)", "RSI(14)", "Detail"], 1):
    cell = ws_sig.cell(1, c, h)
    cell.fill = hdr_fill
    cell.font = hdr_font
    cell.alignment = center
    cell.border = border

signals = weekly[
    (weekly["RSI_Signal"] != "") | (weekly["MA_Signal"] != "")
].copy()

r = 2
for _, row in signals.iterrows():
    sig_type = row["RSI_Signal"] or row["MA_Signal"]
    detail = ""
    if row["RSI_Signal"] == "Overbought":
        detail = f"RSI={row['RSI14']:.1f} > 70 — Revenue may be overextended, possible pullback"
    elif row["RSI_Signal"] == "Oversold":
        detail = f"RSI={row['RSI14']:.1f} < 30 — Revenue may be undervalued, possible bounce"
    elif "Golden" in str(row["MA_Signal"]):
        detail = "MA20 crossed above MA50 — Bullish momentum signal"
    elif "Death" in str(row["MA_Signal"]):
        detail = "MA20 crossed below MA50 — Bearish momentum signal"

    vals = [row["Week"].strftime("%Y-%m-%d"), sig_type,
            round(row["Revenue"], 2),
            round(row["RSI14"], 2) if not pd.isna(row["RSI14"]) else "", detail]
    for c, v in enumerate(vals, 1):
        cell = ws_sig.cell(r, c, v)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border
        if "Bearish" in sig_type or "Overbought" in sig_type or "Death" in sig_type:
            cell.fill = red_fill
        else:
            cell.fill = green_fill
    r += 1

for i, w in enumerate([14, 26, 14, 10, 58], 1):
    ws_sig.column_dimensions[get_column_letter(i)].width = w

ws_sig.row_dimensions[1].height = 20
for row in ws_sig.iter_rows(min_row=2, max_row=r-1):
    ws_sig.row_dimensions[row[0].row].height = 30

# ── Summary stats in Weekly_Analysis header ───────────────────────────────────
ws_wa["K1"] = "SUMMARY STATS"
ws_wa["K1"].font = Font(bold=True, color="1F4E79", size=11)
stats = [
    ("Total Weeks Analyzed", n),
    ("Overall Trend", trend_dir),
    ("Avg Weekly Revenue", f"${weekly['Revenue'].mean():,.2f}"),
    ("Peak Revenue Week", weekly.loc[weekly['Revenue'].idxmax(), 'Week'].strftime('%Y-%m-%d')),
    ("Peak Revenue ($)", f"${weekly['Revenue'].max():,.2f}"),
    ("RSI Overbought Weeks", int((weekly['RSI14'] > 70).sum())),
    ("RSI Oversold Weeks",   int((weekly['RSI14'] < 30).sum())),
    ("Support Zones Found",  len(support_zones)),
    ("Resistance Zones Found", len(resistance_zones)),
    ("MA Crossover Signals", int((weekly['MA_Signal'] != "").sum())),
]
for i, (k, v) in enumerate(stats, 2):
    ws_wa.cell(i, 11, k).font = Font(bold=True, size=9)
    ws_wa.cell(i, 12, v).alignment = center

ws_wa.column_dimensions["K"].width = 26
ws_wa.column_dimensions["L"].width = 20

wb.save("Dataset for Data Analytics.xlsx")
print("Excel saved with 3 new sheets: Weekly_Analysis, SR_Levels, Signals")

# ── Final summary ─────────────────────────────────────────────────────────────
print("\n=== ANALYSIS COMPLETE ===")
print(f"Overall trend:        {trend_dir} (slope ${z_all[0]:+.1f}/week)")
print(f"Support zones:        {[round(x,0) for x in support_zones]}")
print(f"Resistance zones:     {[round(x,0) for x in resistance_zones]}")
print(f"RSI overbought weeks: {int((weekly['RSI14'] > 70).sum())}")
print(f"RSI oversold weeks:   {int((weekly['RSI14'] < 30).sum())}")
print(f"MA crossover signals: {int((weekly['MA_Signal'] != '').sum())}")