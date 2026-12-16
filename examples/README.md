# Distributor pricing review

These files come from a fresh local run with synthetic orders. You can check the result in Excel without running the app.

| File | Where to start |
| --- | --- |
| [DataBridge-review.xlsx](DataBridge-review.xlsx) | Open **Overview** to compare both runs. Follow **Exceptions** to the 150 affected orders. |
| [Distributor_Pricing.xlsx](Distributor_Pricing.xlsx) | Inspect cells E2 and F2. Excel recalculates the formulas when the workbook opens. |
| [expected.csv](expected.csv) | Look up SO-0001 and SO-0151 in the independent ledger. |

## Check one order in each group

| Order | Source row | Cases | Reference net | First run | Corrected |
| --- | ---: | ---: | ---: | ---: | ---: |
| SO-0001 | 2 | 100 | ₹9,000 | ₹8,000 | ₹9,000 |
| SO-0151 | 152 | 50 | ₹5,000 | ₹5,000 | ₹5,000 |

Both orders use a list price of ₹100 per case. Only the first order qualifies for the 10% discount. The first run deliberately doubles the discount in SQL. The workbook itself stays unchanged.

In **Exceptions**, subtract the sum of column F from the sum of column I. The difference is −₹1,50,000. Run 2 has zero exceptions and awaits an owner decision. The example stops before approval.

The [generator](../bridge/demo.py) writes the reference using fixed net prices of ₹90 and ₹100 per case. To reproduce the export, start the [local demo](../README.md#quick-start), correct run 1 and click **Export Excel**.
