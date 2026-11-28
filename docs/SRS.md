# Software Requirements Specification
## Daraayi — AI-Powered Personal Finance & Wealth Management Platform
**Version:** 1.4  
**Date:** 2026-11-28  
**Status:** Draft — Pending Legal and Stakeholder Review  
**Authoritative Source:** Daraayi PRD v1.1 — Revised & Reconciled

---

### Revision History

| Version | Date | Summary of Changes |
|---------|------|-------------------|
| 1.0 | 2026-11-28 | Initial complete SRS derived from PRD v1.1 |
| 1.1 | 2026-11-28 | Quality audit: fixed savings-contribution double-count (FC-010, FC-003); added "Savings Contribution" system category (FR-044); clarified FR-030 last-account deletion; added data-export and account-deletion FRs (FR-087, FR-088); added offline-sync safety requirements (NFR-013–016); fixed AC-016 bad FC-078 reference; fixed Section 16 AC count header; fixed NFR-010 label; fixed FR-?? in RTM; added launch-deferral notes to INT-003, INT-006, SUB-010; updated Appendix A counts; updated Appendix B |
| 1.2 | 2026-11-28 | Consistency audit: resolved SUB-003 / FR-087 export conflict; fixed AC-028 and AC-015 against FC-003 (Savings Contribution exclusion); excluded "Savings Contribution" from budget creation (FR-048); clarified NFR-009 offline read scope and write-queue scope; updated RTM (FR-088 in v1.0 scope, AC-034, NFR-016); clarified FR-026 and FR-030 Savings Contribution transaction lifecycle on account deletion; updated Appendix B |
| 1.3 | 2026-11-28 | Targeted consistency corrections: rewrote FC-011 and AC-028 to correctly distinguish top-5 subtotal from full monthly expenses total; added FC-010 points 7–8 (goal contribution deletion lifecycle, auto-created transaction lock) and extended AC-034; corrected Section 2.3 offline connectivity statement; added DEP-005 (OQ-7 SBP/SECP review); updated CON-010 to reference OQ-7; restructured OQ table with explicit blocker key; Appendix B updated |
| 1.4 | 2026-11-28 | Final targeted corrections: added FC-010 point 8 exception to FR-034 and FR-035; added SC transaction protection caveat to AC-006; extended FR-026 so option (a) clears and option (b) updates the goal contribution record's account reference on account deletion; Appendix B updated |

---

## Table of Contents

1. [Introduction](#1-introduction)
2. [Product Overview](#2-product-overview)
3. [User Classes, Roles and Permissions](#3-user-classes-roles-and-permissions)
4. [Functional Requirements](#4-functional-requirements)
5. [User Workflows and System Behaviour](#5-user-workflows-and-system-behaviour)
6. [Input Validation and Business Rules](#6-input-validation-and-business-rules)
7. [Financial Calculation Rules and Transaction Integrity](#7-financial-calculation-rules-and-transaction-integrity)
8. [Authentication, Authorization and Session Management](#8-authentication-authorization-and-session-management)
9. [Multi-Tenant Data Isolation and Privacy](#9-multi-tenant-data-isolation-and-privacy)
10. [API Behaviour and Error Handling](#10-api-behaviour-and-error-handling)
11. [Performance, Scalability, Reliability and Availability](#11-performance-scalability-reliability-and-availability)
12. [Security, Accessibility and Usability](#12-security-accessibility-and-usability)
13. [External Integrations and Dependencies](#13-external-integrations-and-dependencies)
14. [Subscription and Feature-Limit Behaviour](#14-subscription-and-feature-limit-behaviour)
15. [Logging, Monitoring, Backup and Recovery](#15-logging-monitoring-backup-and-recovery)
16. [Acceptance Criteria](#16-acceptance-criteria)
17. [Assumptions, Constraints, Dependencies and Open Questions](#17-assumptions-constraints-dependencies-and-open-questions)
18. [Requirements Traceability Matrix](#18-requirements-traceability-matrix)

---

## 1. Introduction

### 1.1 Purpose

This Software Requirements Specification (SRS) defines the complete, testable requirements for the Daraayi platform, v1.0 Launch scope. It translates the approved PRD v1.1 into precise, implementation-ready requirements that engineering, QA, design, and product teams can use as an authoritative reference.

This document does not specify database schemas, system architecture, or application code. It specifies WHAT the system must do and to what standard, not HOW it is to be implemented.

### 1.2 Scope

**In scope (this document):** All features tagged [v1.0] in PRD v1.1. This corresponds to the P0 priority tier: user and account management, transaction entry, system categories, budgets (Free: 3, Pro: unlimited), savings goals (Free: 1, Pro: unlimited), monthly in-app summary, Free and Pro subscription management, in-app budget notifications, data export, and account deletion.

**Out of scope (deferred — do not implement):** Custom categories, transfer transactions, recurring transactions, debt tracking, CSV statement import, PDF/Excel export, AI features, conversational assistant, push notifications, Family & Business tier, investment research, net worth dashboard, asset tracking, Urdu language, native mobile apps, and all other features tagged [Phase 1.1], [Phase 1.2], [Phase 2], or later in PRD v1.1.

**Product:** Daraayi is a Progressive Web Application (PWA) delivered over HTTPS. It targets Pakistani users managing personal finances in PKR.

### 1.3 Definitions, Acronyms and Abbreviations

| Term | Definition |
|------|-----------|
| Account (financial) | A user-created record representing a real-world financial holding: bank account, credit card, cash wallet, mobile wallet, or savings account |
| Active user | A registered user who has completed email verification and performed at least one write action in the measurement period |
| Budget | A spending limit set by the user for a specific expense category within a calendar month |
| Free tier | The free subscription level, subject to caps defined in Section 14 |
| Goal | A savings goal: a target amount the user aims to accumulate over time |
| Paisa | The smallest PKR unit (1 PKR = 100 paisa). All monetary amounts are stored and computed as integer paisa values |
| PKR | Pakistani Rupee — the only supported currency in v1.0 |
| PRD | Product Requirements Document |
| Pro tier | The paid subscription level (PKR 599/month or PKR 5,990/year), subject to OQ-3 pricing finalisation |
| PWA | Progressive Web Application |
| Registered user | A user who has successfully completed email verification |
| Session | An authenticated browsing session identified by a valid access token |
| SRS | This document: Software Requirements Specification |
| System category | A pre-seeded transaction category that cannot be deleted or renamed by users |
| Transaction | A single income or expense record entered by the user |
| OQ-n | Open Question n, defined in Section 17 and PRD v1.1 Section 16 |
| FR-n | Functional Requirement n |
| NFR-n | Non-Functional Requirement n |
| BR-n | Business Rule n |
| FC-n | Financial Calculation Rule n |
| AUTH-n | Authentication/Authorization Requirement n |
| MT-n | Multi-Tenant Isolation Requirement n |
| API-n | API Behaviour Requirement n |
| SEC-n | Security Requirement n |
| ACC-n | Accessibility Requirement n |
| INT-n | Integration Requirement n |
| SUB-n | Subscription Requirement n |
| LOG-n | Logging/Monitoring/Recovery Requirement n |
| AC-n | Acceptance Criterion n |
| RTM | Requirements Traceability Matrix |

### 1.4 References

- Daraayi PRD v1.1 — Revised & Reconciled (Claude Doc, 2026-11-28)
- Daraayi PRD v1.0 — Product Requirements Document (historical reference only)
- IEEE Std 830-1998: Recommended Practice for Software Requirements Specifications
- WCAG 2.1 Level AA (W3C Web Content Accessibility Guidelines)
- RFC 9110: HTTP Semantics
- RFC 8259: The JSON Data Interchange Syntax
- ISO 8601: Date and Time Format

### 1.5 Document Overview

Sections 1–3 establish scope, terminology, and user roles. Sections 4–5 define functional requirements and workflows. Sections 6–7 define validation and financial integrity rules. Sections 8–10 define security, isolation, and API contracts. Sections 11–15 define non-functional, operational, and infrastructure requirements. Sections 16–18 provide acceptance criteria, open questions, and traceability.

---

## 2. Product Overview

### 2.1 System Context

Daraayi is a multi-tenant SaaS platform. Each user's data is isolated. The system does not connect to any external bank, brokerage, or financial institution in v1.0. All financial data is entered manually by the user or imported (Phase 1.1+). The system stores, computes, and presents financial data; it never holds, moves, or commits funds.

```
User (Browser / PWA)
        │
        ▼ HTTPS (TLS 1.3+)
   Daraayi API Server
        │
        ├── Application Database (multi-tenant, row-level isolation)
        ├── Audit Log Store (append-only)
        ├── Session Token Store
        └── Email Delivery Service (transactional)
```

### 2.2 Product Functions Summary

The v1.0 system provides:
- User registration, authentication, and profile management
- Financial account creation and balance tracking
- Manual income and expense transaction entry
- System-defined transaction categories
- Monthly budget creation and progress tracking with alerts
- Savings goal creation and contribution tracking
- Monthly financial summary (in-app view)
- Free and Pro subscription management
- In-app and email budget notifications
- Full data export and account deletion

### 2.3 Operating Environment

- **Client:** Any modern browser supporting ES2020, CSS Grid, and Web App Manifest (Chrome 90+, Firefox 90+, Safari 15+, Samsung Internet 14+). JavaScript must be enabled.
- **PWA install:** Supported on Android Chrome (all versions) and iOS 16.4+ (requires add-to-home-screen for push notifications; browsing without install is fully functional)
- **Minimum viewport:** 375px width (iPhone SE 2020)
- **Connectivity:** Transaction creation is supported offline via a client-side write queue (see NFR-009–NFR-016); all other write operations (editing or deleting a transaction, creating or editing a budget, creating or editing a goal) require internet connectivity and fail gracefully with a "No internet connection" message when offline. The dashboard, transaction list, account balances, budget progress, and goal progress are readable from the PWA cache when offline.
- **Server:** Cloud-hosted (specific provider and region: OQ, see Section 17). Linux-based operating system.

### 2.4 Design and Implementation Constraints

**CON-001:** All monetary amounts are stored and computed in integer paisa (1 PKR = 100 paisa). Floating-point arithmetic must not be used for any financial calculation.

**CON-002:** The currency in v1.0 is PKR exclusively. No multi-currency support is in scope.

**CON-003:** The LLM (AI) component must not perform any financial arithmetic, generate any financial figures, or access raw transaction records. This constraint applies to all AI features and is stated here for reference; AI features are not in v1.0 scope.

**CON-004:** The system must not execute trades, transfer funds between financial institutions, or initiate any real-money movement under any circumstance.

**CON-005:** Investment research, portfolio tracking, and all associated features are Phase 1.2 only. No code, routes, or data structures for these features should appear in the v1.0 release.

**CON-006:** Stripe is not available in Pakistan and must not be used as a payment gateway.

**CON-007:** All API endpoints must be versioned under `/api/v1/`.

---

## 3. User Classes, Roles and Permissions

### 3.1 User Classes

**UC-1: Unauthenticated Visitor**  
A person who has reached the application but has not logged in. May view the marketing/landing page. Has no access to any financial data or application features.

**UC-2: Registered Free User**  
A person who has completed registration and email verification and holds the Free tier subscription. Subject to caps: 3 accounts, 3 budgets, 1 savings goal, 6-month transaction history view.

**UC-3: Registered Pro User**  
A person who has completed registration and holds an active Pro tier subscription. No account, budget, or goal caps. Unlimited transaction history.

**UC-4: System Administrator**  
An internal Daraayi team member with privileged database access for support, incident response, and operations. Not a user-facing role. Requires a separate privileged credential distinct from the regular application login. All admin access is logged.

### 3.2 Permissions Matrix

| Action | Unauthenticated | Free User | Pro User | Admin |
|--------|----------------|-----------|----------|-------|
| View landing page | ✓ | ✓ | ✓ | ✓ |
| Register | ✓ | — | — | — |
| Log in | ✓ | ✓ | ✓ | Separate flow |
| Create financial account (up to 3) | — | ✓ | ✓ | — |
| Create financial account (4+) | — | ✗ (upgrade prompt) | ✓ | — |
| Create/edit/delete transactions | — | ✓ | ✓ | — |
| View transaction list (6-month window) | — | ✓ | ✓ | — |
| View transaction list (full history) | — | ✗ (upgrade prompt) | ✓ | — |
| Create budget (up to 3) | — | ✓ | ✓ | — |
| Create budget (4+) | — | ✗ (upgrade prompt) | ✓ | — |
| Receive 80% budget alert | — | ✗ | ✓ | — |
| Receive 100% budget alert | — | ✓ | ✓ | — |
| Create savings goal (1) | — | ✓ | ✓ | — |
| Create savings goal (2+) | — | ✗ (upgrade prompt) | ✓ | — |
| View monthly summary (in-app) | — | ✓ | ✓ | — |
| Export data (JSON) | — | ✓ | ✓ | — |
| Delete account | — | ✓ | ✓ | — |
| Access audit logs | — | ✗ | ✗ | ✓ |
| Read another user's data | — | ✗ | ✗ | With logged auth |

---

## 4. Functional Requirements

### 4.1 User Registration and Account Setup

**FR-001** The system shall allow an unauthenticated visitor to register by providing: email address and password.

**FR-002** The system shall reject registration if the email address is already associated with an existing account, returning an error that states the email is already registered.

**FR-003** The system shall validate that the email address conforms to RFC 5321 format before accepting registration.

**FR-004** The system shall enforce a minimum password length of 10 characters.

**FR-005** The system shall enforce that passwords contain at least one uppercase letter, one lowercase letter, one digit, and one special character (printable ASCII, non-alphanumeric).

**FR-006** The system shall display a password strength indicator to the user during registration (weak / moderate / strong), evaluated client-side for UX purposes; server-side rules (FR-004, FR-005) are authoritative.

**FR-007** Upon successful registration, the system shall send a verification email to the provided address within 60 seconds containing a unique, single-use, time-limited verification link.

**FR-008** The verification link shall expire 24 hours after issuance.

**FR-009** The system shall not grant access to any authenticated features until email verification is complete.

**FR-010** If a user attempts to log in before verifying their email, the system shall display a message indicating that verification is required and offer to resend the verification email.

**FR-011** A user may request one resend of the verification email per 5 minutes; the system shall enforce this rate limit silently (do not display the remaining wait time).

**FR-012** The system shall allow a registered user to log in using email address and password.

**FR-013** A successful login shall return an access token (15-minute expiry) and a sliding refresh token (7-day maximum sliding window).

**FR-014** The system shall allow a logged-in user to log out. Logout shall immediately invalidate the refresh token server-side.

**FR-015** The system shall allow a registered user to request a password reset by providing their email address. A password reset email shall be sent if the address matches a registered account; the system shall return a success response in both cases (address found and not found) to prevent account enumeration.

**FR-016** The password reset link shall be unique, single-use, and shall expire 1 hour after issuance.

**FR-017** After a successful password reset, the system shall invalidate all existing refresh tokens for that user (force re-login on all devices).

**FR-018** The system shall allow a logged-in user to view and update their display name.

**FR-019** The system shall allow a logged-in user to update their password by providing their current password and a new password meeting the requirements of FR-004 and FR-005.

**FR-020** The system shall allow a logged-in user to update their currency display preference (Rs or PKR symbol). This is a display-only preference; all stored values remain in paisa.

**FR-021** The system shall allow a logged-in user to update their timezone. The timezone shall be used for display of date/time values and for determining which calendar month a transaction belongs to.

### 4.2 Financial Account Management

**FR-022** The system shall allow a logged-in user to create a financial account with the following fields: name (required, 1–60 characters), type (required, one of: bank_account, credit_card, cash, mobile_wallet, savings_account), opening balance (optional, integer paisa, default 0), and colour label (optional, for display).

**FR-023** A Free tier user shall be permitted to create a maximum of 3 financial accounts. Attempting to create a 4th account shall display an upgrade prompt, not a silent failure or error.

**FR-024** A Pro tier user shall be permitted to create an unlimited number of financial accounts.

**FR-025** The system shall allow a logged-in user to rename a financial account.

**FR-026** The system shall allow a logged-in user to delete a financial account. If the account has associated transactions, the system shall present two options before deletion: (a) delete the account and all associated transactions, or (b) reassign all associated transactions to a different account selected by the user. Both options apply uniformly to all transaction types including "Savings Contribution" transactions auto-created by goal contributions linked to this account. If option (a) is chosen, those Savings Contribution transactions are deleted; the linked goals' total_saved values are unaffected because goal balances are computed from goal contribution records, not from transaction aggregation (FC-010 point 1). Additionally, the linked goal contribution records' account references shall be cleared atomically (set to unlinked), so no contribution record retains a reference to the deleted account. If option (b) is chosen, Savings Contribution transactions are reassigned to the new account like any other expense transaction; the user shall be warned that any reassigned Savings Contribution transactions will continue to reduce the balance of the destination account. Additionally, when an auto-created Savings Contribution transaction is reassigned, the linked goal contribution record's account reference shall be updated atomically to point to the new destination account, so that neither the transaction nor the contribution record retains any reference to the deleted account.

**FR-027** The system shall display each financial account's current balance. The balance shall be calculated by the backend as: opening balance + sum of income transactions − sum of expense transactions associated with that account.

**FR-028** Account balance shall update within 1 second of a qualifying transaction being saved, edited, or deleted.

**FR-029** The system shall display all of the user's financial accounts on the main dashboard, showing account name, type, and current balance.

**FR-030** The system shall allow deletion of a user's last remaining financial account only after presenting a confirmation dialogue that explicitly states: "Deleting this account will also delete all transactions (including Savings Contribution transactions) associated with it. Budget records will also be deleted. Your savings goal totals will not change. This cannot be undone." The user must actively confirm before deletion proceeds. After deletion the user arrives at the empty-state dashboard and may create a new account. *(Rationale: preventing deletion entirely creates a support burden and frustrates users who want a fresh start. Mandatory explicit confirmation is the correct control. The dialogue clarifies that goal totals are unaffected because goal balances are authoritative from contribution records per FC-010 point 1.)*

### 4.3 Transaction Management

**FR-031** The system shall allow a logged-in user to create a transaction with the following fields:
- **date** (required): calendar date, ISO 8601 format, not more than 1 day in the future from the server's current date
- **amount** (required): positive monetary value in PKR, up to 2 decimal places; stored as integer paisa
- **type** (required): income or expense
- **account** (required): one of the user's existing financial accounts
- **category** (required): one of the available system categories matching the transaction type (income category for income, expense category for expense)
- **description** (optional): free-text, maximum 100 characters
- **notes** (optional): free-text, maximum 500 characters

**FR-032** The system shall reject a transaction with amount ≤ 0.

**FR-033** The system shall reject a transaction with a date more than 1 day in the future (server-side validation).

**FR-034** The system shall allow a logged-in user to edit any existing transaction they own. All fields defined in FR-031 shall be editable. Editing a transaction shall update all derived values (account balance, budget progress, monthly summary) immediately. **Exception:** automatically generated Savings Contribution transactions (those linked to a goal contribution record per FC-010 point 2) shall not be directly editable from the transaction list UI; the system shall display the protection message defined in FC-010 point 8 and direct the user to the goal contribution instead.

**FR-035** The system shall allow a logged-in user to delete any existing transaction they own. Deletion shall update all derived values immediately. **Exception:** automatically generated Savings Contribution transactions (those linked to a goal contribution record per FC-010 point 2) shall not be directly deletable from the transaction list UI; the system shall display the protection message defined in FC-010 point 8. To remove such a transaction, the user must delete the originating goal contribution (FC-010 point 7).

**FR-036** The system shall display the user's transactions as a paginated list, with 50 transactions per page by default.

**FR-037** The transaction list shall support the following filters, combinable: account (one or multiple), category (one or multiple), type (income / expense / both), date range (from date, to date, inclusive).

**FR-038** The transaction list shall be sortable by date (ascending and descending). The default sort shall be date descending.

**FR-039** Filter and sort state shall persist within the user's session (until logout or browser close).

**FR-040** For a Free tier user, the transaction list view shall display only transactions within the most recent 6 calendar months from the current date. Attempting to filter or scroll outside this range shall display an upgrade prompt.

**FR-041** For a Pro tier user, the transaction list shall have no date range restriction.

**FR-042** The system shall return transaction list results within 500ms (p95, server-measured) for lists up to 1,000 items with common filter combinations.

### 4.4 Category Management

**FR-043** The system shall provide a set of pre-seeded system categories that are visible to all users. These categories shall not be deletable by any user.

**FR-044** System categories shall include at minimum the following expense categories: Food & Groceries, Transport, Utilities, Healthcare, Education, Clothing & Apparel, Entertainment & Leisure, Rent / EMI, Fuel, Dining Out, Mobile & Internet, Insurance, Household & Maintenance, Zakat / Sadaqah, Remittances Sent, Shopping (Online/Retail), Personal Care, Children & Family, Subscriptions, Savings Contribution, Other Expense.

> **"Savings Contribution" is a system-reserved category.** It is used exclusively for transactions auto-created when a user links a savings goal contribution to a financial account (see FC-010). Users may select this category manually but it carries the same calculation exclusions (excluded from monthly expense totals and from all budget progress). It must not be deletable, renamable, or reassignable to income type.

**FR-045** System categories shall include at minimum the following income categories: Salary, Business Income, Freelance / Consulting, Rental Income, Remittances Received, Gift / Inheritance, Investment Return, Other Income.

**FR-046** The system shall enforce that an income transaction can only be assigned an income category, and an expense transaction can only be assigned an expense category.

**FR-047** System categories shall be available to all users regardless of subscription tier.

*(Note: Custom category creation is a Phase 1.1 feature and must not be implemented in v1.0.)*

### 4.5 Budget Management

**FR-048** The system shall allow a logged-in user to create a budget by specifying: category (required, one of the expense system categories **excluding the system-reserved "Savings Contribution" category**), monthly limit (required, positive integer paisa), period (required, calendar month and year). The "Savings Contribution" category shall not appear as a selectable option in the budget creation flow, because Savings Contribution transactions are excluded from budget progress calculations (FC-006, FC-010 point 3) and a budget for that category would always display 0% progress.

**FR-049** A user shall not be able to create two budgets for the same category in the same calendar month. The system shall reject the duplicate with a clear error.

**FR-050** A Free tier user shall be permitted to create a maximum of 3 budgets per month. Attempting to create a 4th budget shall display an upgrade prompt, not a silent failure.

**FR-051** A Pro tier user shall be permitted to create an unlimited number of budgets.

**FR-052** The system shall display, for each budget, the following computed values: monthly limit (PKR), amount spent in that category in that calendar month (PKR), remaining amount (monthly limit − spent), percentage spent (spent / monthly limit × 100), displayed as a progress bar.

**FR-053** Budget progress shall update within 1 second of a qualifying transaction being saved, edited, or deleted.

**FR-054** The system shall allow a user to edit a budget's monthly limit for the current and future months.

**FR-055** The system shall allow a user to delete a budget. Deleting a budget does not delete the associated transactions.

**FR-056** The system shall alert a Free tier user when any active budget first exceeds 100% of its limit (i.e., when the total expense transactions for that category and month first exceed the budget limit).

**FR-057** The system shall alert a Pro tier user when any active budget first reaches 80% of its limit, and again when it first exceeds 100% of its limit.

**FR-058** Budget alerts shall be delivered: (a) as an in-app notification visible on the user's next dashboard load, and (b) as an email notification delivered within 5 minutes of the threshold being crossed.

**FR-059** Each alert threshold per budget per month shall trigger at most once (i.e., if a user at 85% then at 95%, the 80% alert fires once; the 100% alert fires once when 100% is first exceeded). Re-triggering must not occur for the same budget-month-threshold combination.

**FR-060** The system shall display all budgets for the current calendar month on the dashboard.

### 4.6 Savings Goals

**FR-061** The system shall allow a logged-in user to create a savings goal with the following fields: name (required, 1–60 characters), target amount (required, positive integer paisa), target date (optional, future date).

**FR-062** A Free tier user shall be permitted to create a maximum of 1 savings goal. Attempting to create a 2nd goal shall display an upgrade prompt.

**FR-063** A Pro tier user shall be permitted to create an unlimited number of savings goals.

**FR-064** The system shall allow a user to record a contribution towards a goal, specifying: amount (required, positive integer paisa), date (required, default today), and optionally linking to a financial account (the account balance will be reduced by the contribution amount if linked).

**FR-065** The system shall display, for each goal, the following computed values: target amount, total amount saved, percentage complete (saved / target × 100), remaining amount, and if a target date is set: days remaining.

**FR-066** Goal progress shall update within 1 second of a contribution being recorded or deleted.

**FR-067** The system shall allow a user to edit a goal's name, target amount, and target date.

**FR-068** The system shall allow a user to delete a goal. Deleting a goal does not delete the financial account transactions linked to its contributions.

**FR-069** The system shall allow a user to mark a goal as complete (achieved). A completed goal shall remain visible in the user's goal history.

### 4.7 Monthly Summary

**FR-070** The system shall provide an in-app monthly summary view, accessible from the dashboard.

**FR-071** The monthly summary shall display, for a selected calendar month: total income (PKR), total expenses (PKR), net (total income − total expenses, PKR), and a breakdown of the top 5 expense categories by amount.

**FR-072** For each of the top 5 expense categories, the summary shall display: category name, total amount (PKR), and percentage of total monthly expenses.

**FR-073** The monthly summary shall display a comparison with the prior calendar month: prior month total expenses, current month total expenses, and the difference (absolute PKR and percentage change). If no prior month data exists, the comparison section shall not be rendered.

**FR-074** The monthly summary shall display a simple bar chart showing expense amounts by category for the selected month. The chart shall be rendered by the frontend using pre-computed data returned by the API; the API shall return all numeric values, not raw transaction records.

**FR-075** The user shall be able to navigate between months in the monthly summary view (previous month / next month buttons). There shall be no future-month restriction, but months with no data shall display appropriate empty states.

**FR-076** For a Free tier user, the monthly summary navigation shall be limited to the most recent 6 calendar months. Attempting to navigate further back shall display an upgrade prompt.

**FR-077** For a Pro tier user, there shall be no calendar restriction on the monthly summary.

**FR-078** All figures in the monthly summary shall be computed by the backend. The frontend shall not perform aggregation of transaction records to produce summary figures.

**FR-079** The monthly summary figures shall be consistent with the transaction list filtered to the same month, account scope, and category scope. Specifically: the total expenses in the monthly summary for a given month shall equal the sum of all expense transactions in that month when no account or category filter is applied.

### 4.8 Subscription Management

**FR-080** The system shall support two subscription tiers: Free and Pro. The Free tier shall be available indefinitely at no cost. The Pro tier shall require a recurring payment.

**FR-081** The system shall allow a Free tier user to initiate an upgrade to Pro. The upgrade flow shall direct the user to the payment gateway (OQ-8). Successful payment confirmation shall immediately grant Pro tier access.

**FR-082** The system shall allow a Pro tier user to cancel their subscription. Cancellation shall take effect at the end of the current billing period; the user shall retain Pro access until that date.

**FR-083** Upon subscription expiry or cancellation, the user's account shall revert to Free tier. If the user has more than 3 accounts, more than 3 budgets, or more than 1 goal at the time of downgrade, the existing records shall be preserved but no new ones shall be creatable until the counts drop below Free tier limits.

**FR-084** The system shall display the user's current subscription tier, renewal date (if Pro), and an upgrade/downgrade option on the account settings page.

**FR-085** If OQ-8 (payment gateway) is unresolved at launch, the system shall support a manual activation flow: the user submits a payment request form, the ops team activates Pro within 24 hours, and an automated confirmation email is sent. This bridge flow must be replaced by an automated gateway integration within 30 days of launch.

**FR-086** The system shall enforce subscription-tier feature caps at the API layer, not only in the UI. A request that exceeds a Free tier cap shall be rejected with HTTP 403 and a machine-readable error code (e.g., `free_tier_limit_exceeded`), regardless of whether a client-side cap was shown.

### 4.9 User Data Management

**FR-087** The system shall allow any logged-in user (Free or Pro) to export all their own data as a downloadable JSON file. The export shall include: profile data (name, email, timezone, currency preference), all financial accounts (name, type, opening balance), all transactions (all fields, no date range restriction regardless of subscription tier), all budgets, all savings goals, and all goal contributions. The JSON export format shall be documented in the developer/user docs so users can interpret the file without needing Daraayi. The export must complete and begin downloading within 60 seconds for a dataset of up to 10,000 transactions.

**FR-088** The system shall allow a logged-in user to permanently delete their account and all associated user data. The deletion flow shall: (a) require the user to enter their current password as a confirmation step before initiating deletion; (b) display a final warning that lists what will be deleted and states that the action is irreversible and data cannot be recovered; (c) immediately revoke all active sessions upon confirmation; (d) send a deletion confirmation email to the user's registered address within 5 minutes; (e) complete permanent deletion of all user-owned data (transactions, accounts, budgets, goals, contributions, profile) within 30 calendar days. If the user has an active Pro subscription at the time of deletion, the terms of service (OQ-6) govern refund eligibility; this SRS makes no commitment on refunds.

---

## 5. User Workflows and System Behaviour

### 5.1 First-Run Onboarding

1. User arrives at the app URL and is presented with a landing/marketing page.
2. User selects "Sign Up" and is presented with the registration form (email, password).
3. On successful submission, the system sends a verification email and displays a "Check your email" screen.
4. User clicks the verification link; the system marks the email as verified and redirects the user to the first-run setup flow.
5. The first-run flow presents 3–5 screens: (a) name, (b) monthly income estimate (optional, used for onboarding context only — not stored as a transaction), (c) primary financial goal (optional, informational), (d) add your first account (optional). A "Skip" option is present on every screen.
6. After completing or skipping the first-run flow, the user arrives at the main dashboard.

### 5.2 Adding a Transaction

1. User selects "Add Transaction" from the dashboard or transaction list.
2. User fills in the transaction form: type (income/expense), amount, category, date (pre-filled with today), account (pre-selected with the user's default or most recently used account), and optional description/notes.
3. On submission, the system validates all fields (Section 6).
4. If validation fails, the system returns the form with field-level error messages. The form must not reset successfully entered fields.
5. If validation passes, the system saves the transaction, updates account balance, budget progress (if applicable), and monthly summary data. All derived values are updated atomically or within 1 second.
6. The user is returned to the transaction list or dashboard with a success confirmation.

### 5.3 Budget Alert Delivery

1. A transaction is saved that causes a budget's percentage to cross a notification threshold (80% for Pro, 100% for all).
2. The system evaluates all active budgets for the current month immediately after the transaction is saved.
3. For each threshold crossing that has not yet fired for this budget-month-threshold combination:
   a. An in-app notification record is created.
   b. An email is queued for delivery within 5 minutes.
4. The in-app notification appears on the user's dashboard on their next page load.
5. The email notification is delivered to the user's registered email address.
6. If a budget subsequently drops below the threshold (e.g., a transaction is deleted), the alert is not retracted. The next threshold crossing after the drop may fire a new alert.

### 5.4 Upgrade from Free to Pro

1. User attempts to exceed a Free tier cap (e.g., create a 4th budget) and sees an upgrade prompt, OR user navigates to Settings → Subscription and selects "Upgrade to Pro".
2. The upgrade flow summarises the Pro features and displays the price (OQ-3: pricing to be confirmed).
3. User proceeds to payment (gateway: OQ-8). If the gateway is unavailable (pre-launch bridge), the system shows the manual payment form.
4. On payment confirmation (gateway webhook or manual ops activation), the system updates the user's subscription tier to Pro and sends a confirmation email.
5. The user is redirected to the dashboard with Pro access immediately active.

### 5.5 Password Reset

1. User selects "Forgot Password" on the login page and enters their email address.
2. The system responds with "If that email is registered, a reset link has been sent" (regardless of whether the email exists).
3. If the email is registered, a password reset email is sent with a unique, single-use, 1-hour link.
4. User clicks the link and is presented with a new password form.
5. On successful submission (meeting FR-004, FR-005), the system saves the new password hash, invalidates all existing refresh tokens, and redirects the user to the login page.
6. The used reset link is invalidated immediately after use.

---

## 6. Input Validation and Business Rules

### 6.1 Amount Validation

**BR-001** All monetary amounts entered by the user shall be validated as: a positive decimal number with at most 2 decimal places, greater than 0, and no greater than 10,00,00,000.00 PKR (10 crore). Amounts shall be converted to and stored as integer paisa.

**BR-002** The system shall reject any amount that, when stored as paisa, overflows a 64-bit signed integer. This ceiling is effectively unreachable at the PKR scale defined in BR-001 but must be enforced programmatically.

**BR-003** Currency amounts displayed to the user shall use the South Asian (Pakistani) numbering format: 1,00,000 for one lakh, 10,00,000 for ten lakh, 1,00,00,000 for one crore.

**BR-004** The currency symbol shall be displayed according to the user's preference (Rs or PKR), set during onboarding and editable in settings.

**BR-005** Negative balances (e.g., a credit card) shall be displayed with a negative sign and in a visually distinct colour (red or equivalent).

### 6.2 Date Validation

**BR-006** Transaction dates shall not be more than 1 day in the future from the server's UTC clock, converted to the user's configured timezone.

**BR-007** Transaction dates shall not be before 1 January 2000.

**BR-008** All dates stored internally shall be in UTC ISO 8601 format. Display dates shall be converted to the user's configured timezone.

**BR-009** The "current month" for budget and summary calculations shall be determined by the server using the user's configured timezone.

### 6.3 Text Field Validation

**BR-010** Transaction description field: maximum 100 characters, any printable Unicode character permitted.

**BR-011** Transaction notes field: maximum 500 characters, any printable Unicode character permitted.

**BR-012** Account name: 1–60 characters, any printable Unicode character permitted.

**BR-013** Savings goal name: 1–60 characters, any printable Unicode character permitted.

**BR-014** User display name: 1–80 characters, any printable Unicode character permitted.

**BR-015** All text fields shall be sanitised to prevent XSS on output rendering. The API shall store values as-received; the frontend shall escape on display.

### 6.4 Category Validation

**BR-016** A transaction's category must exist in the system-defined category list at the time of submission.

**BR-017** The category's type (income / expense) must match the transaction's type.

**BR-018** A budget's category must be an expense category.

### 6.5 Account Validation

**BR-019** The account associated with a transaction must be one of the authenticated user's own accounts.

**BR-020** Account type must be one of: bank_account, credit_card, cash, mobile_wallet, savings_account.

**BR-021** When a goal contribution is linked to a financial account, the linked account must be one of the user's own accounts.

### 6.6 Budget Rules

**BR-022** A user may not have two active budgets for the same category in the same calendar month.

**BR-023** Budget monthly limit must be a positive integer paisa value (no zero or negative budgets).

**BR-024** Budget month must be a valid calendar month (January–December) and year (2000–2100).

---

## 7. Financial Calculation Rules and Transaction Integrity

**FC-001** All monetary arithmetic (addition, subtraction, percentage calculation, comparison) shall be performed by the backend using integer paisa values. No monetary calculation shall be delegated to the frontend, a spreadsheet, or an LLM.

**FC-002** Account balance shall be computed as: opening_balance_paisa + Σ(income transactions paisa) − Σ(expense transactions paisa), where the sums are over all transactions associated with that account, with no date range restriction.

**FC-003** Monthly total expenses shall be computed as: Σ(expense transactions paisa) where transaction date falls within the calendar month (using the user's configured timezone), the transaction type is expense, AND the transaction category is NOT "Savings Contribution". Savings Contribution transactions reduce account balances (FC-002) but are excluded from monthly expense totals to avoid inflating reported spending figures. The monthly summary is intended to reflect money spent on living expenses and consumption, not money moved into savings.

**FC-004** Monthly total income shall be computed as: Σ(income transactions paisa) where transaction date falls within the calendar month.

**FC-005** Monthly net shall be computed as: monthly total income − monthly total expenses.

**FC-006** Budget percentage spent shall be computed as: (Σ expense transactions paisa for the budget's category and month) / budget_limit_paisa × 100, truncated to 1 decimal place for display.

**FC-007** Goal percentage complete shall be computed as: total_saved_paisa / target_amount_paisa × 100, truncated to 1 decimal place for display.

**FC-008** Month-over-month change percentage shall be computed as: (current_month_expense − prior_month_expense) / prior_month_expense × 100, rounded to 1 decimal place. If prior_month_expense is 0, the percentage change shall be displayed as "N/A" (not as infinity or divide-by-zero).

**FC-009** When a transaction is edited or deleted, all dependent computed values (account balance, affected budget progress, monthly summary totals) shall be recomputed atomically or within 1 second. No derived value shall be stored in a stale state for more than 1 second after a qualifying data change.

**FC-010** When a goal contribution is linked to a financial account, the system shall behave as follows to prevent double-counting and maintain internal consistency:

1. **Goal balance update:** The contribution amount is added directly to the goal's total_saved. The goal's total_saved is authoritative and is computed from the goal's own contribution records, not by aggregating any transaction category. This prevents any coupling between account transactions and goal balances.

2. **Account balance update:** The system creates a corresponding transaction of type expense, category "Savings Contribution", for the contribution amount on the contribution date. This transaction is included in the account balance calculation (FC-002) and reduces the account balance. It is the sole mechanism by which a linked contribution reduces a financial account balance.

3. **Calculation exclusions:** Savings Contribution transactions are excluded from: (a) monthly total expenses (FC-003); (b) budget progress calculations (FC-006); (c) budget alert evaluation (FR-056, FR-057). They are included in account balance calculation (FC-002) only.

4. **Transaction list visibility:** Savings Contribution transactions appear in the transaction list with a visual indicator (e.g., a goal icon or "Savings Contribution" label) distinguishing them from regular expense transactions. They may be filtered by the "Savings Contribution" category.

5. **Insufficient balance warning:** If the account balance after the contribution would be negative, the system shall display a clear warning before the user confirms. The user may still proceed; the account balance may go negative (this is valid for credit card accounts or deliberate overdraft tracking).

6. **Goal deletion:** If a goal is deleted, the Savings Contribution transactions created for that goal's contributions shall remain associated with their respective financial accounts and continue to reduce those account balances. The goal deletion confirmation dialogue shall state: "Associated savings contribution transactions in your accounts will remain and continue to affect your account balances."

7. **Goal contribution deletion:** When a user deletes an individual goal contribution that created a corresponding auto-linked Savings Contribution transaction (per point 2), the system shall atomically delete that Savings Contribution transaction in the same operation. The goal's total_saved shall be recomputed immediately after deletion (FR-066). The confirmation dialogue shall state both effects: how much the goal balance will decrease and that the corresponding account transaction will be removed (increasing the account balance by the contribution amount).

8. **Auto-created transaction protection:** Savings Contribution transactions auto-created by this rule (those linked to a specific goal contribution record) shall not be directly editable or deletable from the transaction list UI. If a user attempts to edit or delete such a transaction, the system shall display the message: "This transaction was created automatically for a savings goal contribution. To modify it, edit or delete the goal contribution from your savings goals." Transactions where the user manually selected the 'Savings Contribution' category (not auto-created by this rule) are editable and deletable from the transaction list normally and follow the same rules as any other expense transaction.

**FC-011** The monthly category breakdown shall display the top 5 expense categories (by amount) for the selected month, or all expense categories when fewer than 5 have transactions (consistent with FR-071 and FR-072). Each displayed line-item amount shall exactly match that category's total expense amount for the month (within 1 paisa rounding tolerance). The relationship between the breakdown and the total depends on how many categories have transactions: (a) **5 or fewer expense categories:** the sum of all displayed line items equals the displayed monthly total expenses; (b) **more than 5 expense categories:** the displayed breakdown shows only the top 5 — their line-item sum represents a top-5 subtotal that is less than the displayed monthly total expenses, and both figures shall be internally consistent. The displayed monthly total expenses is computed by FC-003 and displayed as a separate figure; the top-5 breakdown is a summary view, not an exhaustive enumeration.

**FC-012** The system shall not display different totals for the same period in different views (e.g., dashboard summary total must equal transaction list sum for the same filter). Consistency is a hard requirement, not a guideline.

---

## 8. Authentication, Authorization and Session Management

**AUTH-001** The system shall implement email-and-password authentication. No passwordless or social login is in scope for v1.0.

**AUTH-002** Passwords shall be hashed using bcrypt or PBKDF2 with a minimum cost factor of 12 (bcrypt) or equivalent (PBKDF2). Plaintext passwords shall never be stored, logged, or transmitted after receipt.

**AUTH-003** Access tokens shall expire 15 minutes after issuance.

**AUTH-004** Refresh tokens shall implement a sliding window expiry: the refresh token is valid for 7 days from its last use. Using a refresh token to obtain a new access token shall also issue a new refresh token (token rotation) and invalidate the used one.

**AUTH-005** The system shall support up to 5 concurrent active sessions (refresh tokens) per user. When a 6th session is created, the oldest active session shall be invalidated.

**AUTH-006** Logout shall immediately invalidate the refresh token used in that session. The invalidated token shall be rejected on subsequent refresh attempts.

**AUTH-007** The system shall implement the following failed-login protections: after 3 consecutive failed login attempts for a given email/IP combination, exponential backoff delays shall be applied; after 5 consecutive failures, the endpoint shall return HTTP 429 with a Retry-After header specifying the lockout duration.

**AUTH-008** Lockout shall apply per email address and per IP address independently (whichever triggers first).

**AUTH-009** The authorization check sequence for every protected API endpoint shall be: (1) validate access token (authentication), (2) check rate limit, (3) verify resource ownership (authorization), (4) execute business logic. Steps must not be reordered.

**AUTH-010** Authorization must be enforced at the data access layer, not only at the API handler layer. A query to fetch a resource must include the authenticated user's ID as a mandatory condition.

**AUTH-011** If a resource is requested that belongs to another user (by guessing a resource ID), the system shall return HTTP 404 (resource not found), not HTTP 403. This prevents confirmation that the resource exists.

**AUTH-012** The system shall not expose internal identifiers (auto-increment integer IDs) in URLs or API responses. External resource identifiers shall be UUIDs or equivalent opaque identifiers.

**AUTH-013** Access tokens shall be transmitted via the HTTP `Authorization: Bearer <token>` header only. Tokens must not be accepted in URL query parameters.

**AUTH-014** Refresh tokens shall be stored as HttpOnly, Secure, SameSite=Strict cookies. Refresh tokens must not be accessible to JavaScript.

---

## 9. Multi-Tenant Data Isolation and Privacy

**MT-001** Every database query that reads or writes user-owned data shall include the authenticated user's ID as a mandatory filter condition. This requirement applies to every query path, including edge cases, background jobs, and administrative scripts.

**MT-002** A database row that belongs to User A shall be inaccessible when queried with User B's credentials, even if User B knows the row's primary key. The access control check shall be performed at the data access layer, not post-retrieval.

**MT-003** No aggregate query (e.g., global statistics) shall expose individual user data or allow inference of another user's data.

**MT-004** The system shall implement at least one automated cross-tenant probe test per resource type (account, transaction, budget, savings goal) in the test suite. The test authenticates as User A, then attempts to retrieve a resource belonging to User B using B's resource ID. The expected result is HTTP 404 or HTTP 403. The test shall fail if the response is HTTP 200 with User B's data. This test suite must pass in CI before any deployment to production.

**MT-005** Administrative tooling that bypasses user-level filtering shall require a separate privileged credential, distinct from any regular user account. This credential shall not be embeddable in application code.

**MT-006** All administrative access to user data shall be logged with: timestamp (UTC), admin identifier, action type, user ID accessed, and resource type. This log shall be append-only and accessible only to authorized operations personnel.

**MT-007** Users shall have the right to export all their own data in machine-readable JSON format. The export shall include: profile data, all financial accounts, all transactions (without date range restriction, regardless of tier), all budgets, all savings goals, and all goal contributions.

**MT-008** Users shall have the right to permanently delete their account and all associated data. Account deletion shall: (a) immediately revoke all sessions, (b) queue all user-owned data for deletion, (c) complete deletion within 30 calendar days. The user shall receive a confirmation email after initiating deletion.

**MT-009** The system shall not use financial transaction data, spending patterns, or personal financial information for advertising targeting, sale to third parties, or any purpose other than delivering the Daraayi service to that user.

**MT-010** Audit log records shall be retained even after a user deletes their account, for the minimum retention period specified in LOG requirements (Section 15), to support incident response. Audit logs must not contain transaction amounts or category names (only resource IDs and action types) to minimise PII exposure after account deletion.

---

## 10. API Behaviour and Error Handling

**API-001** All API endpoints shall be versioned under the path prefix `/api/v1/`.

**API-002** All request and response bodies shall use JSON (Content-Type: application/json). Requests with non-JSON bodies to JSON endpoints shall receive HTTP 415.

**API-003** Successful responses shall use standard HTTP status codes:
- 200 OK: successful read or update
- 201 Created: successful resource creation
- 204 No Content: successful deletion with no response body

**API-004** Error responses shall use a consistent structure:
```json
{
  "error": {
    "code": "snake_case_machine_readable_code",
    "message": "Human-readable description",
    "field": "field_name_or_null"
  }
}
```

**API-005** The following HTTP status codes shall be used for error responses:
- 400 Bad Request: validation failure (field-level error indicated in `field`)
- 401 Unauthorized: missing or invalid authentication token
- 403 Forbidden: authenticated but not authorized (e.g., Free tier cap exceeded); machine-readable code shall distinguish the reason
- 404 Not Found: resource does not exist or belongs to another user
- 409 Conflict: duplicate resource (e.g., budget already exists for this category and month)
- 415 Unsupported Media Type: non-JSON request body
- 422 Unprocessable Entity: request structure is valid JSON but business rule is violated
- 429 Too Many Requests: rate limit exceeded; response shall include Retry-After header
- 500 Internal Server Error: unhandled server error; response shall not include stack traces

**API-006** Validation failure responses (400) shall list all validation errors in a single response, not just the first one encountered.

**API-007** The API shall use cursor-based pagination for transaction list endpoints. Offset-based pagination must not be used (to prevent missing or duplicating records during concurrent inserts).

**API-008** Paginated responses shall include: `data` (array of items), `cursor` (opaque token for the next page, null if no further pages), `total_count` (total matching records, for display purposes only — not for pagination logic).

**API-009** All timestamps in API responses shall be in ISO 8601 UTC format (e.g., `2026-11-28T10:00:00Z`).

**API-010** All monetary values in API responses shall be returned as integer paisa and as a formatted display string in the user's preferred format. Example: `{"amount_paisa": 59900, "amount_display": "Rs 599.00"}`.

**API-011** The API shall not log request bodies, response bodies, or URL parameters that contain user financial data.

**API-012** The API shall not return internal server details (stack traces, database error messages, internal IDs) in error responses to clients.

**API-013** CORS headers shall be set to allow requests only from the application's own registered domain(s). Wildcard origin (`*`) is not permitted.

**API-014** All API responses shall include appropriate cache-control headers. Endpoints returning user financial data shall set `Cache-Control: no-store`.

---

## 11. Performance, Scalability, Reliability and Availability

**NFR-001** The dashboard initial load (Time to Interactive) shall be under 3 seconds for a user on a 4G connection (25 Mbps simulated), measured at the 95th percentile.

**NFR-002** Subsequent in-app page transitions shall complete within 500ms (95th percentile), measured from navigation action to full content render, using cached data.

**NFR-003** API read endpoints (transaction list, monthly summary, account list) shall respond within 300ms at the 95th percentile, server-measured, excluding network latency.

**NFR-004** API write endpoints (create/update/delete transaction, budget, goal) shall respond within 500ms at the 95th percentile, server-measured.

**NFR-005** The system shall support at least 1,000 concurrent authenticated users in v1.0 without degradation of NFR-003 or NFR-004.

**NFR-006** The system shall be available 99.5% of the time (measured monthly). This equals a maximum of approximately 3.65 hours of downtime per month.

**NFR-007** Planned maintenance windows shall be announced at least 24 hours in advance and shall be scheduled during off-peak hours for the PKT timezone (Pakistan Standard Time, UTC+5).

**NFR-008** The system shall implement graceful degradation: if a non-critical service (e.g., email delivery queue) is temporarily unavailable, the core transaction entry and viewing functions shall continue to operate.

**NFR-009** The PWA shall provide offline capability as follows: **(a) Offline reads supported:** A user who has previously loaded the dashboard shall be able to view the cached dashboard summary, transaction list, account balances, budget progress, and savings goal progress when connectivity is lost. These views are served from the client-side cache and do not require a network request. **(b) Offline writes (transaction creation only, v1.0):** Transaction creation is the only write operation that is queued offline and synced automatically when connectivity is restored. All other write operations (editing or deleting a transaction, creating or editing a budget or goal) shall fail gracefully with a "No internet connection" message and shall not be queued. See NFR-010 to NFR-016 for queue depth, ordering, failure handling, and idempotency behaviour.

**NFR-010** Offline write queuing (see NFR-009 part b) applies to transaction creation only in v1.0. Queue depth shall be capped at 50 pending writes per session; writes beyond the cap shall be rejected with a user-visible message indicating that the queue is full and the user should reconnect before creating further transactions.

**NFR-011** The system shall recover from a single instance failure (application server crash) within 60 seconds via automatic restart or failover, without data loss.

**NFR-012** The system shall implement horizontal scaling capability: the application server tier shall be stateless (no local session storage), permitting multiple instances to serve requests simultaneously without coordination issues.

**NFR-013** Each transaction create request shall include a client-generated idempotency key (UUID v4) in the `Idempotency-Key` request header. The server shall store this key after accepting the request and shall reject any duplicate request presenting the same key within 24 hours, returning HTTP 409 with error code `duplicate_request`. This prevents the same offline-queued transaction from being created twice when a client retries after a timeout or uncertain connectivity.

**NFR-014** Offline-queued write operations shall be flushed to the server in the order in which the user created them (first-in, first-out). Out-of-order delivery is not permitted because transaction ordering affects account balances (FC-002) and budget progress (FC-006).

**NFR-015** When an offline-queued write fails on sync (the server rejects it, e.g., validation error or idempotency conflict), the system shall: (a) notify the user with the name/date of the failed write and the reason (e.g., "Transaction on 15 Nov could not be saved: invalid amount"); (b) allow the user to discard the failed write or edit and resubmit it; (c) continue syncing subsequent queued writes that are independent of the failed one, so a single failure does not permanently block the queue.

**NFR-016** The offline sync state shall be visible to the user at all times when pending writes exist: a persistent UI indicator shall show the count of queued writes, and a "Syncing…" state when a sync is in progress. The indicator shall be cleared only when all writes have been confirmed by the server.

---

## 12. Security, Accessibility and Usability

### 12.1 Security Requirements

**SEC-001** All data at rest shall be encrypted using AES-256 or equivalent.

**SEC-002** All data in transit shall be encrypted using TLS 1.3 or higher. TLS 1.2 may be supported for browser compatibility but TLS 1.0 and 1.1 shall be disabled.

**SEC-003** Database encryption keys shall be managed via a dedicated secrets management service. Keys must not be hardcoded in source code, configuration files, or environment variables checked into version control.

**SEC-004** Backup data shall be encrypted with a key separate from the primary database encryption key.

**SEC-005** All user inputs received by the API shall be validated and sanitised server-side before processing. Client-side validation is for UX only and must not be treated as a security control.

**SEC-006** All database queries that include user-supplied values shall use parameterised queries or prepared statements. String interpolation into SQL must not be used.

**SEC-007** File uploads (not in v1.0 scope but addressed for future reference) shall be validated against an allowlist of MIME types and scanned before processing.

**SEC-008** API responses shall include the following security headers: `Content-Security-Policy`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Strict-Transport-Security: max-age=31536000; includeSubDomains`.

**SEC-009** The system shall not reveal the existence of a user account via authentication error messages (account enumeration prevention). Login failures shall return a generic "Invalid email or password" message regardless of which field is incorrect.

**SEC-010** Password reset and email verification tokens shall be: (a) cryptographically random with at least 128 bits of entropy, (b) single-use (invalidated on first use), and (c) time-limited (password reset: 1 hour; verification: 24 hours).

**SEC-011** The system shall implement CSRF protection for all state-changing requests. HttpOnly, SameSite=Strict cookie configuration (AUTH-014) is the primary mechanism; an additional CSRF token is required if any state-changing endpoint accepts requests from non-same-site origins.

**SEC-012** Financial data fields (transaction amounts, account balances, category names) shall not appear in application logs, error logs, or monitoring payloads.

**SEC-013** The system shall not use third-party JavaScript analytics, tracking, or advertising scripts that receive user financial data.

**SEC-014** Dependency management: the application shall use a lock file (e.g., package-lock.json, Pipfile.lock). All production dependencies shall be regularly scanned for known CVEs. Critical CVEs shall be patched within 7 days of disclosure.

**SEC-015** The system shall implement Content-Security-Policy that restricts script sources to the application's own domain and explicitly allowlisted CDN URLs. `unsafe-inline` and `unsafe-eval` must not be in the script-src directive.

### 12.2 Accessibility Requirements

**ACC-001** The system shall conform to WCAG 2.1 Level AA for all user-facing pages.

**ACC-002** Colour contrast ratio shall be a minimum of 4.5:1 for body text and UI text, and 3:1 for large text (18pt+ or 14pt+ bold) and meaningful UI components.

**ACC-003** All interactive elements (buttons, links, form fields, navigation items) shall be keyboard-accessible and operable without a mouse.

**ACC-004** Keyboard focus indicators shall be visible at all times. The system shall not remove the browser's default focus ring without replacing it with an equally or more visible custom indicator.

**ACC-005** All images, icons, and non-text content that conveys information shall have descriptive `alt` attributes or ARIA labels.

**ACC-006** All form fields shall have associated `<label>` elements or ARIA `aria-label`/`aria-labelledby` attributes.

**ACC-007** Error messages shall identify the specific field in error and describe the problem in plain language. Error messages shall not rely solely on colour to convey the error state.

**ACC-008** No content shall flash more than 3 times per second (WCAG 2.3.1).

**ACC-009** Touch targets on mobile viewports shall be a minimum of 44×44 CSS pixels (WCAG 2.5.5 AAA, adopted as AA for this application given the mobile-first context).

**ACC-010** The dashboard and all primary views shall be operable on a 375px viewport width with no horizontal scroll.

### 12.3 Usability Requirements

**USA-001** Free tier feature caps shall be enforced with an upgrade prompt, never with a silent failure, an empty error message, or an unexplained disabled state.

**USA-002** The system shall display at most 1 upgrade prompt per user session for the same trigger.

**USA-003** Every list view that may be empty (accounts, transactions, budgets, goals) shall display a contextual empty-state illustration and a primary action CTA (e.g., "Add your first transaction").

**USA-004** Forms shall not reset successfully entered fields on validation failure. Only the invalid field(s) shall receive an error state.

**USA-005** Destructive actions (delete account, delete transaction, delete budget) shall require an explicit confirmation step (a modal confirmation dialogue) before execution. The confirmation dialogue shall clearly state what will be deleted and whether the action is reversible.

**USA-006** The first-run onboarding flow shall have a visible Skip option on every step. No step shall be mandatory to reach the dashboard.

---

## 13. External Integrations and Dependencies

### 13.1 Email Delivery Service

**INT-001** The system shall use a reputable transactional email provider for all system-generated emails (verification, password reset, budget alerts, subscription confirmations). Shared hosting SMTP relays must not be used.

**INT-002** The sending domain shall have SPF, DKIM, and DMARC DNS records configured and verified before the first email is sent in production.

**INT-003** The email sending domain and IP address used for transactional email shall be separate from any domain/IP used for marketing email. *(Launch deferral: if no marketing email is planned for the v1.0 launch, domain separation is not required at launch. It must be in place before any marketing email is ever sent.)*

**INT-004** The system shall handle email delivery failures gracefully: a failed delivery attempt shall be retried up to 3 times with exponential backoff before the attempt is abandoned and logged as failed.

**INT-005** The system shall respect email bounce notifications from the email provider: hard-bounced addresses shall be marked as undeliverable and no further emails shall be sent to them.

**INT-006** The system shall process unsubscribe requests for marketing email (not applicable to critical transactional email: verification, password reset, payment confirmation). *(Launch deferral: if no marketing emails are sent at v1.0 launch, this requirement may be deferred. It becomes a hard requirement before the first marketing email send and must not be deferred beyond that point.)*

**INT-007** Email deliverability to Gmail, Outlook, and Yahoo shall be verified using an email seed testing tool before the production launch.

**INT-008** (Dependency, not requirement) The specific email delivery provider is an operational decision. Options include AWS SES, SendGrid, Postmark, and Mailgun. The provider must support: SMTP/API sending, bounce and complaint webhooks, DKIM signing, and suppression list management.

### 13.2 Payment Gateway

**INT-009** The payment gateway used for Pro subscription billing must be a provider operating in Pakistan. Stripe must not be used (CON-006). (OQ-8: specific gateway TBD.)

**INT-010** The payment gateway integration shall support recurring billing (monthly and annual subscription cycles).

**INT-011** The system shall process payment confirmation via a server-to-server webhook callback from the payment gateway, not via client-side redirect alone. Pro tier access shall be granted only after the server-side webhook confirms successful payment.

**INT-012** Payment gateway API credentials shall be stored in a secrets management service, not in source code or configuration files in version control.

**INT-013** The system shall store only a payment reference ID (gateway-issued), not raw card numbers, CVVs, or bank account numbers. PCI-DSS requirements shall be minimised by ensuring all card data flows through the payment gateway's hosted fields or redirect pages.

**INT-014** In the event the payment gateway is unavailable, the system shall not block existing Pro users' access. Subscription validity shall be cached and re-validated on a schedule, not on every request.

**INT-015** The system shall send a subscription confirmation email to the user within 5 minutes of successful payment.

**INT-016** (Dependency) The manual payment bridge (FR-085) requires an internal ops process to review payment submissions and activate accounts. This process must be documented and operable within 24 hours of a payment submission, until the automated gateway is live.

---

## 14. Subscription and Feature-Limit Behaviour

**SUB-001** Feature-limit enforcement shall be performed server-side at the API layer. Client-side UI that hides or disables features is supplementary and must not be treated as the enforcement mechanism.

**SUB-002** When a Free tier user attempts to exceed a cap (4th account, 4th budget, 2nd goal), the API shall return HTTP 403 with error code `free_tier_limit_exceeded` and a message indicating the specific limit and how to upgrade.

**SUB-003** When a Free tier user requests transactions older than 6 months via the transaction list filter or monthly summary navigation, the API shall return a 403 with error code `free_tier_history_limit`. This restriction applies to FR-040 (transaction list view) and FR-076 (monthly summary navigation) only. The data export endpoint (FR-087) is explicitly exempt: a Free tier user's export shall include all transactions without a date range restriction, consistent with MT-007 and AC-031.

**SUB-004** Upon downgrade from Pro to Free (at billing period end), no existing data shall be deleted. The user retains read access to all historical data. Write access to new records is capped at Free tier limits going forward.

**SUB-005** A downgraded user with more than 3 accounts shall retain all accounts in read mode. No new accounts shall be creatable until the count drops to 3 or below. The system shall not auto-delete excess accounts.

**SUB-006** A downgraded user with more than 3 active budgets for the current month shall retain all budgets in read mode. No new budgets shall be creatable for the current or future months until the count drops to 3 or below.

**SUB-007** A downgraded user with more than 1 active savings goal shall retain all goals in read mode. No new goals shall be creatable until the count drops to 1 or below.

**SUB-008** The system shall display each cap limit and the user's current usage in the account settings page, so the user can understand how close they are to the limit and what they would gain by upgrading.

**SUB-009** The monthly subscription billing date shall be fixed to the day of the month on which the user first upgraded. If the upgrade date is on a day that does not exist in a given month (e.g., 31st), the billing date shall roll to the last day of the month.

**SUB-010** Annual subscriptions shall bill on the same calendar day each year. Pro access is granted immediately on annual subscription and lapses on the same date the following year. *(Launch complexity note: annual billing adds payment gateway configuration and proration complexity. If the selected gateway (OQ-8) does not support annual recurring billing at launch, a monthly-only launch is acceptable. Annual billing must be added within 60 days of launch.)*

**SUB-011** The system shall send a renewal reminder email to Pro users 7 days before their next billing date.

**SUB-012** The system shall send a cancellation confirmation email when a user cancels their Pro subscription, stating the date on which Pro access will expire.

---

## 15. Logging, Monitoring, Backup and Recovery

### 15.1 Audit Logging

**LOG-001** The system shall maintain an immutable audit log. The audit log shall record all create, update, and delete operations on the following resource types: transactions, financial accounts, budgets, savings goals, and goal contributions.

**LOG-002** Each audit log entry shall record: timestamp (UTC, millisecond precision), user ID (the owner of the resource), action type (create / update / delete), resource type, resource ID, before-state summary (key identifying fields: type, category, account; not financial amounts), after-state summary (same fields).

**LOG-003** Financial amount values (transaction amount, budget limit, goal target) must not appear in audit log entries. Audit logs shall be safe to retain after user data deletion with minimal PII exposure.

**LOG-004** Audit log entries must not be deletable or modifiable via any application API endpoint. Deletion of a financial record shall create a "deleted" audit log entry, not remove the original entry.

**LOG-005** Audit logs shall be retained for a minimum of 2 years.

**LOG-006** Each authentication event (login, logout, failed login, password change, token refresh) shall be recorded in the audit log with: timestamp (UTC), user ID or attempted email, action, IP address (hashed), and outcome (success/failure).

### 15.2 Application Logging

**LOG-007** The application shall emit structured logs (JSON format) for all API requests, recording: timestamp (UTC), request ID, HTTP method, path (without query parameters containing user data), HTTP status code, response time (milliseconds).

**LOG-008** Application logs shall not contain: user financial data (amounts, category names), passwords, authentication tokens, raw request or response bodies.

**LOG-009** Log verbosity levels shall be configurable without code deployment: ERROR, WARN, INFO, DEBUG. The production default shall be INFO.

### 15.3 Monitoring and Alerting

**LOG-010** The system shall implement real-time error monitoring that alerts the operations team when the 5xx error rate exceeds 1% over a 5-minute rolling window.

**LOG-011** The system shall implement uptime monitoring with external probes checking the primary domain and `/api/v1/health` endpoint at minimum every 5 minutes. An alert shall fire after 2 consecutive failed probes.

**LOG-012** The system shall track and report p50, p95, and p99 API response latency per endpoint. A regression alert shall fire if p95 latency for any critical endpoint (transaction list, monthly summary, transaction create) exceeds twice the established baseline for 10 consecutive minutes.

**LOG-013** The system shall maintain an internal metrics dashboard (not user-facing) displaying at minimum: daily active users, transaction volume per day, error rates, subscription counts (Free / Pro), and infrastructure health indicators. This dashboard shall be reviewed weekly.

### 15.4 Backup and Recovery

**LOG-014** The system shall perform automated database backups at minimum once every 24 hours.

**LOG-015** Backups shall be retained for a minimum of 30 calendar days.

**LOG-016** Backups shall be encrypted (SEC-004) and stored in a geographic region different from the primary database.

**LOG-017** The system's Recovery Time Objective (RTO) is 4 hours: the system must be fully restorable within 4 hours of a complete infrastructure failure.

**LOG-018** The system's Recovery Point Objective (RPO) is 24 hours: no more than 24 hours of data may be lost in a worst-case failure scenario. If the database provider supports point-in-time recovery (PITR), it shall be enabled, targeting an effective RPO of 1 hour.

**LOG-019** The backup restore procedure shall be tested (by executing a full restore to a staging environment and verifying data integrity) at least once before the production launch and at least once per calendar quarter thereafter. Test results shall be documented.

**LOG-020** A documented runbook for executing a database restore shall exist and be accessible to all operations personnel before launch.

---

## 16. Acceptance Criteria

This section defines measurable, testable acceptance criteria for each P0 feature group. Criteria are numbered AC-001 through AC-034 and are traceable to functional requirements.

**AC-001** *(FR-001 to FR-011)* A new user can register with a valid email and password, receive a verification email within 60 seconds, click the verification link, and reach the main dashboard. An unverified user attempting to log in is redirected to a "verify your email" screen and cannot access the dashboard.

**AC-002** *(FR-012 to FR-014)* A verified user can log in and log out. After logout, the previously issued refresh token is rejected on a re-use attempt.

**AC-003** *(FR-015 to FR-017)* A user can reset their password via the email flow. The reset link expires after 1 hour. Using the same reset link a second time returns an error. After password reset, all prior sessions are invalidated.

**AC-004** *(FR-022 to FR-028)* A user can create a financial account with all required fields. The account appears on the dashboard immediately. Balance updates within 1 second after adding a transaction to that account.

**AC-005** *(FR-023, FR-050, FR-062)* A Free tier user attempting to create a 4th account, a 4th budget, or a 2nd goal sees an upgrade prompt, not an error or silent failure. The upgrade prompt appears within the same user action (no additional navigation required).

**AC-006** *(FR-031 to FR-035)* A user can create a transaction with all required fields. The transaction appears in the transaction list immediately. The transaction can be edited and deleted (for manually-created transactions; auto-generated Savings Contribution transactions are protected — see AC-034 and FC-010 point 8). Editing a transaction updates account balance and budget progress within 1 second.

**AC-007** *(FR-032, FR-033)* Attempting to save a transaction with amount ≤ 0 returns a field-level validation error. Attempting to save a transaction with a date more than 1 day in the future returns a validation error. Neither error resets other successfully entered form fields.

**AC-008** *(FR-036 to FR-042)* The transaction list paginates correctly at 50 items per page. Filtering by account, category, type, and date range returns the correct subset of transactions. Filter state persists across in-session navigation.

**AC-009** *(FR-040)* A Free tier user filtering for transactions older than 6 months sees an upgrade prompt, not an empty list or an error.

**AC-010** *(FR-043 to FR-047)* System categories are present for all required income and expense types listed in FR-044 and FR-045. No user action can delete a system category. An income transaction cannot be assigned an expense category.

**AC-011** *(FR-048 to FR-059)* A user can create a budget for an expense category. Budget progress updates within 1 second of adding a qualifying transaction. When a Free tier budget is first exceeded (100%), an in-app notification is created and an email is sent within 5 minutes.

**AC-012** *(FR-057)* A Pro tier user receives an in-app notification and email when a budget first reaches 80%, and again when it first exceeds 100%. The 80% alert fires only once per budget-month combination.

**AC-013** *(FR-049)* Attempting to create a second budget for the same category in the same month returns an error (HTTP 409 / duplicate).

**AC-014** *(FR-061 to FR-068)* A user can create a savings goal, record a contribution, and see updated progress (amount saved, percentage, days remaining) within 1 second.

**AC-015** *(FR-070 to FR-079)* The monthly summary displays correct total income, total expenses, and net for the selected month. The displayed totals match the transaction list filtered to the same month (with Savings Contribution transactions excluded from expenses, per FC-003). Each top-5 category percentage represents that category's share of the displayed monthly total expenses. When there are 5 or fewer expense categories with transactions, the top-5 percentages sum to 100%. When more than 5 expense categories have transactions, the top-5 percentages sum to less than 100%. Month-over-month comparison is correct.

**AC-016** *(FR-074, FR-078, FC-001)* The monthly summary chart data is returned by the API as pre-computed aggregated values; the client does not aggregate raw transactions to generate chart data. This is verifiable by inspecting the network response: the monthly summary endpoint returns category totals and overall income/expense totals, not a raw transaction array.

**AC-017** *(FR-080 to FR-086)* A Free tier user can initiate an upgrade to Pro. After successful payment (or manual activation), the user immediately gains Pro access. After downgrade or expiry, existing data is preserved and readable; new records are capped at Free tier limits.

**AC-018** *(MT-004)* The automated cross-tenant probe test suite passes: authenticated as User A, a GET request for a transaction ID belonging to User B returns HTTP 404 or 403, never HTTP 200. This test exists in the CI pipeline and blocks deployment if it fails.

**AC-019** *(AUTH-007, AUTH-008)* After 5 consecutive failed login attempts for the same email, the authentication endpoint returns HTTP 429 with a Retry-After header. A valid credential submitted during the lockout period still returns 429.

**AC-020** *(AUTH-012)* No auto-increment integer IDs appear in API responses or URL paths. All resource identifiers in API responses are UUIDs or equivalent opaque strings.

**AC-021** *(API-004 to API-006)* An API validation failure (e.g., missing required field) returns HTTP 400 with a JSON body conforming to the error structure in API-004. All validation errors in a single request are returned in one response.

**AC-022** *(NFR-001)* Dashboard Time to Interactive, measured on a throttled 4G connection (25 Mbps), is under 3 seconds at the p95 on a fresh page load with 50 recent transactions.

**AC-023** *(NFR-003)* Transaction list API endpoint (100 items, single account filter) responds within 300ms p95, server-measured.

**AC-024** *(LOG-004)* No application API endpoint allows deletion or modification of an audit log entry. A test call to any such endpoint (if it exists) returns 404 or 405.

**AC-025** *(LOG-014 to LOG-019)* A full database restore to staging from the most recent automated backup is executed and verified before launch. Restore time is documented and confirmed to meet the 4-hour RTO.

**AC-026** *(ACC-002)* Colour contrast for all body text and interactive elements meets 4.5:1 ratio, verified with an automated accessibility scanner (axe, Lighthouse, or equivalent) on the dashboard, transaction list, and budget pages.

**AC-027** *(SEC-006)* No parameterised query test (OWASP ZAP or equivalent DAST scan) finds SQL injection vulnerability in any API endpoint before launch.

**AC-028** *(FC-011, FR-071, FR-072)* Two test scenarios verify the monthly category breakdown. In both, include at least one Savings Contribution transaction and confirm it does not appear in the category breakdown and does not alter the displayed monthly total expenses. **(a) ≤5 expense categories (non-Savings-Contribution):** the sum of all displayed category line-item amounts equals the displayed monthly total expenses (which excludes Savings Contribution transactions per FC-003). **(b) >5 expense categories:** the sum of the displayed top-5 line-item amounts is less than the displayed monthly total expenses; each of the five displayed amounts matches its category's actual expense total for the month; the remaining categories contribute to the displayed total but are not shown as individual line items in the breakdown; the top-5 subtotal plus the remaining categories' totals equals the displayed monthly total expenses.

**AC-029** *(FC-012)* The total expenses shown in the dashboard summary widget equals the total expenses shown in the monthly summary view for the same current month.

**AC-030** *(BR-003)* All PKR amounts displayed in the UI use South Asian number formatting: 100,000 is displayed as "1,00,000", 1,000,000 as "10,00,000".

**AC-031** *(FR-087)* A logged-in user (Free or Pro) can initiate a data export from account settings. The downloaded file is valid JSON. It contains all transactions without a date restriction (a Free tier user's export includes transactions older than 6 months). It includes accounts, budgets, goals, and goal contributions. The export begins downloading within 60 seconds for a dataset of up to 10,000 transactions.

**AC-032** *(FR-088)* A logged-in user can initiate account deletion. The flow requires password entry before proceeding. After confirmation: the user's current session is invalidated immediately; a confirmation email is sent within 5 minutes; the user cannot log back in with the same credentials; all user-owned data is confirmed absent from the live system within 30 calendar days.

**AC-033** *(NFR-013, NFR-014)* When a transaction is created while offline and the client syncs on reconnection: the transaction is created exactly once on the server. A second sync attempt using the same idempotency key returns HTTP 409 and does not create a duplicate. When two transactions are created offline in sequence, they appear in the transaction list in the order they were created (not reversed or reordered by the server).

**AC-034** *(FC-010, FC-002, FC-003, FC-006, FR-066)* After recording a savings goal contribution of PKR 10,000 linked to a financial account: (a) the goal's total_saved increases by exactly PKR 10,000; (b) the linked account's current balance decreases by exactly PKR 10,000; (c) the monthly total expenses in the monthly summary do NOT increase (the contribution does not appear in the spending breakdown); (d) no active budget for any category shows an increase in amount spent; (e) a Savings Contribution transaction appears in the transaction list for that account with the correct date and amount. All five assertions must hold simultaneously. Additionally, the lifecycle is verified: (f) attempting to edit or delete the auto-created Savings Contribution transaction directly from the transaction list displays the system-protection message directing the user to the goal contribution instead (FC-010 point 8); (g) deleting the goal contribution atomically removes the Savings Contribution transaction from the account, restores the account balance, and reduces the goal's total_saved by PKR 10,000 (FC-010 point 7); no orphaned transaction or inconsistent balance remains after deletion.

---

## 17. Assumptions, Constraints, Dependencies and Open Questions

### 17.1 Confirmed Assumptions

**A-001** Target users (early adopters) are comfortable using the application in English. Urdu language support is Phase 2.

**A-002** Target users have smartphones with modern browsers and adequate internet connectivity. The PWA offline mode is a resilience feature, not a primary use mode.

**A-003** The primary user device type for initial launch is mobile (Android or iOS), making mobile-first design the correct approach.

**A-004** A meaningful segment of the target market is willing to pay for personal finance software. This assumption must be validated via pre-launch user research before finalising PRO tier pricing (OQ-3).

### 17.2 Constraints

**CON-001 through CON-007** are stated in Section 2.4.

**CON-008** The SRS covers only v1.0 Launch scope (P0 features). Requirements for Phase 1.1, Phase 1.2, and beyond are explicitly excluded and must not be implemented.

**CON-009** This SRS does not specify database schema, infrastructure architecture, or programming language choices. Those are implementation decisions.

**CON-010** The system must not be deployed to production until: AC-018 (cross-tenant probe tests) passes in CI, AC-025 (backup restore test) is documented, AC-027 (SQL injection scan) passes, OQ-6 (privacy policy and terms of service legal review) is signed off, and OQ-7 (SBP/SECP regulatory compliance confirmation) is confirmed in writing (DEP-005).

### 17.3 Dependencies

**DEP-001** Launch is blocked on selection and integration of a payment gateway (OQ-8) or completion of the manual payment bridge fallback (FR-085).

**DEP-002** Launch is blocked on completion of the legal review of the privacy policy and terms of service (OQ-6).

**DEP-003** Email delivery (INT-001 through INT-007) must be fully configured, with SPF/DKIM/DMARC set up and deliverability tested, before launch.

**DEP-004** Automated backup configuration (LOG-014 to LOG-016) must be in place and tested (LOG-019) before launch.

**DEP-005** Prior to production launch, the team must obtain a written confirmation from a qualified Pakistani legal or regulatory advisor that the system's implemented security controls (SEC-001 to SEC-015), data-retention policies (LOG requirements), and audit logging (LOG-001 to LOG-006) comply with current SBP and SECP requirements for a personal finance application that does not hold, transmit, or custody user funds (OQ-7). If additional technical requirements are identified during this review, they must be added to this SRS before the system is deployed. This requirement is distinct from the privacy policy and terms of service review (OQ-6 / DEP-002), which covers legal documents, not technical controls.

### 17.4 Open Questions

The following open questions from PRD v1.1 are carried forward unresolved. No requirements in this SRS depend on their resolution unless explicitly noted.

**Blocks key:** "**Hard launch blocker**" = cannot deploy to production without resolving (backed by DEP or CON-010). "**Launch (workaround exists)**" = may launch if workaround is in place. "**Pre-launch (confirm)**" = must be reviewed/confirmed before launch but may not require new requirements. "**Launch (decision needed)**" = needs a team decision before launch but does not block engineering. "**Phase 1.x**" = not needed for v1.0 launch.

| ID | Question | Blocks |
|----|----------|--------|
| OQ-1 | Is "Daraayi" the final brand name? Trademark check required in Pakistan. | **Pre-launch (confirm)** — a closed beta may proceed while the check is in progress; public general launch requires trademark clearance |
| OQ-2 | SECP classification of investment research features — does displaying market data alongside a user portfolio constitute "investment advisory"? | Phase 1.2 |
| OQ-3 | Pro tier pricing (PKR 399 vs 599 vs 799/month) — requires willingness-to-pay survey with 100+ target users. | **Launch (decision needed)** — pricing must be set before public launch marketing |
| OQ-4 | Process for obtaining and refreshing PSX stock Shariah compliance labels. | Phase 1.2 |
| OQ-5 | CDNS National Savings data freshness — no public API; manual monitoring, automation, or data vendor required. | Phase 1.2 |
| OQ-6 | Pakistani legal advisor review of privacy policy and terms of service (PDPA compliance). | **Hard launch blocker** (DEP-002, CON-010) |
| OQ-7 | SBP/SECP regulations on data retention, encryption, and audit requirements for a personal finance app that does not hold funds. Confirm existing SEC-001–SEC-015 and LOG requirements are sufficient; add requirements if they are not. | **Hard launch blocker** (DEP-005, CON-010) |
| OQ-8 | Payment gateway selection (JazzCash Merchant, Easypaisa Merchant, Telr, HBL PayConnect, or Paymob). | **Launch (workaround exists)** — manual bridge fallback FR-085 (DEP-001); automated gateway required within 30 days of launch |
| OQ-9 | LLM data routing compliance: does sending anonymized transaction summaries to an overseas LLM API comply with SBP cloud data policy and Pakistani data protection regulations? | Phase 1.1 AI features |
| OQ-10 | iOS Web Push UX strategy: add-to-home-screen gate vs. email as primary notification channel for iOS users. | Phase 1.1 push notifications |
| OQ-11 | PSX and MUFAP market data licensing costs and terms. | Phase 1.2 |

---

## 18. Requirements Traceability Matrix

This matrix maps PRD v1.1 features and sections to their corresponding SRS requirements. Items marked Phase 1.1+ are out of scope for this SRS and not mapped.

| PRD v1.1 Reference | PRD Feature | SRS Requirements |
|-------------------|-------------|-----------------|
| Sec 4, FR-001–FR-003 | User registration (account management) | FR-001 to FR-021 |
| Sec 4.1 (v1.0 tag) | Financial account management (CRUD) | FR-022 to FR-030 |
| Sec 4.1 (v1.0 tag) | Transaction entry (income/expense) | FR-031 to FR-042, BR-001 to BR-021, FC-001 to FC-012 |
| Sec 4.1 (v1.0 tag) | System categories (pre-seeded) | FR-043 to FR-047, BR-016 to BR-018 |
| Sec 4.1 (v1.0 tag) | Budget creation and tracking | FR-048 to FR-060, BR-022 to BR-024, FC-006 |
| Sec 4.1 (v1.0 tag) | Budget alerts (100% Free, 80%+100% Pro) | FR-056 to FR-059, AC-011, AC-012 |
| Sec 4.1 (v1.0 tag) | Savings goals | FR-061 to FR-069, FC-007, FC-010 |
| Sec 4.1 (v1.0 tag) | Monthly in-app summary | FR-070 to FR-079, FC-003 to FC-008, FC-011, FC-012 |
| Sec 4.1 (Phase 1.1 tag) | Custom categories | *Deferred — not in this SRS* |
| Sec 4.1 (Phase 1.1 tag) | Recurring transactions | *Deferred — not in this SRS* |
| Sec 4.1 (Phase 1.1 tag) | Debt tracking | *Deferred — not in this SRS* |
| Sec 4.1 (Phase 1.1 tag) | CSV import | *Deferred — not in this SRS* |
| Sec 4.1 (Phase 1.2 tag) | Net worth, assets, investment research | *Deferred — not in this SRS* |
| Sec 7 | AI features (all tiers, constraints) | CON-003; AI features themselves deferred to Phase 1.1+ |
| Sec 9 | Subscription tiers (Free + Pro at v1.0) | FR-080 to FR-086, SUB-001 to SUB-012 |
| Sec 10.1 | Data encryption | SEC-001 to SEC-004 |
| Sec 10.2 | Authentication | AUTH-001 to AUTH-014, FR-012 to FR-017 |
| Sec 10.3 | Input validation | SEC-005, SEC-006, BR-001 to BR-024 |
| Sec 10.4 | Rate limiting | AUTH-007, AUTH-008, API-005 (429) |
| Sec 10.5 | Data privacy / user rights | MT-007, MT-008, MT-009, FR-087 (export), FR-088 (account deletion) |
| Sec 10.6 | Sensitive data handling | SEC-012, LOG-008, AUTH-002, API-011, API-012 |
| Sec 10.7 | Multi-tenant data isolation (new) | MT-001 to MT-006, AUTH-010, AUTH-011 |
| Sec 10.8 | Authorization model (new) | AUTH-009 to AUTH-011, MT-002 |
| Sec 10.9 | Audit logging (new) | LOG-001 to LOG-006 |
| Sec 11 | Accessibility (WCAG 2.1 AA) | ACC-001 to ACC-010, AC-026 |
| Sec 11.3 | PKR formatting | BR-003, BR-004, API-010, AC-030 |
| Sec 11.5 | First-run onboarding | Workflow 5.1, USA-006 |
| Sec 11.6 | Performance targets and offline sync | NFR-001 to NFR-016, AC-022, AC-023, AC-033 |
| Sec 12 (v1.0 tag) | MVP scope: core features listed | Fully covered by FR-001 to FR-088 and all non-FR sections |
| Sec 12 (v1.0 tag) | Infrastructure requirements | LOG-010 to LOG-020, DEP-001 to DEP-004 |
| Sec 15 | Technical & operational requirements | INT-001 to INT-016, LOG-007 to LOG-020, NFR-011, NFR-012 |
| Sec 15.1 | Email delivery | INT-001 to INT-008, FR-007, FR-016, FR-058 |
| Sec 15.3 | Backup RTO/RPO | LOG-014 to LOG-020 |
| Sec 15.4 | Monitoring | LOG-010 to LOG-013 |
| Sec 15.5 | CI/CD pipeline | (Operational requirement; outside SRS scope; noted in CON-010) |
| Sec 15.6 | API design | API-001 to API-014 |
| Sec 16 | Assumptions, risks, open questions | Section 17 of this SRS |
| Sec 17 | MVP Feature Priority Matrix (P0 items) | AC-001 to AC-034 (each P0 acceptance criterion maps here) |
| Sec 17 | MVP Feature Priority Matrix (P1 items) | *Phase 1.1 — not in this SRS* |
| Sec 17 | MVP Feature Priority Matrix (P2 items) | *Phase 1.2 — not in this SRS* |

---

## Appendix A: Requirement Count Summary

| Category | Count |
|----------|-------|
| Functional Requirements (FR-) | 88 |
| Business Rules (BR-) | 24 |
| Financial Calculation Rules (FC-) | 12 |
| Authentication / Authorization (AUTH-) | 14 |
| Multi-Tenant Isolation (MT-) | 10 |
| API Behaviour (API-) | 14 |
| Non-Functional Requirements (NFR-) | 16 |
| Security Requirements (SEC-) | 15 |
| Accessibility Requirements (ACC-) | 10 |
| Usability Requirements (USA-) | 6 |
| Integration Requirements (INT-) | 16 |
| Subscription Requirements (SUB-) | 12 |
| Logging / Monitoring / Recovery (LOG-) | 20 |
| Acceptance Criteria (AC-) | 34 |
| **Total** | **291** |

---

## Appendix B: Self-Review — Contradictions, Gaps and Vague Criteria Resolved

The following issues were identified and resolved during the final SRS review:

**B-1 (Resolved):** PRD v1.1 Section 4.1 listed "transfers between accounts" under transaction entry without a phase tag. The SRS explicitly defers transfer transactions to Phase 1.1 (CON-008, following PRD v1.1 Section 12.3 which lists transfers as a Phase 1.1 feature).

**B-2 (Resolved):** PRD v1.1 Section 4.1 stated "system categories (pre-seeded, cannot be deleted)" but did not list the minimum set. The SRS expands this to explicit minimum category lists in FR-044 and FR-045.

**B-3 (Resolved):** The PRD stated balance updates "within 1 second" in the acceptance criteria but did not state this as a requirement for all derived values. The SRS generalises this to all derived values (account balance, budget progress, goal progress, monthly summary) in FR-028, FR-053, FR-066, and FC-009.

**B-4 (Resolved):** The PRD stated the Free tier has a "6-month transaction history view" but did not specify whether this applies to the monthly summary navigation, the data export, or only the transaction list. The SRS specifies: 6-month limit applies to the transaction list filter view (FR-040) and monthly summary navigation (FR-076), but NOT to data export (MT-007 — export is unrestricted regardless of tier).

**B-5 (Resolved):** The PRD acceptance criterion for multi-tenant isolation said "404 or 403" but AUTH-011 specified 404 only. The SRS resolves this by specifying 404 as the standard (to prevent confirming existence) but noting 403 is acceptable in contexts where existence is already established (e.g., a subscription-tier gate on a known resource). MT-004 retains "404 or 403" for the probe test to match PRD intent.

**B-6 (Resolved):** The PRD (Section 12.2) mentioned subscription billing but did not specify what happens if a Pro user is on the 31st of a month. SUB-009 addresses the edge case.

**B-7 (Remaining gap — requires product decision):** The PRD does not specify what happens when a goal contribution is linked to an account with insufficient balance (would result in a negative account balance). FC-010 states the system warns but does not block. If the team prefers to block overdraft on linked contributions, FC-010 must be revised before implementation.

**B-8 (Remaining gap — requires product decision):** The PRD does not specify whether a "deleted" transaction that was linked to a budget should affect the audit log description of the budget (i.e., does the budget progress change reflect in the audit trail?). LOG-002 covers the transaction deletion event; a separate requirement may be needed if real-time budget recalculation events are to be audited separately.

---

### v1.1 Audit Changes (2026-11-28)

The following issues were identified and resolved during the v1.1 quality audit:

**B-9 (Resolved):** Savings goal contributions linked to a financial account caused double-counting: the contribution appeared both as a goal deposit and as a monthly expense, inflating spending reports. Resolution: (a) renamed the transaction category to "Savings Contribution" and added it to FR-044 as a system-reserved category; (b) updated FC-003 to explicitly exclude Savings Contribution transactions from monthly expense totals; (c) rewrote FC-010 to establish that goal `total_saved` is sourced from contribution records (not transaction aggregation), and to list all calculation exclusions (monthly totals, budget progress, budget alerts) alongside the single inclusion (account balance via FC-002).

**B-10 (Resolved):** FR-030 contained a self-contradiction: it said the system "shall prevent" deletion of the last account, then "(system may allow it with a strong warning)". Resolution: clarified the decision — deletion of the last account is permitted after an explicit confirmation dialogue, with specified warning text that the action cannot be undone and all associated data will be deleted.

**B-11 (Resolved):** NFR-009 and NFR-010 specified offline write queuing but were silent on duplicate prevention, replay ordering, per-write failure handling, and sync UI feedback. Resolution: added four new requirements NFR-013 (idempotency keys: UUID v4, Idempotency-Key header, HTTP 409 on duplicate within 24 h), NFR-014 (FIFO flush order), NFR-015 (per-write failure notification with discard/resubmit options), and NFR-016 (persistent sync indicator showing queued write count).

**B-12 (Resolved):** Data export and account deletion were covered only in Section 9 (MT-007, MT-008) with no corresponding Functional Requirements in Section 4, leaving "FR-??" in the RTM. Resolution: added Section 4.9 with FR-087 (data export — JSON, all data, no date restriction, ≤60 s for 10,000 transactions) and FR-088 (account deletion — password confirmation, irreversibility warning, immediate session revocation, confirmation email within 5 min, data deletion within 30 days). RTM entry updated accordingly.

**B-13 (Complexity note — deferred decision):** SUB-010 (annual subscriptions) adds payment-gateway complexity that may not be supportable at launch. INT-003 (marketing email domain separation) and INT-006 (marketing email unsubscribe) are only needed if marketing email is active at launch. All three retain their requirements but carry explicit launch-deferral notes; the team should confirm inclusion or deferral before the first production release.

**B-14 (Resolved):** Section 16 header incorrectly stated "AC-001 through AC-040"; only AC-001 through AC-034 exist after the v1.1 additions. Header corrected.

**B-15 (Resolved):** AC-016 referenced "FC-001, FC-078" — FC-078 does not exist (FC only extends to FC-012); the intended cross-reference was FR-078. Corrected to "FR-074, FR-078, FC-001".

**B-16 (Resolved):** NFR-010 body contained the erroneous label "FR requirement: NFR-009". Corrected to "(see NFR-009)".

---

### v1.2 Consistency Audit Changes (2026-11-28)

**B-17 (Resolved):** SUB-003 said the 6-month history restriction applied "via filter or export", directly contradicting FR-087 (all transactions, no date restriction), MT-007 (export unrestricted regardless of tier), and AC-031 (Free user export includes transactions older than 6 months). Resolution: SUB-003 rewritten to apply only to the transaction list filter (FR-040) and monthly summary navigation (FR-076), with an explicit exemption for the data export endpoint (FR-087).

**B-18 (Resolved):** AC-028 tested top-5 category amounts against "the sum of all expense transactions", which includes Savings Contribution transactions. This contradicts FC-003 (Savings Contribution excluded from monthly totals) and FC-011 (category breakdown sum = displayed monthly total expenses). Resolution: AC-028 rewritten to compare against the displayed monthly total expenses, explicitly noting the Savings Contribution exclusion and requiring a Savings Contribution test transaction in the test scenario.

**B-19 (Resolved):** AC-015 stated "Top-5 category percentages sum to 100% (or less if fewer than 5 categories have expenses)". This is incorrect when more than 5 categories have expenses — the top 5 would sum to less than 100% in that case too. Resolution: AC-015 rewritten to state that percentages represent each category's share of monthly total expenses; the top-5 sum to 100% only when there are 5 or fewer expense categories, and sum to less than 100% when there are more.

**B-20 (Resolved):** FR-048 allowed a budget to be created for any expense system category, including "Savings Contribution". Because FC-006 and FC-010 point 3 exclude Savings Contribution transactions from budget progress calculations, such a budget would permanently display 0% progress regardless of how many contributions are made. Resolution: FR-048 updated to exclude the "Savings Contribution" category from the budget creation category selector, with the rationale stated in the requirement.

**B-21 (Resolved):** NFR-009 said only that "write operations shall be queued" without specifying which reads are served offline or which writes are queued. NFR-010 clarified writes (transaction creation only) but was inconsistent with the implied broader scope of NFR-009. Resolution: NFR-009 rewritten with two explicit sub-parts: (a) offline reads supported (dashboard, transaction list, account balances, budget progress, goal progress from cache); (b) offline writes in v1.0 are transaction creation only. All other writes fail gracefully with a "No internet connection" message and are not queued. NFR-010 updated to reference "NFR-009 part b" for consistency.

**B-22 (Resolved):** RTM listed "Fully covered by FR-001 to FR-086 and all non-FR sections" for the v1.0 MVP scope, omitting FR-087 and FR-088. The P0 acceptance criteria row listed "AC-001 to AC-030", omitting AC-031 to AC-034 added in v1.1. The NFR row omitted NFR-013–016 and AC-033. All three rows corrected.

**B-23 (Resolved):** FR-026 was silent on what happens to Savings Contribution transactions when their linked account is deleted or reassigned. Because goal total_saved is authoritative from contribution records (FC-010 point 1), deleting those transactions does not corrupt goal balances — but this was not stated, leaving an apparent orphaned-data risk. Resolution: FR-026 updated to explicitly state that (a) both deletion and reassignment options apply uniformly to Savings Contribution transactions, (b) goal totals are unaffected because they are sourced from contribution records not transactions, and (c) on reassignment, the user is warned that the Savings Contribution transaction will reduce the destination account's balance.

**B-24 (Resolved):** FR-030's confirmation dialogue text said "goal contributions associated with it", which is imprecise — goal contribution records belong to goals, not to accounts; only the auto-created Savings Contribution transactions belong to the account. The dialogue text also implied goal data would be deleted. Resolution: FR-030 confirmation text corrected to specifically name "Savings Contribution transactions" and explicitly state "Your savings goal totals will not change."

---

### v1.3 Targeted Consistency Corrections (2026-11-28)

**B-25 (Resolved):** FC-011 stated "the sum of all displayed line items in the monthly category breakdown shall equal the displayed monthly total expenses." This is only true when ≤5 expense categories have transactions. When >5 categories exist, only the top-5 are displayed (FR-071) and their sum is a subtotal, not the full total. AC-028 (v1.2) repeated the same incorrect claim. Resolution: FC-011 rewritten to explicitly distinguish the two cases: when all categories are shown (≤5), the sum equals the total; when only the top-5 are shown (>5), the sum is a subtotal. AC-028 rewritten as a two-scenario test that correctly validates both cases and requires a Savings Contribution test transaction in both.

**B-26 (Resolved):** FC-010 covered the initial creation of Savings Contribution transactions (points 1–2) and goal-level deletion (point 6), but was silent on what happens when an individual goal contribution is deleted and on whether auto-created transactions are directly editable or deletable from the transaction list. This created a potential for silent inconsistency: deleting a goal contribution while leaving the corresponding Savings Contribution transaction intact would cause the account balance to reflect a deduction that no longer has a goal counterpart, while editing the transaction directly would cause the account balance and goal balance to diverge. Resolution: added FC-010 point 7 (goal contribution deletion atomically removes the linked Savings Contribution transaction and recomputes the goal balance) and FC-010 point 8 (auto-created Savings Contribution transactions are not directly editable or deletable from the transaction UI; a protection message directs the user to the goal contribution). AC-034 extended with assertions (f) and (g) to verify these lifecycle rules.

**B-27 (Resolved):** Section 2.3 (Operating Environment) stated "Requires internet connectivity for all write operations", which contradicts NFR-009 (transaction creation queued offline) and NFR-010–NFR-016 (the full offline write queue specification). Resolution: Section 2.3 connectivity bullet rewritten to correctly state that transaction creation is queued offline via NFR-009 while all other write operations require connectivity; the full list of offline-readable views is also stated.

**B-28 (Resolved):** OQ-7 (SBP/SECP regulatory compliance) was listed in the OQ table as "Launch" but had no corresponding DEP or CON-010 reference, creating an inconsistency with OQ-6 which was explicitly backed by DEP-002 and CON-010. OQ-1 used the same unlabelled "Launch" value. OQ-8 had a workaround but that was not clearly distinguished from a hard blocker. The table provided no key to interpret "Launch" vs "Launch (hard blocker)" vs "Launch (or manual bridge)". Resolution: added DEP-005 (pre-launch written confirmation of SBP/SECP compliance for existing technical requirements); updated CON-010 to include OQ-7; added an explicit blocker key to the OQ table; updated OQ-1, OQ-7 "Blocks" values to use the key's terminology; OQ-6 and OQ-8 unchanged in substance.

---

### v1.4 Final Targeted Corrections (2026-11-28)

**B-29 (Resolved):** FR-034 stated "the system shall allow a logged-in user to edit **any** existing transaction they own", and FR-035 stated the same for deletion. Neither requirement acknowledged the exception introduced in FC-010 point 8 (auto-created Savings Contribution transactions are not directly editable or deletable from the transaction list UI). This meant FR-034 and FR-035 directly contradicted FC-010 point 8, with no way for an implementer to know which rule takes precedence. Resolution: added an explicit **Exception** clause to FR-034 and FR-035 cross-referencing FC-010 point 2 (auto-creation) and FC-010 point 8 (protection). Added a parenthetical caveat to AC-006 directing the reader to AC-034 and FC-010 point 8 for the SC transaction exception.

**B-30 (Resolved):** FR-026 addressed what happens to Savings Contribution transactions when their linked account is deleted or reassigned, but was silent on what happens to the **goal contribution record's account reference** in both cases. After account deletion: (a) option (a) — SC transaction deleted: the contribution record would still reference the deleted account, leaving an orphaned/misleading foreign key; (b) option (b) — SC transaction reassigned: the contribution record would still reference the old (now-deleted) account, while the transaction now lives on a different account. Resolution: FR-026 updated for both options: option (a) now requires the contribution record's account reference to be cleared atomically; option (b) now requires it to be updated to the new destination account. In both cases, neither the transaction nor the contribution record retains any reference to the deleted account.

---

*End of Daraayi SRS v1.4*
