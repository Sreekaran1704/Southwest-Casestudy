# Did Southwest's Overhaul Slow Down Its Operation?

A causal study of Southwest Airlines' 2025-2026 policy changes and their effect on flight operations, using U.S. Bureau of Transportation Statistics flight data.

> **Status: pre-registration.** This README records the design *before* any data was downloaded or analyzed. Any later change to these decisions will be logged in the Change Log at the bottom, with the reason.

---

## Question

Did Southwest's switch to paid checked bags (May 2025) and assigned seating (January 2026) slow down its operation, compared with other major airlines flying the same routes?

**Mechanism being tested:** paid checked bags push more luggage into the cabin, and assigned seating changes how passengers board. Both could lengthen the time an aircraft spends at the gate, and delays can cascade through the day.

## Events

| Date | Event | How it applies |
|---|---|---|
| May 28, 2025 | Checked bag fees begin | Tickets **booked** on or after this date, so the effect phases in over the following months. Elite members, cardholders and top fares keep free bags, so treatment is diluted. |
| Jan 27, 2026 | Assigned seating begins | All flights **operating** on or after this date: a sharp cutoff. |
| Apr 2026 | Bag fees increased | Secondary event. |
| Aug 1, 2026 | Flight attendants report 35 min before departure (was 30) on most 737-800 and 737 MAX 8 flights; 737-700 unchanged | Southwest's operational response. Treated as a separate window, since it may offset delays. |

## Data

- **Source:** BTS TranStats, *Reporting Carrier On-Time Performance (1987-present)*
- **Period:** January 2024 to September 2026 (33 months)
- **Unit:** individual flight legs, identified by operating carrier

## Design

### Treated and control groups
- **Treated:** Southwest (WN)
- **Controls:** American (AA), Delta (DL), United (UA), mainline operations only. Their regional partners report under separate carrier codes and are excluded.
- **Why these controls:** they charged for checked bags and used assigned seating throughout the whole period, so they did not change the policies being studied.

### Sample rules
- **Shared routes:** directional airport pairs (e.g. DEN to LAS) where Southwest **and** at least one control carrier operate in at least 90% of months in the study period.
- **Excluded flights:** cancelled and diverted flights are excluded from delay and turn outcomes. Cancellation rate is reported separately.
- **Aircraft turns:** consecutive legs flown by the same tail number on the same date, where the next leg departs from the airport the previous leg arrived at, and the scheduled turn is between 20 and 180 minutes. A turn is attributed to the route of the departing leg.

### Outcomes
**Primary**
- **Turn overrun (minutes):** actual time at the gate minus scheduled time at the gate. Equivalent to the next leg's departure delay minus the previous leg's arrival delay.

**Secondary**
- Departure delay (minutes)
- Arrival delay (minutes)
- Late-aircraft delay (minutes)
- Scheduled turn time (minutes): tests whether Southwest padded its schedule
- Scheduled block time (minutes): same purpose

**Why turn overrun is primary:** raw delays and raw turn times can be changed by schedule padding. Turn overrun measures whether the gate process ran over the time the airline itself planned for it.

### Time windows
| Window | Dates |
|---|---|
| Pre-period | Jan 2024 to Apr 2025 |
| Bag-fee period | Jun 2025 to Jan 26, 2026 (May 2025 excluded as a partial month) |
| Assigned-seating period | Jan 27, 2026 to Jul 2026 |
| Crew-report-change period | Aug 2026 to Sep 2026 (analyzed separately) |

### Estimation
- **Main model:** event study on carrier x route x month data, with carrier x route fixed effects, route x month fixed effects, and Southwest x relative-month indicators.
- **Reference month:** April 2025.
- **Standard errors:** clustered by route. Because only one airline is treated, these are expected to understate uncertainty, so placebo-based inference (below) is reported alongside them.

### Planned robustness checks
1. Placebo event dates within the pre-period
2. Placebo carriers: each control carrier treated as if it were Southwest (note: with 4 carriers the smallest possible placebo p-value is 0.25, so placebo dates are combined with carriers)
3. Excluding November 2025 (FAA-ordered flight cuts during the government shutdown)
4. Excluding July 19 to 25, 2024 (CrowdStrike outage)
5. Narrow window around January 27, 2026 (assigned seating alone)
6. Within Southwest after August 1, 2026: 737-700 vs 737-800 and MAX 8 (tail numbers matched to the FAA aircraft registry)
7. Leisure vs business routes (classification rule to be fixed and logged before the split is run)
8. First flight of the day vs evening flights

## What this study can and cannot show
- **Can show:** whether Southwest's gate and delay performance on competitive routes changed relative to other major airlines after each policy change.
- **Cannot show:** effects on routes Southwest flies alone, individual passenger behavior, or the cost of delays. Results estimate the effect of the policies *as implemented*, including exemptions, not the effect of every passenger paying for bags.

## Repository structure (planned)
```
data/raw/        monthly BTS files (not committed)
data/            built tables (not committed)
src/             download, build and analysis scripts
notebooks/       exploration
output/          charts and result tables
```

## Change Log
| Date | Change | Reason |
|---|---|---|
| | | |
