# Rules for querying the warehouse

## The tables

The Gold layer of the Northline retail warehouse: one sales fact, a weekly aggregate and fifteen
dimensions in the `GOLD` schema. `describe_table` lists their columns; this says what the database can't.

- **`FCT_SALES`**: one row per completed sale or return line on a store ticket or web order; voided
  lines and cancelled or pending orders are not in it. `TXN_ID` is the ticket or order, so one
  transaction has several lines. `SRC_SYS_CD` is the sales system: `XSTORE` company stores, `NCR`
  franchise stores, `OMS` web. All amounts are in US dollars, and sales start on 2024-01-01.
- **Keys from the fact**: `DAY_KY` → `DIM_DAY`, `ITEM_KY` → `DIM_ITEM`, `LOCN_KY` → `DIM_LOCN`,
  `WH_KY` → `DIM_WH` (the distribution centre that shipped a web line), `CUSTOMER_KY` → `DIM_CUSTOMER`.
- **Customers**: `DIM_CUSTOMER` has one row per loyalty customer, with `CUSTOMER_ID` (such as `C0042`)
  and `TIER_CD` (`SILVER` or `GOLD`). `FULL_NM`, `EMAIL_ADDR` and `PHONE_NBR` are personal data, and
  the warehouse returns them masked as `[NAME]`, `[EMAIL]` and `[PHONE]`.
- **Calendar keys are readable dates**: `DAY_KY` YYYYMMDD, `WK_KY` the week's Monday as YYYYMMDD,
  `MTH_KY` YYYYMM, `YR_KY` the year. `DIM_DAY` → `DIM_WEEK` and `DIM_DAY` → `DIM_MONTH` → `DIM_YEAR`.
- **Product**: `DIM_ITEM` → `DIM_SUBCLASS` → `DIM_CLASS` → `DIM_DEPT`, joined on the `_KY` columns.
  Names are in `ITEM_NM`, `SUBCLASS_NM`, `CLASS_NM`, `DEPT_NM`. `UOM_CD` is `EA` each or `CS` case.
- **Organisation**: `DIM_LOCN` → `DIM_DISTRICT` → `DIM_REGION` → `DIM_AREA` → `DIM_CHAIN`, joined on
  the `_KY` columns. `LOCN_ID` is the store number; `COMP_FLG` marks a comparable store.
- **History**: `DIM_ITEM` (`BRAND_NM`, `SUBCLASS_KY`) and `DIM_LOCN` (`LOCN_TYP`, `DISTRICT_KY`) keep
  one row per version, with `CURR_FLG`, `EFF_FROM_DT` and `EFF_TO_DT`. No other table keeps history.
- **`-1` rows**: `WH_KY = -1` is a store sale, `CUSTOMER_KY = -1` a shopper outside the loyalty
  programme, and `-1` in the product hierarchy an item whose hierarchy is unknown.
- **Load columns**: `SRC_SYS_CD`, `BATCH_ID`, `REC_INS_TS` and `REC_UPDT_TS` record the load, not the
  business; ignore them, except `SRC_SYS_CD` on `FCT_SALES`.

## Rules

Each rule comes with the reason, so you can tell when it applies.

1. **Write Snowflake SQL and name tables with their schema.** Use `GOLD.FCT_SALES`, not `FCT_SALES`,
   and unquoted names. The warehouse is Snowflake, and only the `GOLD` schema can be read.
2. **Use the sale day.** Filter `FCT_SALES.DAY_KY` directly, such as
   `DAY_KY BETWEEN 20260701 AND 20260930`, or join it to `DIM_DAY` for `CAL_DT`. `DAY_KY` is the day
   the sale happened, which is how trading is always reported.
   - To show a day in the result, select a date: `DIM_DAY.CAL_DT`, or
     `TO_DATE(DAY_KY::VARCHAR, 'YYYYMMDD')`. Never show `DAY_KY`, `WK_KY` or `MTH_KY` themselves:
     they are numbers, so 20260101 would read as 20,260,101.
3. **Quarters, months and years are calendar ones.** Take them from `CAL_DT` with `QUARTER()`,
   `MONTH()` and `YEAR()`, or from `DIM_MONTH`. There is no quarter column.
4. **Weeks are ISO weeks, Monday to Sunday.** Group by `DIM_DAY.WK_KY`, the week's Monday, or use
   `WEEKISO(CAL_DT)` with `YEAROFWEEKISO(CAL_DT)`, never `YEAR()`, because a week belongs to the year
   that holds its Thursday.
5. **Report items and locations as they were on the day of the sale.** Join `FCT_SALES` to `DIM_ITEM`
   on `ITEM_KY` and to `DIM_LOCN` on `LOCN_KY`, then up the hierarchy on the `_KY` columns. That is how
   the reports count: a moved store's past sales stay in its old district, and an item's past sales
   keep the brand and subclass it had then.
   - Only when the question asks for today's hierarchy, join to the current row through the business
     id instead: `DIM_ITEM` on `ITEM_ID` with `CURR_FLG`, `DIM_LOCN` on `LOCN_ID` with `CURR_FLG`.
   - Never join `FCT_SALES` to every version of an item or location: totals then count some sales twice.
   - Count or rank items and locations by `ITEM_ID` and `LOCN_ID`, not by their keys, because one
     item or location can have several versions.
6. **Returns are negative lines.** On a return, `RTN_FLG` is TRUE and quantity and amounts are
   negative, with no discount. Sum them in; don't filter them out unless the question asks for sales
   before returns.
7. **Net Sales is Gross Sales minus Discount.** `SUM(GROSS_SLS_AMT - DISC_AMT)`, which equals
   `SUM(SLS_AMT)` on every row.
8. **Quantities mix eaches and cases.** `SLS_QTY` is in the item's `UOM_CD`, so 1 on a 12-pack is one
   case, and some items sell in fractions. Say so when a total of units spans many departments.
9. **Channel is the location type.** `DIM_LOCN.LOCN_TYP`: `C` Company Store, `F` Franchise Store,
   `W` Web Store; use those names in answers. The web store belongs to a district like any other
   location, so district, region and area totals include web sales unless filtered on `LOCN_TYP`.
10. **Use `FCT_AGG_SALES_WK` for weeks only.** Weeks can cross a month, quarter or year boundary, so
    anything by month, quarter or year reads `FCT_SALES`.
11. **Data runs up to the latest sale day.** Find it with `MAX(DAY_KY)` from `FCT_SALES`; never
    assume it. "Today" means the day after it, and "this month", "last month" or "this quarter" count
    from it, never from the calendar.
12. **A period still in progress runs to the latest sale day.** The current quarter is quarter to
    date: from its first day to the latest sale day, and it is compared with the same days a year
    earlier, never with a whole quarter.
13. **Leave out non-members when the question is about customers.** Sales to shoppers outside the
    loyalty programme carry `CUSTOMER_KY = -1`, so filter `CUSTOMER_KY <> -1` to count or rank
    customers, and count them by `CUSTOMER_ID`. Total sales still include every line.
14. **Personal data comes back masked.** Customers' names, emails and phones arrive as `[NAME]`,
    `[EMAIL]` and `[PHONE]`, on purpose: never try to get the real values another way. To point at a
    customer, use `CUSTOMER_ID`.

