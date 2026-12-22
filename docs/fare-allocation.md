# Fare Allocation, Wait-or-Go and Regrouping Fares

## 1. Principles

- Fair: pay according to the extra cost you cause, not an equal split.
- Never more than riding solo.
- Transparent: every passenger can see the calculation.
- Exact: shares add up to the total in whole paise.

## 2. Inputs

| Input | Meaning |
|---|---|
| Solo fare | `base fare + rate per km x solo distance` |
| Trip cost of a set of riders | `base fare + rate per km x shortest route that drops them all` |

Sample configuration: base fare 0 and rate ₹30 per km, so 30 km costs ₹900. These values are configurable.

## 3. Shapley value method

Picture the riders joining the cab one at a time, in every possible order. Each time someone joins, record how much the trip cost increases. A rider's share is the average of that increase across all orders.

For at most 4 riders there are at most 24 orders, which is trivial to compute.

### Steps

1. Compute the trip cost for every subset of riders.
2. Compute each rider's average marginal cost over all orders.
3. Check that no rider's share exceeds their solo fare. If any does, the group is rejected by the matching module.
4. Round to whole paise using the largest remainder method, so shares sum exactly to the total.
5. Save the result and the working in `fare_quotes.breakdown`.

### Examples (30 km route, ₹30 per km)

| Case | Total | Shares |
|---|---|---|
| 3 riders, same drop | ₹900 | ₹300, ₹300, ₹300 |
| 3 riders, one gets down at 12 km | ₹900 | ₹390, ₹390, ₹120 |

The early passenger pays less. The two long-distance passengers share the long stretch.

## 4. Properties to test

- Shares sum exactly to the total.
- No share is negative or above the solo fare.
- Reordering riders does not change anyone's share.
- Riders with identical drops pay identical shares.

## 5. Fare changes and approval

**Golden rule:** a fare may go down or stay the same automatically. A fare that goes **up** needs the passenger's approval and can never exceed their solo fare.

| Event | Fare handling |
|---|---|
| Member cancels before confirmation | Recompute and send updated quotes |
| Member cancels after confirmation, before dispatch | Lower or equal: notify. Higher: `approval_needed` |
| No-show | No-show pays a small fixed fee. Others approve the new fare |
| No response within about 2 minutes | Treated as declined, no penalty, return to matching |

Options for those asked to approve: accept the new fare, wait for a replacement rider, ride solo, or cancel for free.

Each fare change is a new `fare_quotes` row with a higher `version`. Approval is stored as `accepted_quote_version` on the member.

## 6. Wait-or-go recommendation

**Question:** should this passenger go now, or wait for another rider to reduce their share?

### Inputs

- Current group and fare.
- Passenger's maximum wait.
- Value of time (rupees per minute, default ₹5).
- Expected compatible requests per minute, `lambda`, from `arrival_stats`.

### Maths (version 1)

- Chance at least one compatible rider arrives within `t` minutes: `1 - e^(-lambda x t)`. This assumes random, independent arrivals, which is a simplification.
- Expected saving = that chance x the saving one extra rider would bring (found by adding a typical extra rider and recomputing the fare).
- Cost of waiting = `t x value of time`.

**Decision:** Wait if expected saving > cost of waiting and `t` is within the passenger's maximum wait. Otherwise Go.

### Example

`lambda = 0.2` per minute and `t = 6` minutes gives about a 70% chance. An extra rider would save ₹300, so expected saving is about ₹210. Waiting costs 6 x ₹5 = ₹30. Advice: **Wait**.

### Output

Decision, wait minutes, probability, expected saving, and a plain-language reason. Always presented as an estimate. Recalculated every minute and pushed as `advice_updated`.

## 7. Money rules

- Integer paise everywhere.
- No hidden fees in version 1.
- The server computes all fares. The client only displays them.

## 8. Implementation notes (Phase 1)

Code: `backend/app/modules/pricing/` (`shapley.py`, `service.py`), `backend/app/core/money.py` and `backend/app/core/geo.py`. Wait-or-go maths: `backend/app/modules/advisor/`.

- `shapley.py` works on any cost function, so it is tested with simple made-up games. Shares are exact fractions that add up to the total.
- `service.py` builds the cost function from routes: the cost of a set of riders is the base fare plus the rate times the shortest route that drops them all.
- Rounding uses the largest remainder method, so shares add up exactly. When riders have identical drops, one of them may pay one paisa more, because paise cannot be split.
- **A group can be unfair even with Shapley.** If two riders live in different directions, sharing can cost more than two separate cabs, and both would pay more than riding alone. `FareQuote.viable` is `False` in that case and the matching module must reject the group. A test covers this (30 km east plus 29 km north).
- Property tests (Hypothesis) check, for random riders: shares add up exactly, none is negative, rider order does not change shares (to within one paisa), and identical riders pay the same.
- Advisor: the advice picks the wait of 1 to `max_wait` minutes with the best expected benefit, or says go. With a 20% per-minute arrival rate, a limit of 6 minutes and a saving of ₹300, it advises waiting 6 minutes (about 70% chance). With a limit of 30 minutes, it advises 12.
