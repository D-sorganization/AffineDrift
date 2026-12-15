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
| `peak_time_s` | Finite and non-negative |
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
| `interface_work_j` | Work crossing the interface, in joules |
| `source_energy_change_j`, `target_energy_change_j` | Segment energy changes, in joules |
| `external_work_j` | Other work on the target segment, in joules |
| `method` | `interface_power_integration`, `segment_energy_balance`, or `joint_work` |
| `closure_tolerance_j` | Non-negative ledger tolerance, in joules |

The ledger must close: the target energy change minus interface work in minus
external work must not exceed the declared tolerance.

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
