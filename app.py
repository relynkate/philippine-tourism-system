import re
from io import BytesIO

import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(
    page_title="Philippine Tourism Statistics Dashboard",
    page_icon="📊",
    layout="wide",
)

DEFAULT_FILE = "PTSA_Statistical_Tables_2000_2025_cleaned (1) (1) (1).xlsx"
LABEL_NAME = "Indicator / Tourism Product"


def is_year(value):
    """Recognize year headers such as 2000, 2023r, and 2024p."""
    if pd.isna(value):
        return False
    value = str(value).strip()
    return bool(re.fullmatch(r"(19|20)\d{2}(?:\s*[a-zA-Z])?", value))


def clean_year(value):
    """Keep revision suffixes in the displayed label."""
    if pd.isna(value):
        return ""
    return str(value).strip().replace(".0", "") if str(value).endswith(".0") else str(value).strip()


@st.cache_data(show_spinner=False)
def get_sheet_names(file_bytes):
    return pd.ExcelFile(BytesIO(file_bytes)).sheet_names


@st.cache_data(show_spinner=False)
def load_table(file_bytes, sheet_name):
    """Read a workbook sheet and detect its header row."""
    raw = pd.read_excel(BytesIO(file_bytes), sheet_name=sheet_name, header=None)

    # Find the row with the most year-like values. Most source sheets use row 4.
    best_row = None
    best_count = 0
    for i in range(min(12, len(raw))):
        count = sum(is_year(v) for v in raw.iloc[i].tolist())
        if count > best_count:
            best_row, best_count = i, count

    # Table 10 has descriptive metric headers and starts with years in column 1.
    if best_row is None or best_count < 2:
        if sheet_name.lower().replace(" ", "") in {"tables10", "table10"} and len(raw) > 3:
            header_row = 2
            data_start = 3
            headers = [str(v).strip() if pd.notna(v) else f"Column {j+1}"
                       for j, v in enumerate(raw.iloc[header_row].tolist())]
            df = raw.iloc[data_start:].copy()
            df.columns = headers
            df = df.dropna(how="all")
            df = df.loc[:, ~df.columns.astype(str).str.contains("^Unnamed", case=False)]
            df = df.reset_index(drop=True)
            return df, headers[0], []
        # Fallback for a sheet with a different layout.
        df = pd.read_excel(BytesIO(file_bytes), sheet_name=sheet_name)
        df = df.dropna(how="all").reset_index(drop=True)
        return df, df.columns[0], []

    header_row = best_row
    headers = []
    for j, value in enumerate(raw.iloc[header_row].tolist()):
        if j == 0:
            headers.append(LABEL_NAME)
        elif pd.isna(value):
            headers.append(f"Column {j+1}")
        else:
            headers.append(clean_year(value))

    df = raw.iloc[header_row + 1:].copy()
    df.columns = headers
    df = df.dropna(how="all")

    # Remove columns that are entirely empty and tidy the label column.
    df = df.loc[:, ~df.isna().all()]
    label_col = df.columns[0]
    df[label_col] = df[label_col].astype("string").str.strip()
    df = df[df[label_col].notna() & (df[label_col] != "")]
    df = df.reset_index(drop=True)

    year_cols = [c for c in df.columns if is_year(c)]
    for col in year_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    return df, label_col, year_cols


def to_long(df, label_col, year_cols):
    if not year_cols:
        return pd.DataFrame()
    long_df = df.melt(
        id_vars=[label_col],
        value_vars=year_cols,
        var_name="Year",
        value_name="Value",
    )
    long_df["Year"] = long_df["Year"].astype(str)
    long_df["Value"] = pd.to_numeric(long_df["Value"], errors="coerce")
    return long_df.dropna(subset=["Value"])


st.title("📊 Philippine Tourism Statistics Dashboard")
st.caption(
    "Explore the Philippine Tourism Statistical Tables (2000–2025). "
    "Figures and units follow the selected source table."
)

with st.sidebar:
    st.header("Data source")
    uploaded_file = st.file_uploader(
        "Upload the Excel workbook (.xlsx)",
        type=["xlsx"],
        help="You can use the workbook supplied with this project.",
    )

    if uploaded_file is not None:
        file_bytes = uploaded_file.getvalue()
        source_name = uploaded_file.name
    else:
        try:
            with open(DEFAULT_FILE, "rb") as f:
                file_bytes = f.read()
            source_name = DEFAULT_FILE
            st.success("Default workbook loaded.")
        except FileNotFoundError:
            st.info("Upload your Excel workbook to begin.")
            st.stop()

    sheet_names = get_sheet_names(file_bytes)
    selected_sheet = st.selectbox("Select statistical table", sheet_names)

try:
    df, label_col, year_cols = load_table(file_bytes, selected_sheet)
except Exception as exc:
    st.error(f"Could not read this worksheet: {exc}")
    st.stop()

if df.empty:
    st.warning("This worksheet does not contain readable data rows.")
    st.stop()

long_df = to_long(df, label_col, year_cols)

# Overview metrics
c1, c2, c3 = st.columns(3)
c1.metric("Worksheet", selected_sheet)
c2.metric("Data rows", f"{len(df):,}")
c3.metric("Year columns", f"{len(year_cols):,}" if year_cols else "Not detected")

st.divider()
tab_data, tab_chart, tab_analysis = st.tabs(
    ["📋 Data table", "📈 Visualization", "🔎 Summary & analysis"]
)

with tab_data:
    st.subheader("Source data")
    search_text = st.text_input("Search indicators / products", placeholder="Type a keyword...")
    display_df = df.copy()
    if search_text:
        display_df = display_df[
            display_df[label_col].astype(str).str.contains(search_text, case=False, na=False)
        ]
    st.dataframe(display_df, use_container_width=True, hide_index=True)

    csv_data = display_df.to_csv(index=False).encode("utf-8-sig")
    st.download_button(
        "⬇️ Download displayed data as CSV",
        data=csv_data,
        file_name=f"{selected_sheet.replace(' ', '_')}.csv",
        mime="text/csv",
    )

with tab_chart:
    st.subheader("Explore trends")
    if year_cols and not long_df.empty:
        available_indicators = df[label_col].dropna().astype(str).tolist()
        chosen_indicators = st.multiselect(
            "Choose indicators / tourism products",
            options=available_indicators,
            default=available_indicators[: min(5, len(available_indicators))],
        )
        chart_type = st.selectbox(
            "Chart type",
            ["Line chart", "Bar chart", "Area chart"],
        )
        chart_df = long_df[long_df[label_col].astype(str).isin(chosen_indicators)]

        if chart_df.empty:
            st.info("Choose at least one indicator to display a chart.")
        else:
            if chart_type == "Line chart":
                fig = px.line(
                    chart_df, x="Year", y="Value", color=label_col,
                    markers=True, title=f"{selected_sheet}: trend by year"
                )
            elif chart_type == "Bar chart":
                fig = px.bar(
                    chart_df, x="Year", y="Value", color=label_col,
                    barmode="group", title=f"{selected_sheet}: values by year"
                )
            else:
                fig = px.area(
                    chart_df, x="Year", y="Value", color=label_col,
                    title=f"{selected_sheet}: trend by year"
                )
            fig.update_layout(
                xaxis_title="Year",
                yaxis_title="Value (unit as stated in source table)",
                legend_title="Indicator / Product",
                hovermode="x unified",
            )
            st.plotly_chart(fig, use_container_width=True)

        st.markdown("#### Compare two years")
        left, right = st.columns(2)
        year_x = left.selectbox("First year", year_cols, index=0, key="year_x")
        year_y = right.selectbox(
            "Second year", year_cols,
            index=len(year_cols) - 1, key="year_y"
        )
        compare = df[[label_col, year_x, year_y]].copy()
        compare[year_x] = pd.to_numeric(compare[year_x], errors="coerce")
        compare[year_y] = pd.to_numeric(compare[year_y], errors="coerce")
        compare = compare.dropna(subset=[year_x, year_y])
        compare = compare[
            ~compare[label_col].astype(str).str.contains("total", case=False, na=False)
        ]
        if not compare.empty:
            scatter = px.scatter(
                compare, x=year_x, y=year_y, color=label_col,
                hover_name=label_col,
                title=f"Comparison: {year_x} vs {year_y}",
                labels={
                    year_x: f"Value in {year_x}",
                    year_y: f"Value in {year_y}",
                },
            )
            st.plotly_chart(scatter, use_container_width=True)
    else:
        st.info(
            "This worksheet does not have a standard year-column layout. "
            "Its data is still available in the Data table tab."
        )

with tab_analysis:
    st.subheader("Statistical summary")
    numeric_df = df[year_cols].apply(pd.to_numeric, errors="coerce") if year_cols else df.select_dtypes(include="number")

    if not numeric_df.empty:
        st.dataframe(numeric_df.describe().T, use_container_width=True)
        if year_cols:
            selected_year = st.selectbox("Select a year for ranking", year_cols, key="ranking_year")
            ranking = df[[label_col, selected_year]].copy()
            ranking[selected_year] = pd.to_numeric(ranking[selected_year], errors="coerce")
            ranking = ranking.dropna().sort_values(selected_year, ascending=False)
            st.markdown(f"#### Highest values in {selected_year}")
            st.dataframe(ranking.head(10), use_container_width=True, hide_index=True)

            if not ranking.empty:
                highest = ranking.iloc[0]
                st.write(
                    f"**Highest listed value:** {highest[label_col]} "
                    f"({float(highest[selected_year]):,.2f})"
                )
    else:
        st.info("No numeric columns were detected for statistical summary.")

st.divider()
st.caption(
    f"Source file: {source_name} · Worksheet: {selected_sheet}. "
    "The dashboard displays the workbook's values; interpret units and revision marks "
    "using the notes in the original statistical publication."
)
