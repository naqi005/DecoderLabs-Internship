# DecodeLabs Internship — Project 1
## Technical Analysis of Sales Revenue Using Market Indicators

![Python](https://img.shields.io/badge/Python-3.13-blue?logo=python)
![pandas](https://img.shields.io/badge/pandas-3.0-150458?logo=pandas)
![matplotlib](https://img.shields.io/badge/matplotlib-3.11-11557c)
![Status](https://img.shields.io/badge/Status-Completed-brightgreen)

---

## Overview

This project is **Project 1** of the DecodeLabs Industrial Training Program (Batch 2026).  
The objective is to apply **Stock Market Technical Analysis** concepts to a real-world e-commerce sales dataset — treating weekly shipped revenue as a price series and analyzing it using the same tools a market technician would use on a stock chart.

> **Core idea:** Technical Analysis is a universal framework. The same indicators used to analyze a stock price can be applied to any time-series data — including business revenue.

---

## Dataset

| Property | Value |
|---|---|
| File | `Dataset for Data Analytics.xlsx` |
| Total Records | 1,200 orders |
| Date Range | January 2023 – June 2025 |
| Filter Applied | `OrderStatus = 'Shipped'` only (235 records) |
| Aggregation | Weekly sum of `TotalPrice` → 106 data points |

**Columns used:**
`OrderID`, `Date`, `Product`, `Quantity`, `UnitPrice`, `OrderStatus`, `TotalPrice`

---

## Technical Analysis Concepts Applied

| Concept | Implementation |
|---|---|
| **Price Series** | Weekly sum of shipped revenue treated as closing price |
| **Moving Average (MA20)** | 20-week Simple Moving Average — short-term trend |
| **Moving Average (MA50)** | 50-week Simple Moving Average — medium-term trend |
| **RSI (14)** | Relative Strength Index using Wilder's smoothing — momentum |
| **Support Levels** | Swing lows detected via local minima (order=5) |
| **Resistance Levels** | Swing highs detected via local maxima (order=7) |
| **Trendlines** | Overall linear regression + uptrend/downtrend lines |
| **MA Crossovers** | Golden Cross & Death Cross signals |

---

## Key Findings

| Indicator | Result |
|---|---|
| Overall Trend | **Downtrend** (−$5.6/week average decline) |
| Primary Resistance | **$7,490** (all-time high ceiling) |
| Key Resistance Zone | **$5,005 – $6,704** |
| Primary Support | **$1,350** (strongest demand floor) |
| RSI Range | **45 – 61** (neutral zone — no extreme overbought/oversold) |
| MA Crossover Signals | **4** (2 Golden Cross + 2 Death Cross) |
| MA200 | Insufficient data (requires 200 weeks; dataset has 106) |

---

## Output Files

| File | Description |
|---|---|
| `analysis.py` | Main script — runs full TA pipeline and saves outputs |
| `generate_report.py` | Generates the 4-page professional Word report |
| `Technical_Analysis_Chart.png` | TA chart with Revenue, MAs, RSI, S&R, Trendlines |
| `Technical_Analysis_Report.docx` | 4-page professional report (PDF-ready) |
| `Dataset for Data Analytics.xlsx` | Original dataset + 3 new analysis sheets added |

**Excel sheets added by the script:**

| Sheet | Contents |
|---|---|
| `Weekly_Analysis` | 106 weeks with all indicators, color-coded signals |
| `SR_Levels` | Support and resistance zones with interpretation |
| `Signals` | All RSI and MA crossover signal events |

---

## How to Run

### 1. Install dependencies
```bash
pip install pandas numpy matplotlib scipy openpyxl python-docx
```

### 2. Run the technical analysis
```bash
python analysis.py
```
This generates `Technical_Analysis_Chart.png` and updates the Excel file.

### 3. Generate the Word report
```bash
python generate_report.py
```
This generates `Technical_Analysis_Report.docx`.

---

## Chart Preview

![Technical Analysis Chart](Technical_Analysis_Chart.png)

**Chart panels:**
- **Top panel** — Weekly revenue line + MA20 + MA50 + Support/Resistance zones + Trendlines + Swing markers
- **Bottom panel** — RSI(14) with overbought (70) / oversold (30) thresholds and momentum fill

---

## Project Structure

```
project 1/
│
├── analysis.py                          # Main TA pipeline
├── generate_report.py                   # Word report generator
├── Dataset for Data Analytics.xlsx      # Dataset + analysis sheets
├── Technical_Analysis_Chart.png         # Generated TA chart
├── Technical_Analysis_Report.docx       # 4-page professional report
└── Stock market Trading and Analysis project 1.pdf  # Training brief
```

---

## Skills Demonstrated

- Time-series data aggregation and filtering
- Financial indicator implementation from scratch (RSI, MA, S&R)
- Swing high/low detection using `scipy.signal.argrelextrema`
- Professional dark-theme charting with `matplotlib`
- Excel automation with `openpyxl` (styling, color-coding, multi-sheet output)
- Word document generation with `python-docx`
- Translating TA signals into business intelligence

---

## Author

**Muhammad Naqi Afaq**  
DecodeLabs Industrial Training Program | Batch 2026  
📧 afaq077@gmail.com