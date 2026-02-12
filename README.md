# Commercial Real Estate Valuation App (MVP)

This is a Streamlit MVP for underwriting multifamily properties first, with a structure that can be extended to additional commercial asset types.

## What it does

- Uploads operating data files:
  - Rent roll (`.csv`)
  - Budget (`.csv`)
  - Capital plan (`.csv`)
- Allows manual input of valuation assumptions:
  - Discount rate
  - Terminal cap rate
  - Market rent growth
  - Hold period
  - Manual market rent override
  - Manual NOI override
- Generates a valuation using:
  - Annual DCF cash flow projection
  - Terminal value (`Year N+1 NOI / terminal cap rate`)

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Expected CSV columns

Rent roll:
- `monthly_rent` (or `rent`, `current_rent`)

Budget:
- `gross_potential_rent`
- `other_income` (optional)
- `vacancy_loss` (optional)
- `operating_expenses`

Capital plan:
- `year`
- `amount`

## Notes

- If manual market rent / NOI are entered, those override uploaded values.
- If NOI margin cannot be inferred from input data, the app uses `55%` as a fallback underwriting margin.
- This is an underwriting starter, not a full appraisal/compliance model.
