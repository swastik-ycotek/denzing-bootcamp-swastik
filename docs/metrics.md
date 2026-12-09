# Metric definitions

The business's own definitions. Use these formulas exactly.
Each definition sits on one line. Columns are on `GOLD.FCT_SALES` unless named otherwise.

## Base measures
- **Gross Sales**: sum of `GROSS_SLS_AMT`, net of returns.
- **Discount**: sum of `DISC_AMT`. Returns carry no discount.
- **Net Sales**: Gross Sales minus Discount, the amount paid. `SUM(SLS_AMT)` gives the same number.
- **Units**: sum of `SLS_QTY`, net of returns. It mixes eaches and cases (see rules.md).
- **Transaction_count**: count of distinct `TXN_ID`.
- **Active Locations**: count of distinct `LOCN_ID` with non-zero Net Sales in the period.

## Derived measures
- **ABV** (Average Basket Value): Net Sales ÷ Transaction_count.
- **UPT** (Units per Transaction): Units ÷ Transaction_count.
- **ASP** (Average Selling Price): Net Sales ÷ Units.
- **Discount %**: Discount ÷ Gross Sales. A rise is bad news, unlike every other measure here.
- **Sales per Location**: Net Sales ÷ Active Locations.
- **Contribution %**: a row's Net Sales ÷ Net Sales of all the rows shown.
- **Top N**: rank departments by Net Sales, show the top N, and add the rest together as "Other".

## Customers
- **Customers**: count of distinct `CUSTOMER_ID` with `CUSTOMER_KY <> -1` in the period.
- **Customer Spend**: Net Sales per `CUSTOMER_ID`, members only.
- **Member Sales %**: Net Sales on lines with `CUSTOMER_KY <> -1` ÷ Net Sales.

## Periods
- **Quarter to date**: from the quarter's first day to its last day or the latest sale day, whichever comes first.
- **Running Total in Quarter**: cumulative sum by day of the quarter, from its first day, stopping at the latest sale day.
- **PY**: the same metric on the matching days one year earlier: the same ISO week and day of the week in the ISO year before (`YEAROFWEEKISO - 1`, same `WEEKISO`, same `DAYOFWEEKISO`), so a Monday compares with a Monday. A day has no PY when it is after the latest sale day, falls in the first calendar year of sales, or is in ISO week 53 and the year before has none.
- **YoY**: this period minus PY. For Discount % it is the difference in percentage points.
- **YoY %**: YoY ÷ PY. Not used for Discount %, whose change is given in points.
- **QoQ**: this quarter minus the quarter before it; **QoQ %** is QoQ ÷ the quarter before.
- **Like for Like (LFL)**: Net Sales of quarter to date and its PY, counting only locations with non-zero Net Sales in both; **LFL YoY %** is (LFL Net Sales − LFL PY Net Sales) ÷ LFL PY Net Sales.

## Item performance bands
- **Performance Band**: rank items (by `ITEM_ID`) with positive Net Sales in the period, highest first. An item is Band A while the items ranked above it make up less than 80% of their total Net Sales, Band B while they make up less than 95%, and Band C after that. Items with zero or negative Net Sales are Band D.
- **Band recalculation**: bands are recalculated per quarter and for whatever department, subclass, region and location type is filtered, so an item can be Band A for the chain and Band C in one region.
- **Items per Band**: count of items sold in the period in each band; **Items per Band %** is that count ÷ all items sold.
- **Sales Mix %**: a band's Net Sales ÷ Net Sales of all bands in the same group.
- **Units Mix %**: the same as Sales Mix %, on Units.
- **Discount Penetration**: Net Sales on lines with `DISC_AMT` > 0 ÷ Net Sales, for the items in the band.
- **Band Changed**: an item whose band differs across the last 4 quarters, counting only quarters in which it sold.

## Formats
- Money in US dollars with thousands separators, such as $1,234,567.
- Discount %, Contribution %, YoY % and the mix measures as percentages to one decimal place.
- UPT to two decimal places.
