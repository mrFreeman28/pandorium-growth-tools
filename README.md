# Pandorium Growth Tools

Four practical checks for owners of service businesses, online stores and restaurants. Give Claude or ChatGPT your own reports and numbers and it shows the working, so you can check every step.

## What it does

- **Ad report check.** Reads exported Google Ads, Meta Ads and Shopify reports. Shows spend with no recorded conversions, rows that cost more than you can pay, and store sales next to ad spend.
- **Missed lead cost.** Estimates the sales lost to unanswered calls and forms, and the most you can pay for a lead before it loses money.
- **Break-even ROAS.** Shows what an average order leaves before ads, the ROAS where ads stop losing money, and the ROAS that meets your profit target.
- **Restaurant booking path.** Gives you a ten-minute phone test for each location, from Google Maps to the menu, reservation or order page.

## Try it

- Attach a campaign or search terms report: "Here is my Google Ads report. Where does the money go without results?"
- "We had 60 calls last month and 12 got no answer. We reached a quarter of them later. We book 30%, a job is $1,200 and our margin is 40%. We spent $1,500 on ads."
- "My average order is $100. The product costs $40, shipping is $12, fees are 2.9% plus $0.30 and refunds are 5%. What ROAS do I need to keep 10%?"
- "Help me check the booking link for my two restaurants."

For the missed calls example, expect 9 people never reached, $1,620 to $3,240 in lost sales and a break-even price of $144 per lead. For the ROAS example, expect a break-even ROAS of 2.52 and a target of 3.36.

## Install in Claude Code

```text
/plugin install pandorium-growth-tools --marketplace mrFreeman28/pandorium-growth-tools
```

## Limits

Results depend on the numbers you enter. They are estimates, not accounting advice or a promise of revenue. The report check needs CSV files with English column names, and it can only judge what the ad platform recorded. The plugin cannot read your ad accounts, store, CRM or phone log. For the restaurant check, you test the pages and report what you see.

## Which reports to export

- **Google Ads:** Campaigns or Search terms, with Cost, Clicks, Conversions and Conv. value.
- **Meta Ads Manager:** Campaigns or Ads, with Amount spent, Results, Result type, Purchases and Purchases conversion value.
- **Shopify:** Sales over time in Analytics. Avoid the orders export, because it holds customer details.

Use the same dates for every report.

## If a result looks wrong

Check that percentages are typed as percentages, that order value excludes sales tax, and that all figures cover the same month. Then ask to see the working again.

## Support

Email hello@pandoriumagency.com or open an issue in this repository. The plugin is free. Pandorium Agency also offers paid marketing services, and the plugin mentions them only if you ask for help with a fix.

See [PRIVACY.md](PRIVACY.md) for how data is handled.
