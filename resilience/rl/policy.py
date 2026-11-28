from __future__ import annotations
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch_geometric.nn import SAGEConv
from torch_geometric.data import Data


class GNNPolicy(nn.Module):
    # Réseau de neurones graphes pour l'attaque RL. Encode le graphe et produit des scores par lien + une valeur globale.

    def __init__(self, node_dim: int = 4, link_dim: int = 5,
                 hidden: int = 64, layers: int = 3):
        super().__init__()
        self.enc = nn.Linear(node_dim, hidden)
        self.convs = nn.ModuleList(SAGEConv(hidden, hidden) for _ in range(layers))
        # tête d'action : [h_u, h_v, features_lien] -> score
        self.link_head = nn.Sequential(
            nn.Linear(2 * hidden + link_dim, hidden), nn.ReLU(),
            nn.Linear(hidden, 1),
        )
        # tête de valeur (baseline PPO) : contexte global -> scalaire
        self.value_head = nn.Sequential(
            nn.Linear(hidden, hidden), nn.ReLU(),
            nn.Linear(hidden, 1),
        )

    def embed(self, data: Data) -> torch.Tensor:
        h = F.relu(self.enc(data.x))
        for conv in self.convs:
            h = h + F.relu(conv(h, data.edge_index))   
        return h                                        

    def forward(self, data: Data):
        h = self.embed(data)
        u, v = data.link_endpoints[:, 0], data.link_endpoints[:, 1]
        feats = torch.cat([h[u], h[v], data.link_attr], dim=1)   
        logits = self.link_head(feats).squeeze(-1)               
        logits = logits.masked_fill(~data.link_mask, float("-inf"))
        value = self.value_head(h.mean(dim=0)).squeeze(-1)       
        return logits, value

    @torch.no_grad()
    def act(self, data: Data, greedy: bool = False) -> int:
        # choisit un lien à attaquer selon la politique actuelle, sinon échantillonnage.
        logits, _ = self.forward(data)
        if greedy:
            return int(logits.argmax().item())
        return int(torch.distributions.Categorical(logits=logits).sample().item())

    def evaluate(self, data: Data, action: torch.Tensor):
        # Pour PPO : log-proba de l'action, entropie, valeur.
        logits, value = self.forward(data)
        dist = torch.distributions.Categorical(logits=logits)
        return dist.log_prob(action), dist.entropy(), value