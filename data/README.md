# Input data

Place your licensed five-minute NinjaTrader OHLCV CSV files here using the original filenames:

- `ES_NT8_5m_export_CURRENT.csv`
- `NQ_NT8_5m_export_CURRENT.csv`
- `YM_NT8_5m_export_CURRENT.csv`
- `RTY_NT8_5m_export_CURRENT.csv`

Required CSV columns: `datetime,open,high,low,close,volume`. The original parser assumes a consistent session-aligned timestamp convention (09:35–16:00 regular session; 09:35–10:00 opening range), with no explicit time-zone conversion. Confirm export convention, contract rolls and data quality before running. Raw market data and generated CSVs are intentionally ignored by Git.
