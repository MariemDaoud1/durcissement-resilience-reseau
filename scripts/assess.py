from resilience.contracts import FailureModel
from resilience.data.topology import load_edgelist
from resilience.data.traffic import TrafficMatrix
from resilience.evaluation.exact_flow import ExactFlowEvaluator
from resilience.hybrid.agent import HybridAgent

topo = load_edgelist("data_assets/reseau.csv", 1, "MonReseau")
tm = TrafficMatrix({(0, 4): 3.0, (0, 3): 4.0, (2, 3): 2.0})
agent = HybridAgent(exact_evaluator=ExactFlowEvaluator())

for k in (1, 2):
    fm = FailureModel(k=k, allowed_kinds=("link",), eval_budget=10_000)
    print(agent.assess(topo, tm, fm, threshold=0.0).summary())
    print()