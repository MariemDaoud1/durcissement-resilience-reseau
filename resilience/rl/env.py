from __future__ import annotations
import numpy as np
import gymnasium as gym
from gymnasium import spaces
from resilience.contracts import Topology, TrafficMatrix, FailureModel, Scenario
from resilience.failure.scenario import elements
from resilience.evaluation.fast_ecmp import FastEcmpEvaluator


class AttackEnv(gym.Env):
    # choisir k éléments à faire tomber, un par un, pour maximiser le dommage

    def __init__(self, topo: Topology, traffic: TrafficMatrix, fm: FailureModel,
                 evaluator=None, mlu_weight: float = 0.1):
        super().__init__()
        self.topo, self.traffic, self.fm = topo, traffic, fm
        self.evaluator = evaluator or FastEcmpEvaluator()
        self.pool = elements(topo, fm)              
        self.n = len(self.pool)
        self.mlu_weight = mlu_weight
        self.action_space = spaces.Discrete(self.n)
        self.observation_space = spaces.Box(0.0, 1.0, shape=(self.n,), dtype=np.float32)
        self.failed: set[int] = set()
        self.prev_sev = 0.0

    def _severity(self, idx: set[int]):
        ids = frozenset(self.pool[i] for i in idx)
        r = self.evaluator.evaluate(self.topo, self.traffic, Scenario(ids))
        return r.damage + self.mlu_weight * r.mlu, r   # scalaire pour le RL

    def _obs(self):
        # renvoie un vecteur binaire indiquant quels éléments sont tombés
        o = np.zeros(self.n, dtype=np.float32)
        for i in self.failed:
            o[i] = 1.0
        return o

    def action_masks(self):         
        # masque les actions déjà choisies                 
        m = np.ones(self.n, dtype=bool)
        for i in self.failed:
            m[i] = False                             
        return m

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        self.failed = set()
        self.prev_sev, _ = self._severity(self.failed)
        return self._obs(), {}

    def step(self, action: int):
        # ajoute un élément à la panne, renvoie l'observation, la récompense et le flag de terminaison
        self.failed.add(int(action))
        sev, r = self._severity(self.failed)
        reward = sev - self.prev_sev                 
        self.prev_sev = sev
        terminated = len(self.failed) >= self.fm.k
        info = {"damage": r.damage, "mlu": r.mlu,
                "failed": frozenset(self.pool[i] for i in self.failed)}
        return self._obs(), float(reward), terminated, False, info