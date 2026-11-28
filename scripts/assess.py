from resilience.contracts import FailureModel
from resilience.data.topology import load_edgelist
from resilience.data.traffic import TrafficMatrix
from resilience.evaluation.exact_flow import ExactFlowEvaluator
from resilience.attack.ranking import worst_scenarios

topo = load_edgelist("data_assets/reseau.csv", 1, "MonReseau")
tm = TrafficMatrix({(0, 4): 3.0, (0, 3): 4.0, (2, 3): 2.0})
exact = ExactFlowEvaluator()          # petit réseau -> on classe directement sur l'exact

for k in (1, 2):
    fm = FailureModel(k=k, allowed_kinds=("link",), eval_budget=10_000)
    print(f"=== {topo.name} — {k} panne(s) : top 3 des pires scénarios ===")
    for rang, r in enumerate(worst_scenarios(topo, tm, fm, exact, n_top=3), 1):
        print(f"  #{rang} {sorted(r.scenario.failed)}  "
              f"dommage={r.damage:.3f}  mlu={r.mlu:.2f}")
    print()
