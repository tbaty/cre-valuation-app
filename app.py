import io
from dataclasses import dataclass
from typing import Optional

import pandas as pd
import streamlit as st


st.set_page_config(page_title="Commercial Real Estate Valuation", layout="wide")


@dataclass
class ValuationInputs:
    discount_rate: float
    terminal_cap_rate: float
    market_rent_growth: float
    hold_period_years: int


RENT_COL_SYNONYMS = {
    "monthly_rent": ["monthly_rent", "rent", "current_rent", "unit_rent", "monthly rent"],
}

BUDGET_COL_SYNONYMS = {
    "gross_potential_rent": ["gross_potential_rent", "gpr", "potential_rent", "gross potential rent"],
    "other_income": ["other_income", "other income"],
    "vacancy_loss": ["vacancy_loss", "vacancy", "vacancy loss"],
    "operating_expenses": ["operating_expenses", "opex", "operating expenses", "expenses"],
}

CAPEX_COL_SYNONYMS = {
    "year": ["year", "period", "hold_year"],
    "amount": ["amount", "capex", "capital", "capital_amount", "capital expenditure"],
}


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    normalized = {c: c.strip().lower().replace(" ", "_") for c in df.columns}
    return df.rename(columns=normalized)


def find_column(df: pd.DataFrame, options: list[str]) -> Optional[str]:
    for option in options:
        if option in df.columns:
            return option
    return None


def sum_numeric_series(series: pd.Series) -> float:
    coerced = pd.to_numeric(series, errors="coerce")
    return float(coerced.fillna(0).sum())


def calculate_market_rent_from_rent_roll(rent_roll_df: Optional[pd.DataFrame]) -> Optional[float]:
    if rent_roll_df is None or rent_roll_df.empty:
        return None

    df = normalize_columns(rent_roll_df)
    rent_col = find_column(df, RENT_COL_SYNONYMS["monthly_rent"])
    if not rent_col:
        return None

    monthly_total = sum_numeric_series(df[rent_col])
    return monthly_total * 12


def extract_budget_noi(budget_df: Optional[pd.DataFrame]) -> Optional[float]:
    if budget_df is None or budget_df.empty:
        return None

    df = normalize_columns(budget_df)

    gpr_col = find_column(df, BUDGET_COL_SYNONYMS["gross_potential_rent"])
    other_income_col = find_column(df, BUDGET_COL_SYNONYMS["other_income"])
    vacancy_col = find_column(df, BUDGET_COL_SYNONYMS["vacancy_loss"])
    opex_col = find_column(df, BUDGET_COL_SYNONYMS["operating_expenses"])

    if not gpr_col or not opex_col:
        return None

    gpr = sum_numeric_series(df[gpr_col])
    other_income = sum_numeric_series(df[other_income_col]) if other_income_col else 0
    vacancy_loss = sum_numeric_series(df[vacancy_col]) if vacancy_col else 0
    opex = sum_numeric_series(df[opex_col])

    return gpr + other_income - vacancy_loss - opex


def prepare_capex_schedule(capex_df: Optional[pd.DataFrame], hold_period: int) -> dict[int, float]:
    default = {year: 0.0 for year in range(1, hold_period + 1)}
    if capex_df is None or capex_df.empty:
        return default

    df = normalize_columns(capex_df)
    year_col = find_column(df, CAPEX_COL_SYNONYMS["year"])
    amount_col = find_column(df, CAPEX_COL_SYNONYMS["amount"])

    if not year_col or not amount_col:
        return default

    df[year_col] = pd.to_numeric(df[year_col], errors="coerce")
    df[amount_col] = pd.to_numeric(df[amount_col], errors="coerce").fillna(0)

    grouped = df.dropna(subset=[year_col]).groupby(year_col)[amount_col].sum()
    for yr, amt in grouped.items():
        iy = int(yr)
        if 1 <= iy <= hold_period:
            default[iy] += float(amt)

    return default


def run_dcf_valuation(
    initial_market_rent: float,
    initial_noi: float,
    capex_schedule: dict[int, float],
    inputs: ValuationInputs,
) -> tuple[pd.DataFrame, float, float, float]:
    rows = []
    present_value_sum = 0.0
    market_rent = initial_market_rent
    noi_margin = (initial_noi / initial_market_rent) if initial_market_rent > 0 else 0.0

    if noi_margin <= 0:
        noi_margin = 0.55

    for year in range(1, inputs.hold_period_years + 1):
        market_rent *= 1 + inputs.market_rent_growth
        noi = market_rent * noi_margin
        capex = capex_schedule.get(year, 0.0)
        levered_cash_flow = noi - capex
        discount_factor = (1 + inputs.discount_rate) ** year
        pv_cash_flow = levered_cash_flow / discount_factor

        present_value_sum += pv_cash_flow

        rows.append(
            {
                "Year": year,
                "Projected Market Rent": market_rent,
                "Projected NOI": noi,
                "CapEx": capex,
                "Cash Flow": levered_cash_flow,
                "Discount Factor": discount_factor,
                "Present Value": pv_cash_flow,
            }
        )

    year_n_noi = rows[-1]["Projected NOI"]
    terminal_noi = year_n_noi * (1 + inputs.market_rent_growth)
    terminal_value = terminal_noi / inputs.terminal_cap_rate
    discounted_terminal_value = terminal_value / ((1 + inputs.discount_rate) ** inputs.hold_period_years)

    total_value = present_value_sum + discounted_terminal_value
    table = pd.DataFrame(rows)

    return table, discounted_terminal_value, total_value, noi_margin


st.title("Commercial Real Estate Valuation")
st.caption("MVP focused on multifamily. Upload operating files, set assumptions, and generate valuation.")

with st.sidebar:
    st.header("Valuation Assumptions")
    discount_rate = st.number_input("Discount Rate (%)", min_value=0.0, max_value=50.0, value=8.0, step=0.1) / 100
    terminal_cap_rate = st.number_input("Terminal Cap Rate (%)", min_value=0.1, max_value=50.0, value=5.0, step=0.1) / 100
    market_rent_growth = st.number_input("Market Rent Growth (%)", min_value=-10.0, max_value=20.0, value=3.0, step=0.1) / 100
    hold_period_years = st.slider("Hold Period (years)", min_value=1, max_value=20, value=10)
    manual_market_rent = st.number_input("Manual Market Rent (Year 1 annual)", min_value=0.0, value=0.0, step=1000.0)
    manual_noi = st.number_input("Manual NOI (Year 1 annual)", min_value=0.0, value=0.0, step=1000.0)

inputs = ValuationInputs(
    discount_rate=discount_rate,
    terminal_cap_rate=terminal_cap_rate,
    market_rent_growth=market_rent_growth,
    hold_period_years=hold_period_years,
)

col1, col2, col3 = st.columns(3)

with col1:
    st.subheader("1) Rent Roll")
    rent_roll_file = st.file_uploader("Upload rent roll CSV", type=["csv"], key="rent_roll")
with col2:
    st.subheader("2) Budget")
    budget_file = st.file_uploader("Upload budget CSV", type=["csv"], key="budget")
with col3:
    st.subheader("3) Capital Plan")
    capex_file = st.file_uploader("Upload capital CSV", type=["csv"], key="capex")

rent_roll_df = pd.read_csv(rent_roll_file) if rent_roll_file else None
budget_df = pd.read_csv(budget_file) if budget_file else None
capex_df = pd.read_csv(capex_file) if capex_file else None

rent_roll_market_rent = calculate_market_rent_from_rent_roll(rent_roll_df)
budget_noi = extract_budget_noi(budget_df)

initial_market_rent = manual_market_rent if manual_market_rent > 0 else (rent_roll_market_rent or 0)
initial_noi = manual_noi if manual_noi > 0 else (budget_noi or 0)

st.divider()

summary_col1, summary_col2, summary_col3 = st.columns(3)
summary_col1.metric("Initial Market Rent", f"${initial_market_rent:,.0f}")
summary_col2.metric("Initial NOI", f"${initial_noi:,.0f}")
summary_col3.metric("Input Source", "Manual override" if manual_market_rent > 0 or manual_noi > 0 else "Uploaded files")

with st.expander("CSV template guidance"):
    st.markdown(
        """
- Rent roll expected column: `monthly_rent` (or `rent`, `current_rent`)
- Budget expected columns: `gross_potential_rent`, `other_income`, `vacancy_loss`, `operating_expenses`
- Capital plan expected columns: `year`, `amount`
"""
    )

can_value = initial_market_rent > 0 and initial_noi > 0

if st.button("Generate Valuation", type="primary", disabled=not can_value):
    capex_schedule = prepare_capex_schedule(capex_df, hold_period_years)
    dcf_table, discounted_terminal, valuation, noi_margin = run_dcf_valuation(
        initial_market_rent=initial_market_rent,
        initial_noi=initial_noi,
        capex_schedule=capex_schedule,
        inputs=inputs,
    )

    out1, out2, out3 = st.columns(3)
    out1.metric("Estimated Property Value", f"${valuation:,.0f}")
    out2.metric("Discounted Terminal Value", f"${discounted_terminal:,.0f}")
    out3.metric("Implied NOI Margin", f"{noi_margin * 100:.1f}%")

    st.subheader("DCF Projection")
    st.dataframe(
        dcf_table.style.format(
            {
                "Projected Market Rent": "${:,.0f}",
                "Projected NOI": "${:,.0f}",
                "CapEx": "${:,.0f}",
                "Cash Flow": "${:,.0f}",
                "Discount Factor": "{:.3f}",
                "Present Value": "${:,.0f}",
            }
        ),
        use_container_width=True,
    )

    csv_buf = io.StringIO()
    dcf_table.to_csv(csv_buf, index=False)
    st.download_button(
        "Download DCF as CSV",
        data=csv_buf.getvalue(),
        file_name="valuation_projection.csv",
        mime="text/csv",
    )

if not can_value:
    st.info("Upload valid files or enter manual market rent and NOI to generate valuation.")
