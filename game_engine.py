"""Round generation and game-state transitions for syndrome challenges."""

from dataclasses import dataclass
from random import Random
from secrets import randbits

from quantum_engine import STATES, measure_syndrome, player_recovery


@dataclass(frozen=True)
class SyndromeRound:
    state: str
    syndrome: int
    hidden_error: int | None
    seed: int

    def resolve(self, action):
        errors = () if self.hidden_error is None else (self.hidden_error,)
        fidelity, circuit = player_recovery(self.state, errors, action, seed=self.seed)
        return action == self.hidden_error, fidelity, circuit


def new_round(seed=None):
    seed = randbits(31) if seed is None else seed
    rng = Random(seed)
    state = rng.choice(STATES)
    error = rng.choice((None, 0, 1, 2))
    errors = () if error is None else (error,)
    return SyndromeRound(state, measure_syndrome(state, errors, seed=seed), error, seed)
