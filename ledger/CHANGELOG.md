# Ledger changelog

Ledger releases are git tags `ledger-vYYYY.MM.N`. Each entry lists added, changed and removed records.
Run `pv drift --from <old tag> --to <new tag>` to see the decision impact on saved cases.

## ledger-v2026.12.0 — 2026-12-11

40 entries / 36 record ids (3 earlier entries kept as history). Scheduled re-verification of the 12 records
due 2027-01-07 (100-day SLA). Sources were re-fetched on 2026-12-11 where reachable, and a source was re-dated
only where its excerpt was re-confirmed on that day's page. Not re-verified, so they keep 2026-09-29: the three
ICAP excerpts in `fed.carbon.benchmark_path` and the Finance submissions-paragraph excerpt in
`fed.ct_itc.domestic_content` (pages loaded, excerpts not re-quoted), and *The Logic* in `fed.cgf.ccfd` (paywalled;
text not readable). GGPPA Schedule 4 (not a due record) could not be fetched (DNS failure). Decision impact on the golden cases (`pv drift --from
ledger-v2026.10.2`): no flips; `golden_hp_qc` base NPV +$64,654 (149,867 → 214,520, still GO) from the new
auction settlement; AB and BC base NPVs unchanged (the headline path only moves the upper-bound band: levelized
123.08 → 121.83 $/t). Cases dated before 2026-12-11 still see the October entries and reproduce their October
results.

Changed (new entries; the previous entries are kept as history)
- `qc.spede.auction_obs` (new observation entry): November 2026 Joint Auction #49 (held 2026-11-18, report
  2026-11-25) follows #48: settlement C$45.11 → C$46.99, reserve C$38.81 → C$39.93 (USD 32.88 / 27.94 at 1.4291 CAD/USD). Primary:
  CARB/MELCCPBFP summary results report, Table 4; Québec news release.
- `fed.carbon.benchmark_path` (`supersedes`; still announced; confidence medium → high): 2028–2029 = 100 and
  2031–2034 = 118/121/124/127 added from primary sources (canada.ca federal benchmark page, May 15, 2026 trajectory; Canada–
  Alberta Implementation Agreement s. 1.2.1.1). Before, 2028–2029 were linearly interpolated (105/110). The full
  updated benchmark has not been published; GGPPA Schedule 4 could not be re-fetched (DNS failure).
- `fed.ct_itc.domestic_content` (`supersedes`; still proposed): Budget 2026 proposes a domestic
  content **bonus** of up to 10 points (CT ITC) and 5 points (CE ITC), parameters set after a 60-day
  consultation. Not used by the kernel.

Re-verified (value, status and `recorded_at` unchanged; sources re-dated or added)
- `ab.tier.floor` — still **announced**: no floor regulation filed or gazetted as of 2026-12-11 (target
  2026-12-31). Adds the Implementation Agreement (s. 1.2.3.4–1.2.3.5) as a primary source. Re-check in January
  2027: enactment flips `golden_ab_abatement_ccfd`.
- `ab.tier.fund_price` (2027+ announced entry), `ab.tier.dic_cap`, `ab.ccfd.joint_pool` — Implementation
  Agreement added as a primary source; no ministerial order for the 2027 fund price, no direct-investment standard,
  no CCfD program launch found. Corrected excerpts: EY's post-2035 escalation is prose, not a table row; the
  joint-pool excerpt is now two contiguous passages.
- `ab.tier.credit_obs`, `bc.obps.credit_obs`, `fed.obps.credit_obs`, `on.eps.epu_obs` — secondary quotes
  re-confirmed; no newer dated public price found (Climate Decode 2026-07-03 repeats the BC ~$65 figure).
- `fed.cgf.ccfd` — Finance release re-confirmed; no change to the $7B allocation found.

Kernel/tooling (D19): `supersedes` is implemented for corrections of the same status and period, and earlier
observations count as history (see RECORD_FORMAT.md, "Re-verification"). The ledger export gains a `current`
field/column. Golden cases and case templates move to `as_of: 2026-12-11`; SLA/queue tests derive their dates
from the ledger; a regression test checks that the golden cases at `as_of: 2026-10-15` still reproduce their
October NPVs.

Not changed, for review
- Budget 2026 also proposes extending the CT and CE ITCs to the end of 2040 (CT phase-out to 15% in 2040, not
  2034). `fed.ct_itc.rate_schedule` (in_force) is unchanged until enacted.

## ledger-v2026.10.2 — 2026-10-06

37 entries / 36 record ids. Decision impact on the golden cases (`pv drift --from ledger-v2026.10.0`): no NPV
or decision changes (all three cases are in service in 2026, inside the 100% window).

Changed
- `fed.cca.expensing` (in_force, confidence medium → high): adds the 2030–2033 phase-out, 0.75 (2030–2031)
  and 0.55 (2032–2033), the first-year fraction for Class 43.1 derived from Income Tax Regulations
  s. 1100(2), element A.1 (factors 2 1/3, 1 1/2, 5/6 at a 30% rate, no half-year rule), with the window from
  s. 1104(4.01) (acquired after 2024, available for use before 2034). Primary text fetched 2026-10-06
  (Regulations current to 2026-09-21). Resolves D4.
- `fed.cca.expensing_classes`: Class 53 is now `1.0` (a fixed first-year fraction: A.1(f)(i) factor 1 at a
  50% rate in every window year) instead of following the 43.1 phase-out. Class 43.2 confirmed absent
  (not in A.1). Primary sources added.
- `fed.ccus_itc.rates`: `proposed` → `in_force` (confidence medium → high, freshness statute). Primary
  source: Income Tax Act s. 127.44(1), "specified percentage" (Act current to 2026-09-21, last amended
  2026-06-18), which states 60/50/37.5% to the end of 2035 and 30/25/18.75% for 2036–2040. Resolves D2.

Kernel (v0.2.1, same release): an enhanced first-year deduction is now the whole year-1 claim; the
remainder starts declining balance in year 2 (D18). Before, a phase-out fraction below 100% also got a
half-rate claim on the remainder in year 1.

Still not included (user input required)
- `ref.gas.delivered` — supply `prices.natural_gas_gj`.
- `bc.carbon_tax` — unused by the kernel.

## ledger-v2026.10.1 — 2026-09-30

37 entries / 36 record ids. Decision impact on the golden cases (`pv drift --from ledger-v2026.10.0`): no NPV
or decision changes; heat-pump cases now report grid emissions from the ledger instead of a user override.

Added
- `fed.nir.grid_ef` (observation): provincial grid **consumption** intensity, data year 2024 (ECCC marks it
  preliminary): QC 2.565, ON 73.313, AB 346.102, BC 18.064 g CO2e/kWh. Primary source: NIR 1990–2024
  Annex 7 xlsx (ECCC Data Mart, published 2026-04-14), Tables A7–6/7/10/11. Resolves D1 for this record.
- `fed.ce_itc.rate` (in_force): 15% for clean electricity property acquired 2024-04-16 to 2034-12-31.
  Primary source: Income Tax Act s. 127.491(1), "specified percentage" (Act current to 2026-09-21).
  Entity eligibility and the labour rule are not modelled (the kernel warns). Resolves D1 for this record.
- `fed.cca.expensing_classes` (in_force): Classes 43.1, 53, 54, 55, 56 eligible for the immediate-expensing
  first-year deduction (EY on Bill C-15, re-fetched 2026-09-30; Finance Canada release). Previously hard-coded
  in the kernel; ledgers without this record fall back to {43.1, 53}.

Still not included (user input required)
- `ref.gas.delivered` — supply `prices.natural_gas_gj`.
- `bc.carbon_tax` — unused by the kernel.
- `fed.cca.expensing` 2030–2033 phase-out percentages — override for in-service years 2030–2033.

## ledger-v2026.10.0 — 2026-09-29 (seed, v0.1)

First release: 34 entries / 33 record ids, federal + AB/ON/BC/QC. Every value was read from a source
fetched on 2026-09-29 (retrieved date on each source). Human tax review of ITC/CCA records is pending
(plan §6); records carry `reviewer: ... human tax review pending`.

Added
- Federal carbon: `fed.carbon.benchmark_path` (announced), `fed.ggppa.schedule4`, `fed.fuel_charge`,
  `fed.obps.thresholds`, `fed.obps.credit_obs` (observation).
- Federal tax: `fed.ct_itc.rate_schedule`, `fed.ct_itc.labour_rate`, `fed.ct_itc.entities`,
  `fed.ct_itc.eligibility_classes`, `fed.ct_itc.domestic_content` (proposed), `fed.ccus_itc.rates`
  (proposed: only secondary sources state the rates), `fed.cca.expensing`, `fed.cca.class_rates`.
- Factors and instruments: `fed.nir.gas_ef` (province-specific, ECCC emission factors v4.0),
  `fed.cgf.ccfd`, `ab.ccfd.joint_pool` (announced).
- AB: `ab.tier.fund_price` (2026 in_force; 2027+ announced), `ab.tier.floor` (announced),
  `ab.tier.credit_obs`, `ab.tier.dic_cap` (announced), `ab.tier.threshold`.
- ON: `on.eps.price_schedule`, `on.eps.epu_obs`, `on.eps.thresholds`.
- BC: `bc.obps.price`, `bc.obps.credit_obs`, `bc.obps.threshold`.
- QC: `qc.spede.coverage`, `qc.spede.auction_obs`, `qc.spede.reserve_escalation`.
- Reference: `ref.tax.corporate`, `ref.electricity.large`, `ref.electricity.medium`.

Not included (could not be verified within the fetch budget; the kernel requires a user input instead)
- `fed.nir.grid_ef` — supply `overrides: [{record: fed.nir.grid_ef, ...}]` or use `grid_factor: marginal`.
- `fed.ce_itc.rate` — required only for `itc_measure: ce` (override).
- `bc.carbon_tax` — not used by the kernel (non-covered BC sites already realize $0).
- `ref.gas.delivered` — supply `prices.natural_gas_gj` (user tariff).

Known gaps recorded in notes
- `fed.carbon.benchmark_path`: 2028–29 and 2031–39 not stated by the fetched source; the kernel
  interpolates linearly between stated years.
- `fed.cca.expensing`: 2030–2033 phase-out percentages not stated; in-service in 2030–2033 requires an override.
- `fed.ct_itc.eligibility_classes`: process/waste-heat heat pumps and electric boilers are `not_listed`.
