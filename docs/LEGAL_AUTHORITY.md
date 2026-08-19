# Florida legal authority and executable rule matrix

Status date: **August 17, 2026**
Product profiles: **Florida trust accounting first; Florida probate-estate accounting preserved over the shared ledger**  
Purpose: engineering specification, not legal advice. Every production rule pack and release must be approved by qualified Florida counsel.

## Bottom line

Chapter 2024-216 replaced the former Florida Uniform Principal and Income Act with the **Florida Uniform Fiduciary Income and Principal Act** in chapter 738. Under [Fla. Stat. § 738.804](https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0700-0799/0738/0738.html), the new chapter applies event-by-event to receipts or expenses received or incurred, and disbursements made, after January 1, 2025, whether a trust or estate was established or the asset acquired before or after that date. Earlier events remain governed by the law in effect when they occurred unless the governing instrument or chapter expressly says otherwise.

The synthetic trust pipeline implements a small, explicit subset as a draft engineering rule pack. It is not a complete or counsel-approved implementation. A citation label is never compliance.

## The two legal layers must remain separate

| Layer | Governs | Primary authority | Product responsibility |
|---|---|---|---|
| Trust-report presentation and delivery workflow | What a trust accounting must disclose; conditional limitation, settlement, and discharge processes | Fla. Stat. §§ 736.0813, 736.08135, 736.1008; ch. 2026-54 creating § 736.10081 | Project itemized economic events into a reasonably understandable trust report; select only approved workflow and notice components whose applicability and prerequisites are proven |
| Probate court-accounting presentation | What a probate accounting must disclose and how Summary/Schedules A-E relate | Fla. Prob. R. 5.346 and Appendices A-B | Project correctly classified, itemized economic events into the court profile; provide verification block |
| Fiduciary income/principal allocation | Whether each receipt, expense, disbursement, accrual, allowance, and qualifying adjustment is income, principal, or split | Fla. Stat. ch. 738 | Apply governing-instrument terms first, then the applicable effective-dated statutory rule; preserve authority and judgment |

Section 736.08135 expressly requires income/principal allocation when beneficiary interests are affected, and Rule 5.346's committee note expressly requires Chapter 738 compliance. Presentation and legal character cannot be represented by one `schedule` property.

## Authority hierarchy for each decision

1. **Scope and governing law.** Confirm Florida is the principal place of administration under §§ 738.103-.104 and that the asset belongs to the trust or estate matter.
2. **Event date.** Select the law pack by the legally relevant date under § 738.804. A report crossing January 1, 2025 can require two law packs.
3. **Governing instrument/court order.** Under § 738.201, the trust instrument or, for an estate, the will included in “terms of a trust” by § 738.102(24), generally controls over chapter defaults. Mandatory statutory exceptions must be modeled explicitly.
4. **Specific chapter 738 rule.** Apply the most specific receipt, disbursement, tax, apportionment, or estate-administration provision.
5. **Recorded fiduciary discretion.** A discretionary choice is never an automatic classification. Capture the fiduciary's decision, reasons, considered factors, restrictions, notice/consent if applicable, and reviewer.
6. **Residual default.** Section 738.201(3) generally sends otherwise-unallocated receipts and disbursements to principal; it is not permission to classify an unidentified bank aggregate.

The engine must return `BLOCKED_REVIEW`, not guess, whenever a prerequisite is missing.

## Rule 5.346 report projection

The current [Florida Probate Rules updated July 16, 2026](https://www-media.floridabar.org/uploads/2026/07/Probate-Rules-07-16-26.pdf) retain this Appendix A structure for the probate profile:

| Projection | Contents | Required treatment |
|---|---|---|
| Summary | Starting balance; A receipts; B disbursements; C distributions; D net gain/loss; E ending assets | Separate income and principal columns; totals must roll forward to Schedule E carrying value |
| Schedule A | Receipts not already shown on the inventory | Itemized; income/principal split; sales and carrying-value adjustments do not belong here |
| Schedule B | Amounts paid during the accounting period | Itemized; income/principal split; purchases and carrying-value adjustments do not belong here; display outflows as positive schedule amounts |
| Schedule C | Amounts or assets distributed to beneficiaries | Itemized; income/principal split; in-kind assets shown at inventory/adjusted carrying value |
| Schedule D | Purchases, sales, and carrying-value adjustments | Show sale carrying value, costs, net proceeds, and realized net gain/loss; do not put distributions here |
| Schedule E | Every asset on hand at period end | Asset-level carrying value **and** estimated current value; total carrying value agrees with Summary VI |

Rule 5.346 additionally requires every cash and property transaction, understandable presentation, sufficient detail for significant transactions, separate gain/loss disclosure, disclosure of significant non-accountable changes, and fiduciary verification. Substantial conformity with the model is acceptable; the model is suggested, but the substantive standards are required.

The June 25, 2026 probate-rule amendments in SC2025-1478 become effective October 1, 2026. They change Rule 5.400 wording and related rules but do not amend Rule 5.346's accounting model. The law-update process must still ingest this future-effective ruleset before that date.

## Chapter 738 executable-rule priorities

| Citation | Engineering rule | Required facts or review |
|---|---|---|
| § 738.102(4) | Carrying value is distinct from current value; later acquisitions use acquisition cost; assets may not be arbitrarily written up/down. Estate/date-of-death and specified post-death trust rules require profile-specific facts. | Matter type, receipt/acquisition event, approved opening ledger, appraisals, ownership, acquisition cost |
| § 738.201 | Act in good faith and impartially; instrument controls; statutory defaults follow; qualifying undistributed income is added to principal within 65 days after fiscal year-end unless terms differ. | Will/order terms, beneficiaries and interests, accounting period, fiduciary approval |
| §§ 738.201-.203 | Power to adjust is discretionary and constrained; exercise must be recorded and, for trusts, disclosed as required. | Factors, tax restrictions, fiduciary independence, approval/notice record |
| § 738.401 | Entity distributions are generally income, but noncash property, return of capital/liquidations, RIC/REIT capital-gain distributions, qualifying large public-entity distributions, and special investment-entity cases can be principal or split. | Security/entity type, issuer characterization, tax lot/1099 data, lookback data, starting FMV |
| § 738.404 | Unallocated initial assets, sale/exchange/liquidation/change-in-form proceeds, and specified recoveries generally go to principal. | Economic event type and asset lineage |
| § 738.405 | Rent is income; refundable deposits are held as principal until contractual duties are satisfied. | Lease terms and deposit status |
| § 738.406 | Interest on an obligation is income; disposition/redemption proceeds of the obligation are principal, subject to special sections. | Instrument and payment characterization |
| §§ 738.407-.416 | Special rules govern insurance, deferred compensation/annuities, liquidating assets, natural resources, timber, derivatives/options, asset-backed securities, and other instruments. | Specialized questionnaire; never apply a generic dividend/interest rule |
| §§ 738.501-.507 | Income/principal charging rules cover compensation, administration expenses, insurance, debt principal, sale costs, taxes, reimbursements, depreciation, and tax adjustments. | Payee/purpose, related asset, liquidity, tax treatment, fiduciary choice where allowed |
| § 738.601(3) | Estate-specific rule permits fiduciary discretion for attorney/accountant/fiduciary fees, court costs, administration expenses, and certain death-tax interest; debts, funeral/disposition costs, family allowances, death taxes, and related settlement items are generally principal subject to the will and other law. | Expense class, governing terms, deduction constraints, documented fiduciary election |
| §§ 738.601-.602 | Net income and principal receipts from specifically devised property follow that property; remaining net income is allocated among successors using statutory fractional interests and carrying values, with recomputation for disproportionate principal distributions. | Will gifts, liabilities, beneficiary shares, distribution-date FMV and carrying values |
| §§ 738.701-.703 | Rights to income and pre/post-death apportionment turn on due date, periodicity, daily accrual, record date, and termination date. | Date of death, due/record dates, accrual period, beneficiary interest dates |

Fiduciary accounting income under chapter 738 is not the same thing as federal taxable income or distributable net income. Tax preparation must be a separate future module with its own authorities and reviewer.

## Probate procedural dependencies

- [Fla. Stat. § 733.604](https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0700-0799/0733/Sections/0733.604.html): verified date-of-death inventory; filed estate inventories and accountings are confidential, with specified access.
- Florida Probate Rule 5.340: inventory contents, timing, amendments, service, and valuation explanation.
- Florida Probate Rule 5.345: interim/resigned/removed/curator accounting periods, filing, service, and objections.
- Florida Probate Rule 5.346 and Appendices A-B: contents, accounting standards, model projection, and verification.
- Florida Probate Rules 5.400-.401: final accounting, petition for discharge, plan of distribution, notice and objection workflow.
- Fla. Stat. §§ 733.707, 733.817 and applicable will/court orders: payment priority and tax apportionment are distinct from income/principal classification and need separate rule modules.

## Trust-accounting profile

[Fla. Stat. § 736.08135](https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0700-0799/0736/Sections/0736.08135.html) requires a reasonably understandable trust report showing transactions, realized gains/losses, receipts/disbursements, two values for assets, liabilities, significant non-accountable changes, and income/principal allocation when beneficiary interests are affected. A final accounting must include a plan for undistributed assets. Section 736.0813 generally requires accountings to qualified beneficiaries at least annually for an irrevocable trust and on termination or trustee change, subject to its exceptions and waivers.

Chapter 2026-54, approved and effective April 29, 2026, created § 736.10081. It supplies an additional nonjudicial settlement-and-discharge path only when its applicability and prerequisites are met. The act applies to trusts that are irrevocable or become irrevocable on or after April 29, 2026; the [official Senate bill summary](https://www.flsenate.gov/Committees/billsummaries/2026/html/895) explains this as currently irrevocable trusts plus trusts that become irrevocable after the effective date. Among other requirements, the trustee must be in substantial compliance with § 736.0813; the trust must terminate or the trustee must resign or be removed after the six-month acceptance condition; the disclosure document must contain the required trustee information, distribution plan, debts/expenses/taxes, reserve, applicable accounting, status statement, and statutory notice; it must be sent to the specified recipients using the required delivery process; and no timely written objection may be received. The statute's 60-day objection period is therefore not a general trust-accounting objection period and must never be inserted merely because an accounting is final.

Section 736.1008 remains a separate limitation mechanism for adequately disclosed matters and generally uses a six-month period when its disclosure-document and notice requirements are satisfied. Fiducia must model §§ 736.1008 and 736.10081 as different workflows with different applicability, facts, recipients, notices, and effects. The 2018 synthetic trust is currently irrevocable and therefore within the new act's trust-type scope, but its annual accounting has no termination or trustee resignation/removal trigger and requests neither workflow.

`fl_trust` is the complete first product target. Its current executable rule/report subset remains research-stage. It uses the shared canonical ledger and Chapter 738 engine but owns its legal intake, annual/final workflow, beneficiary delivery, liability/non-accountable-change disclosures, and conditional notice logic. It must not reuse probate captions, petitions, objection language, verification, or discharge workflow.

The Estateably/Florida Lawyers Support Services sample reviewed in [REFERENCE_OUTPUT_REVIEW.md](REFERENCE_OUTPUT_REVIEW.md) is secondary vendor material. It corroborates a familiar Summary/A-E presentation but has no place in the authority-precedence chain. Its trust-specific notice cites § 736.1008 while using a 60-day period; that pairing is not supported by the current text of § 736.1008. Section 736.10081 now supplies a conditional 60-day process for a narrower class of trusts and events, but the sample's example classifications, wording, and mixed 2023-2026 accounting period still must not be imported as rules.

## Authoritative source register

| Authority | Effective/retrieved | URL | Use |
|---|---|---|---|
| Ch. 2024-216, Laws of Florida | Effective 2025-01-01 | [Session law](https://laws.flrules.org/2024/216) | Enactment and transition basis |
| Fla. Stat. ch. 738 (2025 statutes) | Events after 2025-01-01; retrieved 2026-08-13 | [Entire chapter](https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0700-0799/0738/0738.html) | Current allocation law |
| Ch. 2026-54, Laws of Florida | Approved/effective 2026-04-29; retrieved 2026-08-17 | [Session law](https://laws.flrules.org/2026/54) | Creates § 736.10081; controls its text and stated applicability |
| Florida Probate Rules | Updated 2026-07-16; retrieved 2026-08-13 | [Official Florida Bar PDF](https://www-media.floridabar.org/uploads/2026/07/Probate-Rules-07-16-26.pdf) | Probate profile: Rules 5.340, 5.345, 5.346, 5.400-.401 and Appendices |
| SC2025-1478 | Opinion issued 2026-06-25; effective 2026-10-01 | [Official Supreme Court opinion](https://flcourts-media.flcourts.gov/content/download/2490545/opinion/Opinion_SC2025-1478.pdf) | Future-effective probate rule changes; no Rule 5.346 change |
| Fla. Stat. § 733.604 | 2025 statutes; retrieved 2026-08-13 | [Official statute](https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0700-0799/0733/Sections/0733.604.html) | Inventory valuation and confidentiality |
| Fla. Stat. § 736.0813 | 2025 statutes; retrieved 2026-08-13 | [Official statute](https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0700-0799/0736/Sections/0736.0813.html) | Trust duty, frequency, recipients, exceptions, and waivers |
| Fla. Stat. § 736.08135 | 2025 statutes; retrieved 2026-08-13 | [Official statute](https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0700-0799/0736/Sections/0736.08135.html) | Trust-accounting content requirements |
| Fla. Stat. § 736.1008 | 2025 statutes; retrieved 2026-08-13 | [Official statute](https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0700-0799/0736/Sections/0736.1008.html) | Trust limitation-notice eligibility, content, and delivery logic |
| Fla. Stat. § 736.10081 | Created 2026-04-29; retrieved 2026-08-17 | [Official session law text](https://laws.flrules.org/2026/54) | Conditional nonjudicial settlement/discharge, disclosure, recipients, 60-day objection, and applicability |

## Rule-update protocol

Every production rule pack must contain source URL, publisher, retrieval timestamp, source-document SHA-256, authority citation, effective-from/to dates, event-date selector, human reviewer, review date, and executable decision-table version. On startup, the app uses the installed reviewed pack; it never silently changes legal logic from the network. A release is blocked when a report includes an event outside the pack's effective coverage. Counsel reviews and signs new packs before release.
