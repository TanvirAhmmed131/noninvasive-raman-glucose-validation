# Frozen Primary Nested-Analysis Workload

- Model configurations: 33
- Joint preprocessing-model candidates: 129
- Inner folds per outer fold: 4
- Outer folds: 5
- Inner model fits per outer fold: 516
- Total inner model fits: 2580
- Final selected outer-development model fits: 5
- Expected estimator fits: 2585

Preprocessing work is four preprocessing fits per inner partition across 20 inner partitions (80 inner preprocessing fits), plus one selected preprocessing refit per outer fold (5 final refits). Preprocessing may be reused ephemerally across model configurations only within the exact same partition with identical pipeline and fitted-state hashes. No runtime estimate is made from unmeasured assumptions.
