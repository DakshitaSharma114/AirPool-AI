# Passenger Matching Algorithm

**Goal:** from all waiting passengers, choose groups that maximise total savings while respecting safety, capacity, waiting and detour limits.

## 1. Where it runs

The matching worker, inside the FastAPI app, runs about every 20 seconds and also after relevant events (new request, flight delay, cancellation). It considers only requests with status `pending` and groups with status `forming` or `proposed`. Confirmed or locked groups are never reshuffled by the optimizer.

## 2. Parameters (all configurable)

| Parameter | Starting value |
|---|---|
| Walking time to pickup | 10 min |
| Baggage wait (checked bags) | 20 min |
| Ready-time window | 15 min |
| Cab seats | 4 |
| Boot slots | 4 |
| Max group size | 4 |
| Max detour ratio | 1.3 |
| Worker interval | 20 s |
| Acceptance timeout | 3 min |
| Max requests per batch | about 40 |

## 3. Steps

### Step 0: Ready time

`ready_at = estimated_arrival + walking time + baggage wait (only if checked bags)`

A flight delay changes `estimated_arrival`, so ready times and matches update automatically.

### Step 1: Hard rules for any two passengers

- Same airport.
- Ready times within the window.
- Women-only requests only match groups of women.
- Drop points are reasonably near each other or the main route (PostGIS `ST_DWithin`).

Capacity (seats, bags) is checked for whole groups in Step 2.

### Step 2: Candidate groups

Build a compatibility graph: each passenger is a node, and an edge joins two passengers who pass Step 1. Every set of up to 4 passengers who are all mutually connected is a candidate group, if total seats and bags fit the cab. Every passenger also has a solo candidate, so a valid choice always exists.

### Step 3: Route and detour

For each candidate, try every drop order (at most 24) and keep the shortest route by PostGIS distance. For each member:

`detour ratio = ride length in group / solo ride length`

Reject the candidate if any ratio exceeds the limit.

### Step 4: Fare check and score

Run the fare engine (see fare-allocation.md). Reject the candidate if any member would pay more than the solo fare. Otherwise:

`score = rupees saved vs everyone riding solo - waiting penalty - detour penalty`

Scores are whole rupees so the solver can use integers.

### Step 5: Optimal selection with OR-Tools CP-SAT

- One yes/no variable per candidate group.
- Constraint: every passenger is in exactly one chosen group.
- Objective: maximise the sum of scores.

This is a set partitioning problem. It is small enough to solve in well under a second for about 40 passengers.

### Step 6: Propose

Chosen multi-passenger groups are saved as `proposed`. Members get `group_proposed` and have the acceptance timeout to respond. When all members accept, the group becomes `confirmed`. Members who decline or time out return to matching without penalty.

## 4. Re-matching triggers

New request, flight delay, cancellation, acceptance timeout, and the regular interval.

## 5. Stability rule

To avoid confusing users, groups already `confirmed` are only changed by cancellations (see development-roadmap.md Phase 6 and fare-allocation.md section 5), not by the optimizer.

## 6. Worked example

Asha and Ravi are going to the same area. Meena is dropped earlier on the same road. All three are ready within 10 minutes of each other, have one bag each, and fit the cab. The three-person group passes the hard rules, the detour check and the fare check, and saves money for everyone. In Step 5 it scores higher than three solo rides, so it is chosen.

## 7. Limitations

- Straight-line or simple distance estimates are used instead of live traffic.
- One airport in version 1.
- The score weights are tunable guesses to refine with simulated data.
