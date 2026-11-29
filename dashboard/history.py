from __future__ import annotations
import datetime as dt
import os

import pandas as pd

HIST_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "history.parquet")


def enregistrer(username: str, topo, res: dict) -> None:
    row = {
        "username": username,
        "date": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "reseau": topo.name,
        "noeuds": len(topo.nodes),
        "liens": len(topo.edges),
        "k": res["k"],
        "methode": res["method"],
        "evaluateur": res["evaluator"],
        "damage": round(float(res["damage"]), 3),
        "mlu": round(float(res["mlu"]), 3),
        "elements": ", ".join(res["elements"]),
        "verdict": "résilient" if res["resilient"] else "vulnérable",
        "temps_s": round(float(res["exec_time"]), 3),
    }
    df = pd.DataFrame([row])
    if os.path.exists(HIST_PATH):
        df = pd.concat([pd.read_parquet(HIST_PATH), df], ignore_index=True)
    df.to_parquet(HIST_PATH, index=False)


def charger(username: str) -> pd.DataFrame:
    if not os.path.exists(HIST_PATH):
        return pd.DataFrame()
    df = pd.read_parquet(HIST_PATH)
    df = df[df["username"] == username]
    return df.iloc[::-1].reset_index(drop=True)
