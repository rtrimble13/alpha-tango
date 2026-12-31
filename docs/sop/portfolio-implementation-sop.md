# Portfolio implementation SOP

| | |
|---|---|
| **Status** | Approved |
| **Version** | 1.1 |
| **Effective date** | 2026-12-31 |
| **Owner** | Portfolio manager |
| **Approved by** | Version 1.0: COO, on 2026-12-28, and CCO, on 2026-12-29, both as version 0.3. Version 1.1, which changes steps and a record only: COO, on the pull request that made it. |
| **Next review** | By 2027-12-29 |
| **Runs when** | A new allocation takes effect; a holding has drifted too far; money comes in or goes out; a loss is worth taking; an error or a breach has to be put right |

## 1. Summary

Implementation is the buying and selling that turns your approved allocation into the investments you own. The firm trades for a reason you can check, at a tax cost you have seen, and it keeps a record of every order.

**What you provide:** word of any money going in or out, your tax rates, and the accounts you hold elsewhere, because a purchase there can undo a tax saving here.

**What you receive:**

- a written plan before any trade that costs you tax above the limit you set, with the choices side by side;
- a note after the trades, with what was bought and sold, and the estimated tax;
- a promise about mistakes: if the firm makes one, you do not bear the loss.

The firm does not trade on a schedule or because of the news. It trades when your portfolio has moved away from its target, when your cash needs change, or when a trade saves you tax. Many months need no trades at all.

## 2. Concept

### Tax decides how, not whether

An allocation says how much to hold of each kind of investment. It does not say which shares to sell, or in which account. Those choices do not change your risk, but they can change your tax bill a great deal.

The firm uses the cheapest way first:

1. **Money already moving.** Deposits, withdrawals and income are steered toward the target.
2. **Accounts where a sale is not taxed**, such as an individual retirement account (IRA).
3. **Shares worth less than you paid.** Selling them produces a loss, which can reduce tax elsewhere.
4. **Shares held for more than a year.** Their gains are taxed at a lower rate.
5. **Shares held for a year or less.** These are sold last. Often it is better to wait.

### An example

This is the invented household from the [asset allocation SOP](asset-allocation-sop.md#an-example), with 960 thousand invested. They have a joint account, where gains are taxed, and an IRA, where they are not. They chose the mix with 45% in stocks: 25% US, 15% other developed and 5% emerging. They hold 65% in stocks today, all of it in one US fund, and most of that fund is a large gain.

The firm would show them these plans. Prices are those of 21 December 2026.

| Plan | Stocks in total | US stocks, target 25% | Kinds of investment outside their limits | Estimated tax |
|---|---:|---:|---:|---:|
| Do nothing | 65% | 65% | 5 of 6 | 0 |
| Trade only where there is no tax | 45% | 39% | 3 of 6 | 0 |
| Also sell the shares with the smallest gain | 46% | 36% | 3 of 6 | 740 |
| Go all the way | 45% | 25% | None | 13,835 |
| Go all the way, and take a loss in the bond fund | 45% | 25% | None | 7,835 |

Two things stand out:

- **Most of the risk goes at no cost.** Trading inside the IRA brings stocks from 65% to 45%, with no tax. What is left is too much in US stocks and too little in foreign ones.
- **The rest has a price, and there is more than one way to pay it.** The joint account also holds a bond fund worth 30,000 less than they paid. Selling it, and buying a different bond fund the same day, keeps the same mix and cuts the tax by 6,000.

They might finish now, or spread the rest over two or three tax years. That is their decision, with the figures in front of them.

### The wash-sale rule

A loss does not count if you buy the same investment, or one that is nearly identical, within 30 days before or after the sale. This is the **wash-sale rule**. It looks at all of your accounts, and at your spouse's.

In the example, suppose the IRA bought 400 shares of the same bond fund the next day. A quarter of the loss, 7,500, would be gone for good. A dividend that is reinvested automatically can do the same thing on a smaller scale. This is why the firm asks about accounts it does not manage.

### Placing the orders

The firm does not hold your money or your investments. An independent **custodian** does. The firm sends its orders to the custodian, which carries them out and reports the price. Most trades are final, or **settled**, one business day later.

The firm must seek the best result for you, taking price, cost and reliability together. Your custodian usually carries out your trades, so the firm checks the prices it gets, and reviews the custodian every year.

### When something goes wrong

A **trade error** is a trade that should not have happened, or that did not happen as it should have: the wrong fund, the wrong number of shares, the wrong account, or an approved trade that was missed. Every firm makes them. What matters is how soon they are found, and who pays.

The firm looks for them the next trading day, by comparing what was done with what was approved. It puts the error right, pays for any loss, and lets you keep any gain.

### Where it fits

Implementation is the fifth link in the [chain of advice](README.md#how-the-processes-fit-together). It takes the target from the investment policy statement (IPS), and the decision to act from the asset allocation process. It gives back a portfolio and a record that reports can be built on.

### What it does not do

- It does not change your target. Only a new IPS does.
- It does not choose which funds or securities the firm approves. It buys the ones your IPS names.
- It does not prepare your tax return. The tax figures are estimates for making decisions. Your tax preparer and the custodian's tax form have the final word.
- It does not promise the price shown in a plan. Prices move before an order is filled.

## 3. Policy

**When and why the firm trades**

| # | Policy | Basis |
|---|---|---|
| P1 | The firm must trade only for a client with an approved IPS and a signed advisory agreement, in accounts that agreement covers, except under IPS SOP X1. If the agreement does not give the firm discretion, the client must approve each order before it is placed. | [IPS SOP](investment-policy-statement-sop.md#3-policy), P1; firm policy |
| P2 | Every trade must follow a written, dated trade plan that states its reason. The reasons are: a new target, drift, a deposit or withdrawal, a tax loss, a breach, a trade error, or the client's instruction. News or a market view is not a reason. | CFA Institute Standard V(A) (reasonable basis); firm policy |
| P3 | The firm must buy only investments the IPS names or permits, must follow every restriction, and must not borrow to buy. A plan must stay inside every range, limit and guideline in the IPS. If the portfolio is already outside one, the plan must not move it further out. | IPS SOP, P10 to P12 and P22 |

**Tax**

| # | Policy | Basis |
|---|---|---|
| P4 | A plan must use money coming in or going out first, then sales in accounts that owe no tax on them, then losses, then long-term gains, and short-term gains last. A plan may depart from this order for a written reason. A gain that becomes long-term within 30 days must not be taken early unless waiting would leave the portfolio outside a tactical range. | [Asset allocation SOP](asset-allocation-sop.md#3-policy), P19; firm policy |
| P5 | A plan that realizes a net gain must compare at least three choices on the same prices: no trades, the trades that cost no tax, and the trades that reach the target. For each it must show the estimated tax, stocks in total, and every class that stays outside its corridor. | SEC Release IA-5248, section II.B (advice in the client's best interest); firm policy |
| P6 | The client must agree in writing before the firm trades, if the plan's estimated tax, added to that of the firm's other trades for them this calendar year, is above the yearly tax limit in their IPS. If the IPS sets no limit, any plan with an estimated tax above zero needs their agreement. The first move to a new target always needs it, on both the tax and the pace. | IPS SOP, step D3; firm policy |
| P7 | A plan must leave enough cash for the estimated tax, or record that the client will pay it from elsewhere. | Firm policy |
| P8 | Before a loss is taken, every purchase of the same or a nearly identical investment, 30 days before and after, must be checked in every account of the client and their spouse, IRAs included. The client must be asked about accounts the firm does not manage. Automatic reinvestment must be off for that investment until the 30 days have passed. | Internal Revenue Code section 1091(a); [portable ADR 0037](https://github.com/rtrimble13/portable/blob/main/docs/adr/0037-wash-sales.md); firm policy |
| P9 | Losses in taxable accounts must be reviewed with every plan, and once each November. A loss should be taken when it would save an estimated 500 dollars or more. The replacement must keep the client in the same asset class, and must track a different index. | Firm policy |

**Review and placing orders**

| # | Policy | Basis |
|---|---|---|
| P10 | Every plan must be tested on a copy of the book of record, and checked against the IPS, before it is reviewed. | IPS SOP, P16; firm policy |
| P11 | Every plan must be reviewed before any order is placed, by someone who did not prepare it. If the firm has no such person, the preparer must review it on a later trading day ([independent review](sop-guidelines.md#independent-review)). X1 covers a trade that cannot wait. | Firm policy |
| P12 | A plan lapses five trading days after the date of its prices. On the day of trading its orders must be tested again on the latest closing prices. A purchase may be made smaller if the cash falls short. If the estimated tax rises by more than 10% or 500 dollars, whichever is larger, or a class now ends outside its corridor when the plan had it inside, the plan must be reviewed again. | Firm policy |
| P13 | Every order, and every change, cancellation or client instruction, must have a record that shows its terms, who recommended it, who placed it, the account, the date, the broker, and whether the firm used its discretion. | Advisers Act Rule 204-2(a)(3) |
| P14 | The firm must seek the best execution for its clients. Orders for exchange-traded funds and stocks should be placed between 30 minutes after the market opens and 30 minutes before it closes. An order above 50,000 dollars should have a price limit. At least every 12 months, the firm must review in writing whether the custodian still gives clients the best result overall. | IA-5248, section II.B.2 (which says "periodically and systematically"); firm policy on times, sizes and frequency |
| P15 | The firm must not buy from or sell to a client for its own account, or arrange a trade between two clients. | Advisers Act section 206(3) allows some of these with written disclosure and the client's consent. Firm policy is not to do them. |
| P16 | When several clients need the same trade for the same reason, their orders must be placed on the same day. If they are combined, every client must receive the same average price and an equal share of any cost. If only part is filled, it must be divided in proportion to the size of each client's order. The division must be written down before the order is placed. | [Standard III(B)](https://www.cfainstitute.org/standards/professionals/code-ethics-standards/standards-of-practice-iii-b) (fair dealing); Advisers Act Rule 206(4)-7 and its adopting release, IA-2204 |
| P17 | Nobody at the firm may trade a security for themselves or their family on a day when a client order in it is planned or open, until the client orders are done. | [Standard VI(B)](https://www.cfainstitute.org/standards/professionals/code-ethics-standards/standards-of-practice-vi-b) (priority of transactions); Advisers Act Rule 204A-1 (code of ethics); firm policy |

**Afterwards**

| # | Policy | Basis |
|---|---|---|
| P18 | By the end of the next trading day, every fill must be in the book of record, compared with the plan, and matched to the custodian's record. Once the trades have settled, the portfolio must be checked against the IPS. | IPS SOP, P16; firm policy |
| P19 | A trade error must be corrected by the end of the next trading day after it is found. The firm must pay any loss, tax and cost it caused, and the client keeps any gain. The firm must not make up a client's loss with another client's gain, with future commissions, or by asking the client to waive it. | IPS SOP, P17; IA-5248 (duty of loyalty); firm policy |
| P20 | The client must be told in writing of every trade error in their account that caused them a loss, a tax or a trade they had not agreed to, within five trading days, with what happened and what was paid. | IA-5248 (duty of loyalty, with full and fair disclosure); firm policy |

## 4. Process at a glance

```mermaid
flowchart LR
    T["A reason to trade<br/>new target, drift, cash,<br/>loss, breach, instruction"] --> A["A. Prepare<br/>up-to-date book,<br/>authority, restrictions"]
    A --> B["B. Plan<br/>cash first, tax choices,<br/>losses, test on a copy"]
    B --> C["C. Approve<br/>later-day review,<br/>client agrees the tax"]
    C --> D["D. Trade<br/>new prices, order list,<br/>orders to the custodian"]
    D --> E["E. Settle and record<br/>fills against plan,<br/>custodian, IPS check"]
    E -->|"inside the corridors"| R["Drift line closed<br/>note to the client"]
    E -->|"does not match"| F["F. Correct an error<br/>firm pays any loss"]
    F --> E
    E --> G["G. Look back<br/>prices, losses,<br/>custodian (yearly)"]
```

### Roles

| Role | Responsible for |
|---|---|
| Portfolio manager | The reason, the plan and its choices. Accountable for the process. |
| Operator | The book of record, the tests, the order list, placing the orders, the fills and the records. May use an agent, except to place an order. |
| Reviewer | The independent check of each plan |
| Adviser | Money in and out, outside accounts, the client's agreement, and any news of an error |
| Client | Agrees the tax and the pace; approves each order if the firm has no discretion |
| COO | The yearly review of the custodian, and the quarterly measures |
| CCO | The exception log, trade errors, and waivers |

### Preconditions

- The client's IPS is approved, and its target is in force in the book of record.
- The advisory agreement is signed and says whether the firm has discretion.
- Every holding has a class, and every taxable account has the client's tax rates.
- There is a written reason to trade from the list in P2.

### Inputs

| Input | Form and home | Comes from |
|---|---|---|
| The decision to bring a portfolio back, or a new target | Drift sheet, or the approved IPS | [Asset allocation SOP](asset-allocation-sop.md), step D2; [IPS SOP](investment-policy-statement-sop.md), step D3 |
| Approved funds, limits, restrictions, tax limit; for each account, who trades in it, the funds it offers and its trading rules | `ips.toml` | IPS SOP |
| Holdings, tax lots, cash and tax rates | The client's `.port` file | Book of record |
| Cash expected in or out, with dates | A note in the client folder | Adviser; [financial plan SOP](financial-plan-sop.md) |
| Accounts held elsewhere, and what they buy | A note in the client folder | Client |
| Latest closing prices | fafnir | The nightly load |
| Holdings, cash and fills as the custodian has them | A downloaded file | Custodian |

### Outputs

| Output | Form and home | Goes to |
|---|---|---|
| Trade plan, with its choices, test, review and agreement | `trades/<date>/` in the client folder | The orders |
| Order list and its sheet, with the comparison of the fills | `orders.json` and `orders.csv` in `trades/<date>/` | Book of record; books and records |
| Instructions to the client, for accounts the firm only advises on, and what shows they were done | `client-instructions.md` and `client-done/` in `trades/<date>/` | Client; book of record |
| Updated and reconciled book of record | The client's `.port` file | Reports; the next drift check |
| Closed line, or a wait with its reason and end date | Drift sheet | Asset allocation SOP, step D3 |
| Note to the client | Client folder | Client |
| Trade error record, if any | `trades/errors/<date>/` in the firm's private files | CCO; exception log |

### Postconditions

- Every order is filled, cancelled or replaced, and has its record.
- The book of record and the custodian agree on every holding and on cash.
- Every class and stocks in total are inside their corridors, or the plan says which are not, why, and until when.
- Every error found is corrected and paid for.

## 5. Procedure

### A. Prepare

#### A1. Open the trade plan

Start a folder for the date. Write the client, the reason, and what has to be true when the trades are done.

- **Who:** Portfolio manager
- **With:** The drift sheet, the new IPS, or the adviser's note
- **Check:** The reason is one that P2 allows, and is dated.
- **If not:** Do not trade.
- **Meets:** P2

#### A2. Bring the book of record up to date [Critical]

A plan built on an old record sells shares the client no longer has.

- **Who:** Operator
- **With:** The custodian's file; `pt import broker`, then `pt reconcile` and `pt validate`
- **Check:** `pt reconcile` shows no difference with the custodian at the last close. There are no open orders.
- **If not:** X2
- **Meets:** P18

#### A3. Confirm what the firm may do

Read the advisory agreement and the IPS. Ask the adviser about money in or out in the next 90 days, about accounts the firm does not manage, and about any new restriction. For each account in which the client makes the trades, such as a workplace plan, read its funds and trading rules in the IPS, and ask whether they have changed. If the client has asked for a trade the firm advises against, X7.

- **Who:** Operator, with the adviser
- **Check:** The plan names the accounts it covers, whether the firm has discretion, and who makes the trades in each. It lists the restrictions, the approved funds, the yearly tax limit and the tax used so far this year. The client's last answer about outside accounts is less than 12 months old, or 30 days if a loss will be taken.
- **If not:** Stop until the missing fact is known.
- **Meets:** P1, P3, P6, P8

### B. Plan

#### B1. Use the cash first

Work out the trades that need no taxable sale: invest a deposit in the classes furthest below target, or raise a withdrawal from those furthest above.

- **Who:** Operator
- **With:** The `portfolio-optimization` skill, Task 2: `po rebalance` with `--no-sales` or `--raise`
- **Check:** If this alone brings every class inside its corridor, go to B4.
- **If not:** Go to B2.
- **Meets:** P4

#### B2. Compare the choices

Run several plans on the same prices, from one that pays almost no tax to one that reaches the target. The setting that matters is the tax the client would pay to move one dollar closer to the target. The client's IPS states one, and the plan at that setting comes first. Add others as comparisons, starting with 0.02, 0.05, 0.10 and 0.20, so that the client can see what paying less or more tax would do. Allow only the funds the IPS names, and in each workplace plan only the funds that plan offers. Leave out trades smaller than about 0.2% of the portfolio.

If a plan has a tax cost, run it again with that amount and a tenth more raised in cash, unless the client will pay it from elsewhere.

- **Who:** Operator, with the portfolio manager
- **With:** The same skill: `po rebalance --to policy`, one run at the IPS's `--tax-per-dollar-moved`, and one marked `comparison` for each other value, with `--min-trade` and `--raise`. The funds come from the IPS. A cash fund is bought by hand.
- **Check:** `trade_orders.py choices` gives the table in P5, with stocks in total, and withholds no run the plan relies on. Where two settings give the same tax, one is dropped.
- **If not:** X3
- **Meets:** P3, P4, P5, P7

#### B3. Look for losses, and for wash sales [Critical]

The runs in B2 do not sell a class that is already inside its corridor, so they pass over losses there. List every lot with a loss in the taxable accounts. For each one worth taking, name the replacement fund. Then look 30 days back in every account, and ask what is due to be bought in the next 30.

Workplace plans buy without anyone deciding to: each contribution from pay, and each dividend reinvested. Often neither can be switched off. If a plan holds the fund to be sold, or buys it with new money, first move both the holding and the new money there to a fund in the same class that tracks a different index. Count the 30 days from the plan's last purchase.

- **Who:** Operator, reviewed by the portfolio manager
- **With:** `pt lot candidates --losses`; `pt tax wash-candidates`; the note on outside accounts
- **Check:** Each loss is marked "take" or "leave", with the reason. A replacement tracks a different index, and is approved in the IPS. No account buys the sold fund within the 30 days, and its reinvestment is off.
- **If not:** Leave the loss alone until the date on which every row is true, and write that date on the plan.
- **Meets:** P8, P9

#### B4. Test the plan on a copy [Critical]

Write the order list from the chosen run. The skill then enters it in a copy of the `.port` file, at the plan's prices. Check the copy against the IPS. If a loss from step B3 was added, enter that sale and its replacement on the copy by hand.

- **Who:** Operator
- **With:** `trade_orders.py orders`, then `rehearse`; the `investment-policy` skill, Task 3: `ips_tool.py collect`, then `check`
- **Check:** The rehearsal has nothing to resolve: no borrowed cash, no wash sale, and the plan's estimated tax. The check reports no class outside its range, nothing excluded and nothing over a limit, except what the plan says will remain. No new single security is more than 5% of the portfolio.
- **If not:** Return to B2. The real file has not been touched.
- **Meets:** P3, P7, P8, P10

#### B5. Choose, and write the plan

Choose one plan, or a series of them with dates if the move is spread over tax years. Give the reason. List each trade with its account, side, symbol, number of shares and tax lots.

- **Who:** Portfolio manager
- **Check:** The plan has the choices, the one chosen and why, the estimated tax, what stays outside its corridor and until when, and the date of its prices.
- **If not:** Finish it before review.
- **Meets:** P2, P5

### C. Approve

#### C1. Review the plan [Critical]

- **Who:** Reviewer
- **Check:** The review is dated on a later trading day than the plan, unless someone else prepared it. It confirms the reason, the accounts, the side and size of each trade, the restrictions, the tax lots, the wash-sale check and the test on the copy. It asks whether doing less would serve the client as well.
- **If not:** Return to stage B. If the trade cannot wait, X1.
- **Meets:** P11

#### C2. Get the client's agreement

Show the client the table of choices in plain words. Say that the tax is an estimate, and that prices will move. If the firm has no discretion, ask for approval of each order as well.

- **Who:** Adviser
- **Check:** If P6 or P1 asks for it, or the plan chosen is a comparison and not the one at the IPS's setting, the client's written agreement is filed, with its date and the plan it covers. If not, the plan says why none was needed.
- **If not:** Do not trade. If a class stays outside its corridor, record the wait and its end date on the drift sheet.
- **Meets:** P1, P3, P6

### D. Trade

#### D1. Test the orders again on the latest prices

Before the market opens, rehearse the approved order list again at the last closing prices. Do not ask the optimizer for a new plan. In two tests, one day's ordinary price moves made it drop a small trade or add one that nobody had reviewed.

- **Who:** Operator
- **With:** `trade_orders.py rehearse`, with `--as-of` the last close
- **Check:** The plan is no more than five trading days old, and the rehearsal has nothing to resolve. If cash falls short, the last purchase is made smaller by the number of shares it names, and the sheet says so.
- **If not:** Return to C1. After a sharp market move, X5.
- **Meets:** P12, P13

#### D2. Divide a combined order before it is placed

If several clients share an order, list each client and their number of shares.

- **Who:** Operator
- **Check:** The list is dated before the order, and adds up to it. Every client with the same reason to trade is on it, or the reason for leaving them out is.
- **If not:** Place the orders separately on the same day, in an order drawn by lot.
- **Meets:** P16

#### D3. Place the orders [Critical]

Place the sales first, then the purchases they pay for. A person places every order. Read the account, side, symbol and number back from the screen before sending. Choose the tax lots in the custodian's system. If it does not let you, instruct it in writing the same day, before the trade settles.

If the client makes the trades in an account, they get an instruction and not an order. Write `client-instructions.md`: one page in plain words, for each account what to move from which fund to which, in percent or dollars as the plan's website asks for it, where new contributions go, what not to buy and until when, the last day to do it, and what to send back. Give the plan's own trading rules where they matter. The firm never signs in for the client.

- **Who:** Operator
- **With:** The custodian's website; the order sheet, `orders.csv`; for the client's own trades, `client-instructions.md`
- **Check:** Each line of the order list has its time, order number, type, limit and who placed it. Each order shows the right lots. Nobody at the firm has an open personal order in the same security. Each instruction to the client has the date it was given.
- **If not:** Cancel the order at once, and record the cancellation. If it was already filled, go to F1.
- **Meets:** P3, P13, P14, P15, P17

#### D4. Follow up the open orders

- **Who:** Operator
- **Check:** At the close, each order is filled, part-filled or cancelled, and the list says which. For each instruction to the client, the plan's confirmation page or statement is in `client-done/` by the last day given, or the adviser has called them. A purchase was not placed for more than its sales raised. A combined order was divided as D2 says.
- **If not:** X6. A part-done move is written on the plan.
- **Meets:** P3, P13, P16

### E. Settle and record

By the end of the next trading day.

#### E1. Record the fills

- **Who:** Operator
- **With:** `pt import broker --incremental`, or `pt sell` and `pt buy` with `--lots`; then `pt trade check`
- **Check:** Each fill is in the book of record once, with its price, cost and lots. What the client did is entered from the plan's own page, never from the instruction. `pt trade check` finds every price inside the day's range.
- **If not:** Correct the entry with `pt trade correct` and a reason. If the custodian's own price looks wrong, call them the same day.
- **Meets:** P18

#### E2. Compare the fills with the plan [Critical]

Set each fill beside its line on the order list and in the approved plan: account, side, symbol, shares, lots and price.

- **Who:** Operator, who did not place the order if the firm has another person
- **With:** `trade_orders.py compare`, with `--sheet`
- **Check:** Every order has a fill or a reason, and every fill has an order. Every order's record is complete. Every line the comparison lists is explained.
- **If not:** F1
- **Meets:** P18

#### E3. Reconcile with the custodian

- **Who:** Operator
- **With:** `pt reconcile`, against the custodian's file after settlement; `pt validate`
- **Check:** There is no difference in any holding or in cash. The lots the custodian sold are the lots in the book of record.
- **If not:** X2. If the custodian sold the wrong lots, ask it to correct them before the settlement date ends.
- **Meets:** P18

#### E4. Check the result against the IPS

- **Who:** Operator, reviewed by the portfolio manager
- **With:** `pt allocation drift`; the `investment-policy` skill, Task 3
- **Check:** Every class and stocks in total are where the plan said. The line on the drift sheet is closed with its date.
- **If not:** A breach the firm caused is a trade error. Go to F1.
- **Meets:** P3, P18

#### E5. Tell the client, and set the reminders

Send a short note: what was traded and why, the estimated tax, what is left to do and when. If a loss was taken, add the date the 30 days end, and what not to buy until then, in any account.

- **Who:** Adviser, with the operator
- **Check:** The note is filed within five trading days of the trades. The calendar has the end of each 30-day period, any waiting date, and the next part of a move in stages.
- **If not:** Send it now. If a purchase has already spoiled a loss, X8.
- **Meets:** P6, P8

### F. Correct an error

#### F1. Stop, and tell the CCO

Do not trade the account again until the error is understood. Do not call an error a client's instruction, or a gain a decision.

- **Who:** Whoever finds it
- **Check:** On the day it was found, the exception log has the client's file label, what was approved, what happened, when, and how it was found.
- **If not:** Do it now. A late entry is itself an exception.
- **Meets:** P19

#### F2. Put the client where they should be [Critical]

Ask the custodian first whether it can cancel or correct the trade as if it had not happened. If it cannot, trade to the approved position.

- **Who:** Portfolio manager
- **Check:** By the end of the next trading day after it was found, the client holds what the plan says. The book of record shows the error and its correction. Nothing is erased.
- **If not:** X4
- **Meets:** P19

#### F3. Work out the cost, and pay it

Compare what the client has with what they would have had. Include trading costs, any tax the error caused, and any loss disallowed as a wash sale.

- **Who:** Operator, reviewed by the CCO
- **Check:** The sum is in the error record. If the client lost, the firm has paid it to their account within 10 trading days. If they gained, they keep it.
- **If not:** The CCO decides, in writing, and the client is told.
- **Meets:** P19

#### F4. Tell the client, and fix the cause

- **Who:** Adviser tells the client; COO decides the fix
- **Check:** If P20 applies, the letter is filed within five trading days of the error being found. The error record names the cause, and the step that will change or the reason none will.
- **If not:** The CCO records why it is late.
- **Meets:** P20

### G. Look back

#### G1. Review the trades each quarter

- **Who:** COO
- **With:** The order sheets, `pt trade check` and the exception log
- **Check:** A dated note gives the measures in section 7. For a sample of ten fills, or all if there are fewer, it compares each price with that day's range and its closing price.
- **If not:** Do it before the next trade plan is approved.
- **Meets:** P13, P14

#### G2. Review losses each November

- **Who:** Portfolio manager
- **With:** `pt lot candidates --losses`, for each client with a taxable account
- **Check:** By 30 November, each client has a line: the losses that would save 500 dollars or more, and what was decided.
- **If not:** Do it by 15 December, and record the late date.
- **Meets:** P9

#### G3. Review the custodian each year [Critical]

Ask whether clients still get the best result overall: prices, commissions and other charges, interest on cash, errors and how they were put right, service, financial strength, and anything the firm itself receives from the custodian. Compare it with at least one other.

- **Who:** COO, with the CCO's review on a later day
- **Check:** A dated note within 12 months of the last one gives the findings, the comparison and the decision. Any benefit to the firm is disclosed in its Form ADV.
- **If not:** Record it in the exception log, with a new date within 30 days.
- **Meets:** P14

## 6. Exceptions

| # | What happened | Do now | Who decides | Recorded in |
|---|---|---|---|---|
| X1 | A trade cannot wait for a later-day review: a withdrawal due, a breach or an error with a deadline, or a client's instruction to sell | Write why it cannot wait. Do every step of stage B and the review checks the same day, at least one hour after the plan is finished. Review it again the next trading day. | Portfolio manager, with an entry for the CCO | Trade plan; exception log |
| X2 | The book of record and the custodian differ | Do not plan or trade. Find the cause: a missing trade, a dividend, a split, a lot. If it is not solved in two trading days, call the custodian. | Operator, then portfolio manager | Trade folder |
| X3 | The optimizer refuses a plan, or its answer is worse than not trading | Read the reason it gives. A missing price, class or tax rate is fixed at its source. If limits conflict, decide which plan is still possible, and never loosen the IPS. Trades worked out by hand need the same test and review. | Portfolio manager | Trade plan |
| X4 | An error cannot be put right by the end of the next trading day | Agree a date with the custodian, and hold the client harmless until then. | CCO | Error record; exception log |
| X5 | The market falls or rises sharply between the plan and the orders | Do D1 again. If the plan still passes P12, trade. If not, return to C1. Do not wait for a better price. | Portfolio manager | Trade plan |
| X6 | A price limit is not reached, or the market is closed or halted | Leave the order for the day only. Work the plan out again the next day. | Operator | Order list |
| X7 | A client asks for a trade the firm advises against | Explain why, in writing. If they still want it and the IPS allows it, place it and mark it as their instruction. If the IPS does not allow it, IPS SOP stage F comes first. The firm still carries out an instruction to sell. | Client, on the adviser's advice | Order list; client folder |
| X8 | A wash sale is found afterwards | Work out what was lost and whether for good. If the firm caused it, it is a trade error. If a purchase elsewhere did, tell the client and their tax preparer. | Portfolio manager | Trade folder; error record |

## 7. Records

Client records are kept in the client folder, and the rest in the firm's private files. Rule 204-2(e)(1) requires most of these for five years from the end of the fiscal year of the last entry. Until `books-and-records-sop.md` sets the firm's period, none is destroyed.

| Record | Shows | Home | Kept by |
|---|---|---|---|
| Trade plan: reason, choices, test, review | Why the firm traded, and that it was checked first | `trades/<date>/` | Portfolio manager |
| Client's agreement or instruction | They knew the tax and the pace | `trades/<date>/` | Adviser |
| Order list, with changes, cancellations and fills | Every item of Rule 204-2(a)(3) | `orders.json` and `orders.csv`, in `trades/<date>/` | Operator |
| Instructions to the client, and the page that shows each was done | What the firm advised where it cannot trade, and what happened | `client-instructions.md` and `client-done/`, in `trades/<date>/` | Adviser |
| Division of a combined order | Clients were treated fairly, by a rule set before the result was known | `trades/combined/<date>/` in the private files | Operator |
| Reconciliation and IPS check after the trades | The book of record is right, and the portfolio is within policy | `trades/<date>/` | Operator |
| Trade error record | What happened, what the client was paid, and what changed | `trades/errors/<date>/` | CCO |
| Yearly review of the custodian | The firm looked for the best result | `trades/execution/<year>/` | COO |

**Measures.** The COO reviews these each quarter, with the exception log:

- Orders without a reviewed plan dated before them. The target is none.
- Trade errors, how many days each took to find and to correct, and what the firm paid. The target is found and corrected within two trading days.
- Losses disallowed because of a wash sale. The target is none.

## 8. Skills and tools

Checked on 2026-12-28 with portable 0.37.0, `portfolio-optimization` 0.4.0 and `investment-policy` 0.9.0, on fafnir's prices.

- **The example in section 2:** the plans came from `po rebalance` at 0.02, 0.05 and 0.15 of tax per dollar moved, with trades under 2,000 dollars left out. At 0.10 the tax was the same as at 0.05, and at 0.20 the same as at 0.15. All five runs passed the skill's checks. The invented tax rates are 15% long-term, 24% short-term and 5% state.
- **The loss, and the purchase that would spoil it:** entered on copies with `pt`, which estimated the 6,000 saved and reported 7,500 of the loss as lost for good.
- **Step B1:** `--no-sales` and `--raise` were both run.
- **Steps B2, B4, D1 and E2 with `trade_orders.py`:** a plan that raised cash for its tax went to an order list, a rehearsal at its own prices and one at the next day's. A purchase of the wrong size, two missing ones and the wrong tax lots were each reported. The real file did not change.
- **Step B4:** on the repository's invented test household, a planned purchase of an excluded stock was entered on a copy. The check reported the exclusion, and two classes outside their ranges.
- **Steps E1 to E4:** the fills were entered, one of them first in the wrong account and then corrected. The book of record matched an invented custodian's file. `pt trade check` flagged four fills whose invented prices were outside the day's range. Afterwards every class was inside its corridor.
- **Not tried:** a real custodian's file, a combined order, and stage F beyond correcting the entry.

| Steps | Skill or tool | Fit | Gap, and what the operator does today | Issue |
|---|---|---|---|---|
| A2, E1, E3 | `pt import broker`, `pt reconcile`, `pt trade check` | Partial | The import reads one custodian's files so far. For another, enter the fills by hand. A purchase in the wrong account gives only a warning. | [portable#30](https://github.com/rtrimble13/portable/issues/30) |
| B1, B2 | `portfolio-optimization`, Task 2; `po rebalance` | Aligned | The tax is not set aside in cash unless `--raise` asks for it. The skill says when it falls short. | None needed |
| B3, G2 | `pt lot candidates`; `pt tax wash-candidates` | Partial | `po` takes no loss from a class inside its corridor, and nothing joins the two. Add the sale and its replacement to the plan by hand, one client at a time. | [alpha-tango#66](https://github.com/rtrimble13/alpha-tango/issues/66) |
| B4, D1, E2 | `portfolio-optimization`, Phase 8; `investment-policy`, Task 3 | Partial | The IPS check does not know the 5% limit when buying, and stops with an error if a holding has no price. Check the 5% by eye, and give every holding a price. | [alpha-tango#68](https://github.com/rtrimble13/alpha-tango/issues/68) |
| D2 | None | Manual | Each client's file is separate. Divide a combined order on a sheet. The firm places separate orders until this is built. | [alpha-tango#67](https://github.com/rtrimble13/alpha-tango/issues/67) |
| D3 | None | Manual | No tool places orders. A person does, at the custodian. The operator writes the instructions to the client by hand, from the order list. | None needed |
| E4 | `pt allocation drift`; `investment-policy`, Task 3 | Aligned | | None needed |
| G1, G3 | `pt trade check` | Partial | It shows whether a price was possible, not whether it was good. Compare with the closing price by hand. | [portable#35](https://github.com/rtrimble13/portable/issues/35) |
| A1, A3, B5, C1, C2, D4, E5, F1 to F4 | None | Manual | People do these. `pt trade correct` keeps both the error and its correction. | None needed |

## 9. References

- **Regulation:**
  - [Advisers Act Rule 204-2](https://www.govinfo.gov/content/pkg/CFR-2025-title17-vol5/xml/CFR-2025-title17-vol5-sec275-204-2.xml), paragraph (a)(3): the record of each order and instruction; paragraph (e)(1): how long it is kept
  - [SEC Release IA-5248](https://www.sec.gov/files/rules/interp/2019/ia-5248.pdf), section II.B.2: the duty to seek best execution, which looks at more than the lowest commission, and to review it "periodically and systematically"
  - Advisers Act Rule 206(4)-7, and its adopting release, [IA-2204](https://www.sec.gov/files/rules/final/ia-2204.htm): a firm's procedures should cover how it seeks best execution and divides combined trades
  - [Advisers Act section 206(3)](https://www.govinfo.gov/content/pkg/USCODE-2023-title15/html/USCODE-2023-title15-chap2D-subchapII-sec80b-6.htm): trades with the firm itself, or between clients
  - Advisers Act Rule 204A-1: the code of ethics and personal trading
  - [Exchange Act Rule 15c6-1](https://www.govinfo.gov/content/pkg/CFR-2025-title17-vol4/xml/CFR-2025-title17-vol4-sec240-15c6-1.xml): most trades settle on the first business day after the trade
  - [Internal Revenue Code section 1091](https://www.govinfo.gov/content/pkg/USCODE-2023-title26/html/USCODE-2023-title26-subtitleA-chap1-subchapO-partVII-sec1091.htm): wash sales. An IRA's purchase counts, under Revenue Ruling 2008-5, as portable ADR 0037 explains.
  - No SEC rule was found that says who bears the loss from a trade error. P19 is the firm's own promise, in keeping with its duty to put the client first.
- **Professional standards:** CFA Institute Standards of Professional Conduct [III(B) Fair Dealing](https://www.cfainstitute.org/standards/professionals/code-ethics-standards/standards-of-practice-iii-b), on combined orders; [VI(B) Priority of Transactions](https://www.cfainstitute.org/standards/professionals/code-ethics-standards/standards-of-practice-vi-b); V(A) Diligence and Reasonable Basis
- **Concepts:** CFA Program, Level III: rebalancing, tax-aware selling and loss harvesting, trade execution and its costs, and trade errors
- **Decisions and methods in the codebases:**
  - alpha-tango: [ADR 0006](../adr/0006-portfolio-optimization-skill.md); the [optimization method](../../skills/portfolio-management/portfolio-optimization/references/03-method-selection.md), section S.8, on tax-aware trades
  - portable: [ADR 0061](https://github.com/rtrimble13/portable/blob/main/docs/adr/0061-po-from-first-principles.md), the optimizer and its tax model; [ADR 0011](https://github.com/rtrimble13/portable/blob/main/docs/adr/0011-tax-estimation-boundary.md), what a tax estimate leaves out; [ADR 0037](https://github.com/rtrimble13/portable/blob/main/docs/adr/0037-wash-sales.md), wash sales; [ADR 0047](https://github.com/rtrimble13/portable/blob/main/docs/adr/0047-lot-level-sale-candidates.md), the tax on each lot; [ADR 0012](https://github.com/rtrimble13/portable/blob/main/docs/adr/0012-broker-import-pipeline.md), importing from a custodian
- **Related SOPs:** [Asset allocation SOP](asset-allocation-sop.md); [investment policy statement SOP](investment-policy-statement-sop.md); `book-of-record-sop.md`, `security-research-sop.md`, `compliance-program-sop.md` and `books-and-records-sop.md`, planned

## 10. Revision history

| Version | Date | Author | Change |
|---|---|---|---|
| 0.1 | 2026-12-28 | Claude, for the owner | First draft |
| 0.2 | 2026-12-28 | Claude, for the owner | Steps B2, B4, D1 and E2 use what `portfolio-optimization` 0.3.0 added: the choices side by side, the order list, the rehearsal and the comparison of fills. On the day of trading the approved orders are tested again on new prices, and no new plan is made (P12, D1), because a new plan can hold trades nobody reviewed. |
| 0.3 | 2026-12-28 | Claude, for the owner | Steps B2 and C2: the plan at the IPS's own tax setting comes first, and the others are marked as comparisons, which `portfolio-optimization` 0.4.0 allows. Choosing one of them needs the client's agreement. A trial run found that the skill refused any other setting, and failed when an IPS named a fund for cash. No policy changes. |
| 1.0 | 2026-12-29 | Claude, for the owner | Approved. No policy, step or record changes from 0.3. |
| 1.1 | 2026-12-31 | Claude, for the owner | From the pilot household, whose two workplace plans the firm only advises on. A3 and B2 use each plan's funds and rules. B3 covers what a plan buys by itself, which can spoil a loss. D3 to E1 use a page of instructions to the client, and the page that shows they were done. No policy changes. |
