from __future__ import annotations
from resilience.contracts import Topology, TrafficMatrix, FailureModel, Scenario, DamageResult
from resilience.rl.env import AttackEnv


def rl_attack(model, topo: Topology, traffic: TrafficMatrix,
              fm: FailureModel, evaluator=None) -> DamageResult:
    # Utilise un modèle RL entraîné pour attaquer le réseau. Renvoie le résultat de l'attaque.
    env = AttackEnv(topo, traffic, fm, evaluator)
    obs, _ = env.reset()
    info = {"failed": frozenset()}
    done = False
    while not done:
        masks = env.action_masks()
        action, _ = model.predict(obs, action_masks=masks, deterministic=True)
        obs, _, term, trunc, info = env.step(int(action))
        done = term or trunc
    return env.evaluator.evaluate(topo, traffic, Scenario(info["failed"]))
