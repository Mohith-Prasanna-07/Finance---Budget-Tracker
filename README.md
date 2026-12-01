# Budget Tracker

A private, offline budgeting tool in single HTML files. No accounts, no server, no tracking — everything you type is saved **in your own browser** and never uploaded.

It has two parts:

- **📓 Daily tracker** – log what you spend day by day, see this month at a glance, with its own limits. A new month starts automatically on the 1st and past months stay saved.
- **🏦 Bank statements** – drop in statement PDFs (Bank of America checking, Chase, Discover, Apple Card) or CSV exports and get a dashboard, budget, recurring-charge detection, what-if scenarios, goals, and a read-only "Log vs bank" comparison.

## Files

| File | What it is |
|---|---|
| `phone-site/index.html` | Start page with links to the two pages below (this is the page to publish) |
| `phone-site/log.html` | Quick **Daily Log** page, made for the phone |
| `phone-site/tool.html` | The **full tool** (both parts) |
| `budget-tracker.html` | The same full tool, as a standalone file you can open directly on a laptop |
| `daily-log-phone.html` | The same Daily Log page, as a standalone file |
| `pdf_to_csv.py` | Optional helper that converts statement PDFs to CSV (the full tool can also read PDFs by itself) |

## Use it

- **On a laptop:** open `budget-tracker.html` in Chrome or Edge.
- **On a phone:** open the published link in Safari/Chrome and use *Add to Home Screen*.

## Your data

- Data lives only in the browser/app you use. **Removing the Home Screen icon or clearing website data erases it** — use *Export JSON backup* (full tool) or *Send to laptop* (Daily Log) now and then.
- The Daily Log can be merged into the laptop tool (*Daily tracker → Sync with your phone*). Merging is safe to repeat.
- This repository contains **no personal data**. `.gitignore` is set to ignore everything except the files listed above, so statements, CSVs and backups can't be committed by accident.

## Notes

- Tax figures (standard deduction, rates) are rough planning assumptions, not tax advice.
- PDF reading uses [pdf.js](https://github.com/mozilla/pdf.js) (Mozilla, Apache-2.0), embedded in `tool.html` / `budget-tracker.html` so it works offline.
