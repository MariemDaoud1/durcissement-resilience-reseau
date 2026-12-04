from __future__ import annotations
import torch
import torch.nn as nn
from torch_geometric.nn import GINEConv
from torch_geometric.data import Data
from resilience.rl.features import NODE_DIM, LINK_DIM

ARCH_VERSION = 3


class GNNPolicy(nn.Module):
    """GNN attaquant (v3). Encode le graphe et produit un score par lien + une valeur globale.

    - GINEConv : les messages utilisent les features des liens (capacité, charge, saturation…),
      ce que SAGEConv (v2) ignorait ;
    - tête de lien symétrique en (u, v) : [h_u + h_v, |h_u - h_v|, features du lien, contexte] ;
    - LayerNorm + connexions résiduelles : stable quelle que soit la taille du réseau.
    """

    def __init__(self, node_dim: int = NODE_DIM, link_dim: int = LINK_DIM,
                 hidden: int = 64, layers: int = 3):
        super().__init__()
        self.config = {"node_dim": node_dim, "link_dim": link_dim,
                       "hidden": hidden, "layers": layers}
        self.enc = nn.Linear(node_dim, hidden)
        self.convs = nn.ModuleList(
            GINEConv(nn.Sequential(nn.Linear(hidden, hidden), nn.ReLU(),
                                   nn.Linear(hidden, hidden)),
                     train_eps=True, edge_dim=link_dim)
            for _ in range(layers))
        self.norms = nn.ModuleList(nn.LayerNorm(hidden) for _ in range(layers))
        self.link_head = nn.Sequential(
            nn.Linear(3 * hidden + link_dim, hidden), nn.ReLU(),
            nn.Linear(hidden, hidden), nn.ReLU(),
            nn.Linear(hidden, 1),
        )
        self.value_head = nn.Sequential(
            nn.Linear(hidden, hidden), nn.ReLU(),
            nn.Linear(hidden, 1),
        )

    def embed(self, data: Data) -> torch.Tensor:
        h = torch.relu(self.enc(data.x))
        for conv, norm in zip(self.convs, self.norms):
            h = norm(h + torch.relu(conv(h, data.edge_index, data.edge_attr)))
        return h

    def forward(self, data: Data):
        h = self.embed(data)
        ctx = h.mean(dim=0)
        u, v = data.link_endpoints[:, 0], data.link_endpoints[:, 1]
        feats = torch.cat([h[u] + h[v], (h[u] - h[v]).abs(), data.link_attr,
                           ctx.expand(u.shape[0], -1)], dim=1)
        logits = self.link_head(feats).squeeze(-1)
        logits = logits.masked_fill(~data.link_mask, float("-inf"))
        value = self.value_head(ctx).squeeze(-1)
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


def save_policy(policy: GNNPolicy, path: str, **meta) -> None:
    torch.save({"arch": ARCH_VERSION, "config": policy.config,
                "state_dict": policy.state_dict(), "meta": meta}, path)


def load_policy(path: str) -> GNNPolicy:
    ckpt = torch.load(path, map_location="cpu", weights_only=True)
    if not isinstance(ckpt, dict) or ckpt.get("arch") != ARCH_VERSION:
        raise ValueError(f"{path} : checkpoint d'une ancienne architecture (attendu v{ARCH_VERSION}). "
                         "Ré-entraînez avec `python -m scripts.train_gnn`.")
    policy = GNNPolicy(**ckpt["config"])
    policy.load_state_dict(ckpt["state_dict"])
    policy.eval()
    return policy
