from resilience.contracts import FailureModel
from resilience.data.topology import load_edgelist
from resilience.data.traffic import TrafficMatrix
from resilience.evaluation.exact_flow import ExactFlowEvaluator
from resilience.defense.reinforce import greedy_defense, worst_damage

topo = load_edgelist("data_assets/reseau.csv", 1, "MonReseau")
tm = TrafficMatrix({(0, 4): 3.0, (0, 3): 4.0, (2, 3): 2.0})
ev = ExactFlowEvaluator()

for k in (1, 2):
    fm = FailureModel(k=k, allowed_kinds=("link",), eval_budget=10_000)
    before = worst_damage(topo, tm, fm, ev)
    plan, reinforced, after = greedy_defense(topo, tm, fm, ev, budget=3)
    print(f"=== N-{k} : pire dommage {before:.3f} -> {after:.3f} ===")
    for i, r in enumerate(plan, 1):
        print(f"  renfort #{i} : {r.describe()}")
    print()