from sb3_contrib import MaskablePPO
from sb3_contrib.common.wrappers import ActionMasker

from resilience.contracts import FailureModel
from resilience.data.topology import load_edgelist
from resilience.data.traffic import TrafficMatrix
from resilience.evaluation.fast_ecmp import FastEcmpEvaluator
from resilience.attack.baselines import greedy_attack, _severity
from resilience.rl.env import AttackEnv
from resilience.rl.attacker import rl_attack


def main():
    topo = load_edgelist("data_assets/reseau.csv", 1, "MonReseau")
    traffic = TrafficMatrix({(0, 4): 3.0, (0, 3): 4.0, (2, 3): 2.0})
    fm = FailureModel(k=2, allowed_kinds=("link",), eval_budget=10_000)
    ev = FastEcmpEvaluator()

    env = ActionMasker(AttackEnv(topo, traffic, fm, ev), lambda e: e.action_masks())
    model = MaskablePPO("MlpPolicy", env, verbose=0, seed=0)
    model.learn(total_timesteps=20_000)

    rl = rl_attack(model, topo, traffic, fm, ev)
    gl = greedy_attack(topo, traffic, fm, ev)

    print(f"Glouton : {sorted(gl.scenario.failed)}  damage={gl.damage:.3f}  mlu={gl.mlu:.2f}")
    print(f"RL      : {sorted(rl.scenario.failed)}  damage={rl.damage:.3f}  mlu={rl.mlu:.2f}")
    print("RL atteint/dépasse le glouton :", _severity(rl) >= _severity(gl))
    model.save("models/attacker_ppo")         


if __name__ == "__main__":
    main()
