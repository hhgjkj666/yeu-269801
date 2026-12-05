"""Tiny, local-only save file for the ever-growing coral garden."""

from __future__ import annotations

import json
import os
from pathlib import Path

from .config import ROOT


# A new save starts with a small "wild" reef.  It gives the first launch a
# living sea floor instead of an empty stage, and makes the reef's growth easy
# to see as the player adds to it.
STARTER_REEF: list[dict] = [
    {"kind": "fan", "seed": 10021, "x": 0.075, "hue": 0},
    {"kind": "kelp", "seed": 10057, "x": 0.205, "hue": 3},
    {"kind": "tubes", "seed": 10093, "x": 0.355, "hue": 2},
    {"kind": "anemone", "seed": 10141, "x": 0.575, "hue": 1},
    {"kind": "fan", "seed": 10177, "x": 0.735, "hue": 4},
    {"kind": "kelp", "seed": 10211, "x": 0.865, "hue": 0},
    {"kind": "tubes", "seed": 10243, "x": 0.952, "hue": 3},
]

DEFAULT_DATA: dict = {
    "version": 1,
    "best_score": 0,
    "best_combo": 0,
    "runs": 0,
    "total_lumens": 0,
    "reef": [dict(spec) for spec in STARTER_REEF],
}


class SaveStore:
    def __init__(self, enabled: bool = True, path: str | Path | None = None) -> None:
        self.enabled = enabled
        env_path = os.environ.get("LUMEN_SAVE_PATH")
        self.path = Path(path or env_path or (ROOT / "save_data.json"))
        self.data = self._load()
        self._pending_saved = False

    # -- loading ---------------------------------------------------------
    def _load(self) -> dict:
        data = json.loads(json.dumps(DEFAULT_DATA))
        if not self.path.exists():
            return data
        try:
            with self.path.open("r", encoding="utf-8") as fh:
                raw = json.load(fh)
            if not isinstance(raw, dict):
                raise ValueError("save root is not an object")
            for key, default in DEFAULT_DATA.items():
                value = raw.get(key, default)
                if isinstance(default, list):
                    data[key] = value if isinstance(value, list) else []
                elif isinstance(default, int):
                    data[key] = int(value) if isinstance(value, (int, float)) else default
            # Keep only well-shaped coral records so a hand-edited file cannot
            # crash the renderer.
            clean_reef = []
            for spec in data["reef"]:
                if not isinstance(spec, dict):
                    continue
                try:
                    kind = str(spec["kind"])
                    seed = int(spec["seed"])
                    x = float(spec["x"])
                    hue = int(spec.get("hue", 0)) % 5
                except (KeyError, TypeError, ValueError):
                    continue
                if kind in {"fan", "tubes", "kelp", "anemone"}:
                    clean_reef.append({"kind": kind, "seed": seed, "x": min(1, max(0, x)), "hue": hue})
            data["reef"] = clean_reef[-40:]
        except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
            print(f"[Lumen] Ignoring unreadable save file: {exc}")
        return data

    # -- accessors -------------------------------------------------------
    @property
    def best_score(self) -> int:
        return int(self.data.get("best_score", 0))

    @property
    def best_combo(self) -> int:
        return int(self.data.get("best_combo", 0))

    @property
    def total_lumens(self) -> int:
        return int(self.data.get("total_lumens", 0))

    @property
    def runs(self) -> int:
        return int(self.data.get("runs", 0))

    def reef(self) -> list[dict]:
        return list(self.data.get("reef", []))

    # -- mutation --------------------------------------------------------
    def add_coral(self, spec: dict, *, save_now: bool = True) -> None:
        reef = self.data.setdefault("reef", [])
        reef.append(spec)
        self.data["reef"] = reef[-40:]
        if save_now:
            self.save()

    def record_run(self, score: int, best_combo: int, lumens: int) -> bool:
        """Store a completed run.  Returns True when it is a personal best."""
        old_best = self.best_score
        self.data["best_score"] = max(old_best, int(score))
        self.data["best_combo"] = max(self.best_combo, int(best_combo))
        self.data["runs"] = self.runs + 1
        self.data["total_lumens"] = self.total_lumens + max(0, int(lumens))
        self.save()
        return int(score) > old_best

    def save(self) -> None:
        if not self.enabled:
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".json.tmp")
            with tmp.open("w", encoding="utf-8") as fh:
                json.dump(self.data, fh, ensure_ascii=False, indent=2)
            tmp.replace(self.path)
        except OSError as exc:
            print(f"[Lumen] Could not save coral garden: {exc}")

    def flush(self) -> None:
        if not self._pending_saved:
            self.save()
            self._pending_saved = True
