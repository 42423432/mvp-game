"""Deterministic RNG: state is (seed, calls) so a run is fully reproducible and JSON-safe."""

import random


class Rng:
    __slots__ = ("seed", "calls")

    def __init__(self, seed: int, calls: int = 0):
        self.seed = int(seed)
        self.calls = int(calls)

    def _next(self, salt: str) -> random.Random:
        self.calls += 1
        return random.Random(f"{self.seed}:{self.calls}:{salt}")

    def randint(self, low: int, high: int, salt: str = "int") -> int:
        return self._next(salt).randint(low, high)

    def choice(self, seq, salt: str = "choice"):
        items = list(seq)
        return self._next(salt).choice(items)

    def sample(self, seq, k: int, salt: str = "sample") -> list:
        items = list(seq)
        k = max(0, min(k, len(items)))
        return self._next(salt).sample(items, k)

    def shuffle(self, seq, salt: str = "shuffle") -> None:
        self._next(salt).shuffle(seq)

    def to_dict(self) -> dict:
        return {"seed": self.seed, "calls": self.calls}

    @classmethod
    def from_dict(cls, data) -> "Rng":
        data = data or {}
        return cls(data.get("seed", 0), data.get("calls", 0))
