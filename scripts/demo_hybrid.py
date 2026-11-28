from sb3_contrib import MaskablePPO
from resilience.contracts import FailureModel
from resilience.data.topology import load_edgelist
from resilience.data.traffic import TrafficMatrix
from resilience.evaluation.fast_ecmp import FastEcmpEvaluator
from resilience.evaluation.exact_flow import ExactFlowEvaluator
from resilience.hybrid.attacker import hybrid_attack

topo = load_edgelist("data_assets/reseau.csv", 1, "R")
tm = TrafficMatrix({(0, 4): 3.0, (0, 3): 4.0, (2, 3): 2.0})
fm = FailureModel(k=2, allowed_kinds=("link",), eval_budget=10_000)
model = MaskablePPO.load("models/attacker_ppo")

rep = hybrid_attack(topo, tm, fm, FastEcmpEvaluator(), model=model,
                    exact_evaluator=ExactFlowEvaluator())
for name, r in rep.candidates.items():
    print(f"{name:7} {sorted(r.scenario.failed)}  damage={r.damage:.3f}")
print(f"\nRetenu : {rep.source}  (damage fast={rep.best.damage:.3f})")
print(f"Validé exact : damage={rep.verified.damage:.3f}")