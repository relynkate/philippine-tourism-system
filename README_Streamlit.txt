# Philippine Tourism Statistics Dashboard (Streamlit)

## Files
- `app.py` — Streamlit dashboard source code
- `requirements.txt` — required Python packages
- `PTSA_Statistical_Tables_2000_2025_cleaned (1) (1) (1).xlsx` — place the supplied workbook in this same folder

## Run locally
1. Install Python 3.10 or newer.
2. Open a terminal in this project folder.
3. Install packages:

   `pip install -r requirements.txt`

4. Start the app:

   `streamlit run app.py`

5. Open the local URL shown in the terminal (usually http://localhost:8501).

You can also upload the Excel workbook from the app's sidebar if it is stored somewhere else.

## Features
- Select among the 10 worksheets in the workbook.
- View and search the source data.
- Generate line, bar, and area charts for worksheets with year columns.
- Compare two selected years using a scatter plot.
- View descriptive statistics and rank the top 10 indicators for a selected year.
- Download the displayed worksheet data as CSV.

The source workbook's unit labels and revision markers should be checked when interpreting results.
