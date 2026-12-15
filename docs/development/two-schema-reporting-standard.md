# Two-Schema Angular-Speed and Energy-Transfer Reporting Standard

Owner-approved adoption for AffineDrift (Panel `th_2bfb9bb4448c`; issue #6102).
Machine-readable enforcement lives in `src/core/two_schema_reporting.py`, covered
by `tests/unit/test_two_schema_reporting.py`.

## Schema A: Angular-Speed Reports

Every reported angular-speed peak must declare all of the following:

| Field | Rule |
| --- | --- |
| `segment` | Non-empty segment name |
| `rate_kind` | `absolute` (segment in the world frame) or `relative` (segment against its proximal segment) |
| `quantity` | `vector`, `norm`, or `signed_component` |
| `frame` | Non-empty reference frame |
| `axis` | Required if and only if `quantity` is `signed_component` |
| `peak_value_rad_s` | Finite; non-negative for `vector` and `norm`, signed for `signed_component` |
| `peak_time_s` | Finite; signed relative to the declared time origin (negative allowed, for example impact-referenced timing) |
| `filtering` | Non-empty declaration, for example `none_declared` or the filter applied |

Relative and absolute norms must not be added as if they were one quantity.
`absolute_norm_bounds` gives the only warranted combination: the absolute norm
lies between the difference and the sum of the proximal and relative norms.

## Schema B: Energy-Transfer Reports

Every energy-transfer claim must declare all of the following:

| Field | Rule |
| --- | --- |
| `source_segment`, `target_segment` | Non-empty and distinct |
| `system_boundary` | Non-empty declared boundary |
| `interface_work_j` | Work done by the source on the target, in joules; must exceed `closure_tolerance_j` for a source-to-target claim |
| `source_energy_change_j`, `target_energy_change_j` | Segment energy changes, in joules |
| `external_work_on_source_j`, `external_work_on_target_j` | Other work on the source and on the target segment, in joules |
| `method` | `interface_power_integration`, `segment_energy_balance`, or `joint_work` |
| `closure_tolerance_j` | Non-negative ledger tolerance, in joules |

The ledger must close on both sides within the declared tolerance: the target
energy change minus interface work in minus external work on the target, and
the source energy change plus interface work out minus external work on the
source, must each not exceed the tolerance. A record whose interface work is
zero, negative, or within tolerance contradicts its declared source-to-target
direction and is rejected, as is a source ledger that gains energy while
claiming to give it away.

## The Peak-Ordering Rule

Angular-speed peak ordering alone never establishes energy transfer. Peak times
carry no force, displacement, or inertia information, so they cannot determine
the magnitude or direction of mechanical power or work. `assess_energy_transfer_claim`
rejects peak-ordering evidence and requires interface power, an energy balance,
or joint work.

## Compliance

Construct `AngularSpeedReport` or `EnergyTransferReport`, call `to_record()`,
and validate stored records with `validate_record("angular_speed", record)` or
`validate_record("energy_transfer", record)`. Unknown, missing, or unexpected
fields are rejected.
