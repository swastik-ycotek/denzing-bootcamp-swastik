# Warehouse schema

The Gold layer of the Northline retail warehouse, in the `GOLD` schema of Snowflake; the connection
already opens the right database. One sales fact, one weekly aggregate and fifteen dimensions in a
snowflake schema. Read [rules.md](rules.md) before writing SQL against it.

Sales start on 2024-01-01 and run to the last load; `MAX(DAY_KY)` in `FCT_SALES` is the latest sale
day. All amounts are in US dollars.

Every table also carries `SRC_SYS_CD`, `BATCH_ID`, `REC_INS_TS` and `REC_UPDT_TS`. They record the
load, not the business, so they are left out below; on `FCT_SALES`, `SRC_SYS_CD` is the sales system.

## GOLD.FCT_SALES
One row per completed sale or return line on a store ticket or web order: one item, at one location,
on one day. Voided lines and cancelled or pending web orders are not in it.

| Column | Meaning |
|---|---|
| `TXN_ID` | The ticket or web order, such as `XSTORE-1101-20240101-1` or `OMS-W24010100000`. One transaction has several lines |
| `TXN_LINE_NBR` | Line number within the transaction |
| `DAY_KY` | Joins `DIM_DAY.DAY_KY`; the sale day as YYYYMMDD |
| `ITEM_KY` | Joins `DIM_ITEM.ITEM_KY`: the item version on the day of the sale |
| `LOCN_KY` | Joins `DIM_LOCN.LOCN_KY`: the location version on the day of the sale |
| `WH_KY` | Joins `DIM_WH.WH_KY`: the distribution centre that shipped a web line; `-1` on store sales |
| `CUSTOMER_KY` | Joins `DIM_CUSTOMER.CUSTOMER_KY`: the loyalty customer; `-1` when the shopper isn't a member. Every line of a transaction has the same customer |
| `RTN_FLG` | TRUE on a return line |
| `SLS_QTY` | Quantity in the item's unit of measure, three decimals; negative on a return |
| `UNIT_PRC_AMT` | Price per unit actually charged |
| `GROSS_SLS_AMT` | Quantity × price, before discount; negative on a return |
| `DISC_AMT` | Discount on the line; 0 when there is none, and always 0 on a return |
| `SLS_AMT` | Net sales: `GROSS_SLS_AMT - DISC_AMT` on every row |
| `SRC_SYS_CD` | Sales system: `XSTORE` (company stores), `NCR` (franchise stores), `OMS` (web) |

## GOLD.FCT_AGG_SALES_WK
One row per subclass, location and week, summed from `FCT_SALES`: `WK_KY`, `SUBCLASS_KY`, `LOCN_KY`,
`SLS_QTY`, `SLS_AMT`.

## Calendar
Seeded for 2020 to 2030. The keys are readable dates, so they can be filtered directly.
- **GOLD.DIM_DAY**, one row per day: `DAY_KY` (YYYYMMDD), `CAL_DT`, `WK_KY`, `MTH_KY`.
- **GOLD.DIM_WEEK**, one row per Monday-to-Sunday week: `WK_KY` (the Monday as YYYYMMDD), `WK_START_DT`.
- **GOLD.DIM_MONTH**, one row per month: `MTH_KY` (YYYYMM), `MTH_NBR` (1 to 12), `YR_KY`.
- **GOLD.DIM_YEAR**, one row per year: `YR_KY` (the year).

There is no quarter or ISO week column; derive them from `CAL_DT` (see rules.md).

## Product hierarchy
`DIM_DEPT` → `DIM_CLASS` → `DIM_SUBCLASS` → `DIM_ITEM`, joined on the `_KY` columns.
- **GOLD.DIM_ITEM**, one row per item **version**: `ITEM_KY` (surrogate), `ITEM_ID` (the business
  item), `ITEM_NM`, `BRAND_NM`, `SIZE_NM`, `COLOUR_CD`, `UOM_CD` (`EA` each, `CS` case),
  `ITEM_STATUS_CD`, `SUBCLASS_KY`, `CURR_FLG`, `EFF_FROM_DT`, `EFF_TO_DT`. `BRAND_NM` and
  `SUBCLASS_KY` keep history.
- **GOLD.DIM_SUBCLASS**: `SUBCLASS_KY`, `SUBCLASS_ID`, `SUBCLASS_NM`, `CLASS_KY`.
- **GOLD.DIM_CLASS**: `CLASS_KY`, `CLASS_ID`, `CLASS_NM`, `DEPT_KY`.
- **GOLD.DIM_DEPT**: `DEPT_KY`, `DEPT_ID`, `DEPT_NM` (such as `Womens Apparel`, `Lawn & Garden`),
  `GROUP_NM`, `DIVISION_NM`.

Subclass, class and department each have a `-1` `Unknown` row for items whose hierarchy is missing.

## Organisation hierarchy
`DIM_CHAIN` → `DIM_AREA` → `DIM_REGION` → `DIM_DISTRICT` → `DIM_LOCN`, joined on the `_KY` columns.
- **GOLD.DIM_LOCN**, one row per location **version**: `LOCN_KY` (surrogate), `LOCN_ID` (the
  business location, such as `1101`), `LOCN_NM`, `LOCN_TYP` (`C` Company Store, `F` Franchise Store,
  `W` Web Store), `DISTRICT_KY`, `CURRENCY_CD`, `COUNTRY_CD`, `CITY_NM`, `COMP_FLG` (comparable store),
  `OPEN_DT`, `CLOSE_DT`, `CURR_FLG`, `EFF_FROM_DT`, `EFF_TO_DT`. `LOCN_TYP` and `DISTRICT_KY` keep
  history.
- **GOLD.DIM_DISTRICT**: `DISTRICT_KY`, `DISTRICT_ID`, `DISTRICT_NM` (such as `Northeast D1`), `REGION_KY`.
- **GOLD.DIM_REGION**: `REGION_KY`, `REGION_ID`, `REGION_NM` (such as `Northeast`, `Pacific`), `AREA_KY`.
- **GOLD.DIM_AREA**: `AREA_KY`, `AREA_ID`, `AREA_NM` (`East`, `Central`, `West`, `Canada`), `CHAIN_KY`.
- **GOLD.DIM_CHAIN**: `CHAIN_KY`, `CHAIN_ID`, `CHAIN_NM` (`NORTHLINE`).

The web store (`LOCN_TYP` `W`) belongs to a district like any other location.

## GOLD.DIM_WH
Distribution centres that ship web orders: `WH_KY`, `WH_ID`, `WH_NM`, `STATE_CD`, `COUNTRY_CD`.
`-1` is `Not applicable`, for store sales.

## GOLD.DIM_CUSTOMER
One row per loyalty customer, with no history: `CUSTOMER_KY` (surrogate), `CUSTOMER_ID` (such as
`C0042`), `FULL_NM`, `EMAIL_ADDR`, `PHONE_NBR`, `TIER_CD` (`SILVER` or `GOLD`). `-1` is
`Not a member`, for sales to shoppers outside the programme. `FULL_NM`, `EMAIL_ADDR` and
`PHONE_NBR` are personal data.
