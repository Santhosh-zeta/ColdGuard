# Multi-Logger Timeline Reconciliation

## Purpose

Reconcile temperature observations from multiple cold-chain loggers while
preserving their original evidence and provenance.

## Timestamp alignment

All timestamps use Unix seconds. Each logger may provide a clock offset in
seconds. The offset is added to its timestamps before merging.

## Sampling intervals and gaps

The merge operation preserves original observations. It does not interpolate
missing readings or manufacture a common sampling cadence. Gaps exceeding
the configured maximum are reported per logger.

## Custody and handoffs

Custody segments use half-open intervals `[start_ts, end_ts)`. Each segment
identifies the logger responsible for that period. Overlapping custody
segments are rejected.

## Conflicts

Observations from different loggers within the configured time tolerance
are compared. Differences exceeding the configured temperature threshold
are reported with their timestamps, logger IDs and observed temperatures.

The initial policy reports disagreements without averaging or silently
choosing a logger. Custody metadata remains available for downstream
analysis.

## Scientific safeguards

- Original readings and logger provenance are retained.
- No automatic interpolation is performed.
- Logging gaps remain visible.
- Conflicting measurements are reported, not silently reconciled.
- The merge API does not itself calculate vaccine potency.

## Scope

This design covers the core Python API and synthetic tests. API and CLI
integration can be implemented separately.
