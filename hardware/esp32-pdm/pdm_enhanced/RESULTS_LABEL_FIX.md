# F4 label fix: results record

Date: 2026-12-23. Branch: `fix/f4-event-label-segments`, based on `fix/feature-pipeline-issues`.

## What was wrong

1. **Repeated event labels.** `dataset_builder.py` restarted its clock at every timestamp gap, so
   the manifest interval was applied again to the second part of F4 recordings 1 and 2. This
   labelled 25 windows F4 although the motor was back at about 2,770 RPM or higher (about
   1,900-2,000 RPM during steady undervoltage).
2. **Stale dataset.** The committed `ml_dataset.csv` came from an older RPM jump rule that also
   dropped valid samples next to out-of-range spikes. It differed from the current `clean_rpm`
   in 109 of 1,122 windows. The old rule reproduces all 109 values.

## What changed

- One clock per recording, starting at its first usable segment.
- Dataset, model, C++ header and reports regenerated. New tests in `tests/test_event_labels.py`.

| Class | Windows before | Windows after |
|---|---:|---:|
| HEALTHY | 910 | 916 |
| F1 | 68 | 68 |
| F2 | 21 | 21 |
| F3 | 32 | 32 |
| F4 | 91 | 66 |
| Total | 1122 | 1103 |

The total falls by 19 because the 25 windows used a 0.25 s step; the same stretch now uses 1 s.

## Results: 11-feature Random Forest, grouped 5-fold CV

| Metric | Before (committed, seed 42) | After (seed 42) | Before, 10-seed mean (SD) | After, 10-seed mean (SD) |
|---|---:|---:|---:|---:|
| Accuracy | 91.00% | 93.38% | 90.95% (0.43) | 93.26% (0.36) |
| Balanced accuracy | 80.05% | 87.19% | 80.28% (2.55) | 85.25% (2.05) |
| Macro F1 | 0.777 | 0.825 | 0.772 (0.020) | 0.812 (0.017) |
| F4 recall | 0.66 | 0.91 | 0.68 (0.03) | 0.90 (0.01) |
| F2 recall | 0.52 | 0.62 | 0.55 (0.08) | 0.57 (0.07) |

Seeds: 42, 7, 2024 and 0-6. Quote the 10-seed mean: seed 42 is on the favourable side.
Always predicting HEALTHY scores 81.1% before and 83.0% after.

Rebuilding the data without the label fix gives 91.18% / 80.09% / 0.778 at seed 42, so the
improvement comes from the labels, not from the RPM rebuild.

### Earlier 12-feature figures

| Metric (seed 42) | Dissertation draft v2.1 | Preliminary estimate |
|---|---:|---:|
| Accuracy | 90.91% | 92.60% |
| Balanced accuracy | 79.82% | 83.49% |
| Macro F1 | 0.770 | 0.790 |
| F4 recall | 0.68 | 0.89 |
| F3 recall | 0.91 | 0.78 |

The estimate only relabelled the 25 windows in the old dataset. The tables above supersede it.

## Speed check (3-seed mean)

| Features | Balanced accuracy | F4 recall |
|---|---:|---:|
| All 11 | 0.842 | 0.909 |
| Without the 4 RPM features | 0.761 | 0.722 |
| Only the 4 RPM features | 0.702 | 0.894 |

RPM alone finds F4 almost as well as the full model, so F4 detection is largely speed detection.

## Limits

- Three recordings per fault class; F2 has only 21 windows.
- 41 HEALTHY windows are predicted as F1 (seed 42), the largest remaining error.
- Regenerated with scikit-learn 1.9.1, NumPy 2.5.3, pandas 3.0.5 and SciPy 1.18.1. `uv.lock` pins
  1.8.0, 2.4.4, 3.0.2 and 1.17.1. **Regenerate the artifacts in the locked environment before merging.**
- The firmware was not built with PlatformIO or tested on the board.

## Reproduce (from `hardware/esp32-pdm`)

```bash
PYTHONPATH=. uv run python pdm_enhanced/data_processing/dataset_builder.py
PYTHONPATH=. uv run python pdm_enhanced/models/train_and_evaluate.py
PYTHONPATH=. uv run python pdm_enhanced/embedded/export_c_header.py
PYTHONPATH=. uv run python pdm_enhanced/models/speed_confound_check.py
PYTHONPATH=. uv run python pdm_enhanced/models/compare_models.py
PYTHONPATH=. uv run python -m unittest discover -s pdm_enhanced/tests -t .
```
