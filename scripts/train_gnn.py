import os
import torch
from resilience.contracts import FailureModel
from resilience.data.generate import topology_library
from resilience.evaluation.fast_ecmp import FastEcmpEvaluator
from resilience.RL.policy import GNNPolicy
from resilience.RL.train_gnn import train

lib = topology_library(12, sizes=(6, 8, 10), seed=0)      
fm = FailureModel(k=2, allowed_kinds=("link",), eval_budget=5000)

policy, hist = train(GNNPolicy(), lib, fm, FastEcmpEvaluator(),
                     iters=150, episodes_per_iter=8, lr=3e-4, seed=0)

os.makedirs("models", exist_ok=True)
torch.save(policy.state_dict(), "models/attacker_gnn.pt")
print(f"Terminé. Perte initiale={hist[0]:.3f}  finale={hist[-1]:.3f}")
print("Modèle -> models/attacker_gnn.pt")