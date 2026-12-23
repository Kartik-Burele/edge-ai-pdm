"""Tests for event labelling in recordings that contain timestamp gaps."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import pandas as pd

from pdm_enhanced.data_processing import dataset_builder as db

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "ml_dataset.csv"


def synthetic_recording(blocks: list[tuple[float, float]]) -> pd.DataFrame:
    """Build a 200 Hz recording from (start_s, end_s) blocks separated by timestamp gaps."""
    t_ms = np.concatenate([np.arange(round(a * 200), round(b * 200)) * 5 for a, b in blocks])
    rng = np.random.default_rng(0)
    n = len(t_ms)
    return pd.DataFrame({
        "timestamp_ms": t_ms,
        "ax": rng.normal(0, 1, n), "ay": rng.normal(0, 1, n), "az": rng.normal(10, 1, n),
        "acs_adc": rng.normal(1340, 5, n), "rpm": 2800 + rng.normal(0, 5, n),
    })


def build_from(name: str, recording: pd.DataFrame, event: tuple[int, int]) -> pd.DataFrame:
    """Run the dataset builder on one recording and one event, in a temporary folder."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        recording.to_csv(root / name, index=False)
        manifest = root / "manifest_dir"
        manifest.mkdir()
        pd.DataFrame([{
            "source_file": name, "window_start": event[0], "window_end": event[1],
            "fault_id": "F4", "fault_description": "test", "rationale": "test",
        }]).to_csv(manifest / "event_manifest.csv", index=False)
        with mock.patch.multiple(
            db, RAW_DIR=root, DATA_DIR=manifest,
            MANIFEST_PATH=manifest / "event_manifest.csv",
            MASTER_CSV=manifest / "master.csv", ML_DATASET_CSV=manifest / "ml.csv",
            SUMMARY_CSV=manifest / "summary.csv", FEATURE_LIST_TXT=manifest / "features.txt",
        ):
            return db.build_dataset()


class TestEventLabels(unittest.TestCase):

    def test_event_is_not_repeated_after_a_gap(self):
        df = build_from("F4_test_1.csv", synthetic_recording([(0, 12), (14, 26)]), (5, 8))
        first, second = df[df["segment"] == 0], df[df["segment"] == 1]
        self.assertTrue((first["fault_id"] == "F4").any())
        self.assertTrue((second["fault_id"] == "HEALTHY").all())

    def test_event_after_a_gap_is_still_labelled(self):
        df = build_from("F4_test_1.csv", synthetic_recording([(0, 4), (6, 16)]), (9, 11))
        events = df[df["fault_id"] == "F4"]
        self.assertFalse(events.empty)
        self.assertEqual(set(events["segment"]), {1})

    def test_unusable_leading_fragment_does_not_shift_the_clock(self):
        # F3 recording 2 starts with one stray sample, then a 19 s gap. Its manifest
        # times count from the first usable segment.
        rec = pd.concat([
            synthetic_recording([(0, 0.005)]), synthetic_recording([(19, 31)]),
        ], ignore_index=True)
        events = build_from("F4_test_1.csv", rec, (3, 6)).query("fault_id == 'F4'")
        self.assertFalse(events.empty)
        self.assertGreaterEqual(events["start_time_s"].min(), 2.0)
        self.assertLessEqual(events["start_time_s"].max(), 7.0)

    def test_f4_windows_in_dataset_are_from_the_undervoltage_segment(self):
        df = pd.read_csv(DATA_PATH)
        self.assertEqual(set(df.loc[df["fault_id"] == "F4", "segment"]), {0})


if __name__ == "__main__":
    unittest.main()
