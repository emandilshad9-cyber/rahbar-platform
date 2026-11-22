---
inclusion: always
---

# Product Context: Rāhbar

Rāhbar is an AI-powered, Shariah-aware investment advisory and portfolio analytics platform for retail investors in Pakistan. It provides educational guidance, not licensed financial advice or trade execution.

## Release 1 Scope (Gold Vertical Slice)

- Firebase-based authentication and user management
- Structured financial onboarding profile (income, expenses, dependents, savings, risk tolerance, horizon)
- Computed metrics: investable surplus, recommended emergency reserve, liquidity priority
- Live gold price (PKR per tola, per 10 grams, per gram) with fallback chain
- Historical gold analytics: percentage changes over 7D/30D/90D/180D/365D/since-start, 365-day high/low
- Gold RAG chat advisor grounded in AAOIFI Shariah Standard No. 57
- Portfolio holdings log: track gold purchases with quantity, unit, price, date
- Dashboard P/L: unrealised profit/loss, current valuation, percentage returns

## Explicitly Out of Scope for Release 1

- Trade execution or brokerage
- Shariah-compliant stocks and funds (Release 2)
- Property and business guidance (Release 2)
- Cryptocurrency, forex, interest-bearing instruments, derivatives, futures, margin, leverage (all releases — these are rejected)
- Tax advice or filings
- Fatwas or product-specific Shariah rulings (users are referred to qualified scholars)
- Physical gold appraisal or purity testing

## Mandatory Disclosures

Every gold price display and AI response must indicate:

- Prices are **indicative benchmark values** derived from international spot gold and USD/PKR exchange rates. Local dealer (sarafa) prices may differ due to premiums, spreads, and making charges.
- Rāhbar is **educational only**, not licensed investment advice.
- The corpus is sourced from AAOIFI standards but **is not Shariah-certified** until reviewed by a qualified scholar.
- No forecasts or price targets are provided anywhere in the system.
