from __future__ import annotations
import json
import os
import re

import bcrypt

USERS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "users.json")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _load_users() -> dict:
    if os.path.exists(USERS_PATH):
        with open(USERS_PATH, encoding="utf-8") as f:
            return json.load(f)
    return {}


def _save_users(users: dict) -> None:
    with open(USERS_PATH, "w", encoding="utf-8") as f:
        json.dump(users, f, indent=2, ensure_ascii=False)


def creer_compte(nom: str, email: str, mot_de_passe: str) -> tuple[bool, str]:
    email = email.strip().lower()
    if not _EMAIL.match(email):
        return False, "Adresse email invalide."
    if not mot_de_passe:
        return False, "Mot de passe obligatoire."
    users = _load_users()
    if email in users:
        return False, "Un compte existe déjà avec cet email."
    # bcrypt : on ne stocke QUE le hachage, jamais le mot de passe en clair
    h = bcrypt.hashpw(mot_de_passe.encode(), bcrypt.gensalt()).decode()
    users[email] = {"nom": nom.strip() or email, "hash": h}
    _save_users(users)
    return True, "Compte créé. Vous pouvez vous connecter."


def verifier(email: str, mot_de_passe: str) -> tuple[bool, str]:
    email = email.strip().lower()
    u = _load_users().get(email)
    if u and bcrypt.checkpw(mot_de_passe.encode(), u["hash"].encode()):
        return True, u["nom"]
    return False, ""
