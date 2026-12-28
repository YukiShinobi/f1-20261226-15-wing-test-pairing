# Wing test pairing

An aero analyst wants one fair comparison for each usable baseline run. In the synthetic test, A is nearest to X by airspeed. Match them first and B loses its only candidate. The full assignment pairs **A with Y** and **B with X**. C stays out of the result because its yaw has no match.

```sh
python3 pair.py synthetic.json
python3 -m unittest -v
```

The matcher first maximizes the number of one-to-one pairs inside all three tolerance limits. Among equally large matchings, it minimizes the sum of absolute differences divided by their corresponding tolerances. A residual network lets a new pairing reassign previous matches. Tests compare both objectives with an exhaustive solver for 150 seeded cases and check that input order does not change the result.

| Field | Unit |
| --- | --- |
| `speed_mm_s` | millimetres per second |
| `yaw_mdeg` | signed millidegrees |
| `ride_um` | micrometres |
| `downforce_mn` | millinewtons |

Supply up to 40 runs per wing, unique run IDs within each group, and a positive tolerance for each condition in the same units as the observation. The matcher accepts a delta exactly at the tolerance. The force and condition differences are candidate minus baseline. The unmatched list distinguishes runs with no feasible partner from runs that competed for one. Exit 0 means at least one pair, exit 1 means no pairs and exit 2 indicates an invalid input.

Use one comparable test campaign with consistent measurement conventions. This AI-assisted synthetic exercise has no model for other variables, experimental drift or force uncertainty. Its pair-level differences describe the supplied runs. Before interpreting them as a hardware effect, review experimental controls and measurement uncertainty.

To demonstrate the result, explain how the matcher preserves B's only eligible partner while finding another fit for A. The example recovers two comparisons, one more than nearest-first would yield.
