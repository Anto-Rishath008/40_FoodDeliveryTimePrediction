# Operations brief · Protect the busiest deliveries

**Start with peak dispatch and kitchen visibility.** On ordinary days 14 in 100 orders arrived more than ten minutes after the estimate. During the simulated festival that rose to 25 in 100, reaching 36 in 100 on May 18. The estimate was short by 4.46 minutes on average during the event. Adding that amount to every quote could overstate easy trips.

Open the [local reviewer](http://127.0.0.1:8040/) and try **Festival evening**. It shows four recent arrivals against 10.7 per 15 minutes earlier in the hour, yet every reported road reading was heavy or gridlocked. Falling order counts alone cannot establish that congestion has cleared. In this example the model estimates 4.79 fewer minutes with one fewer rider assignment. That comparison holds all other inputs fixed. If the history is stale, restore the feed before interpreting demand.

## What drives an estimate?

In a fixed sample of 20,000 confirmation orders, randomly reassigning distance across orders increased error by 4.87 minutes. Doing the same for quoted prep added 2.20 minutes, recent zone conditions 1.39, current rider load 1.32 and vehicle 0.62. Longer routes leave more room for travel time to vary. Pickup waits for both the kitchen and the rider. Busy zones and already occupied riders can make that wait unpredictable. These measures show what the model relies on. Correlated signals can share importance and shuffled inputs can be unrealistic.

## Three tests for the next event

1. **Stage reserve riders by zone.** Compare the most recent 15 minutes of demand with one third of the preceding 45 minutes. Check traffic coverage and gridlock share before moving riders. Start with a staffed review in zones 4 and 6, where errors were high. Track late-by-ten rate and idle rider minutes together. Stop moving capacity if neighboring zones deteriorate.
2. **Limit extra batching on difficult routes.** For riders already holding two or more orders, 27.6% of deliveries ran over the estimate by more than ten minutes. Test a dispatch review before another assignment, especially on trips of at least 8 km. Track late deliveries, cost per order and unassigned wait. Do not penalize individual riders from a correlated rating or a missing snapshot.
3. **Recover missing kitchen quotes.** Missing prep was associated with 12.20 minutes MAE and five minutes of average underestimation. Ask for a refreshed quote when absent. Keep a fallback estimate with a warning if the restaurant does not respond. Measure response rate, added acceptance latency and the error tail.

Use matched zone and meal-period switchbacks with a washout for outstanding jobs. Review cancellation rates as well as completed trips. Pilot on real, consented operational data before acting. These simulated associations establish no causal benefit. Separate future pilots from this sealed evaluation.

[Evidence and limitations](evaluation.md) · [Query and monitoring design](database.md)
