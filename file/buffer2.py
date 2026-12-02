#!/usr/bin/env python3
"""Pilote le compte Buffer n°2 par son API (https://api.buffer.com, GraphQL), pour la routine cloud.

La clé n'est JAMAIS écrite ici : elle est lue dans la variable d'environnement BUFFER_API_KEY_2,
que le propriétaire a collée lui-même dans les réglages de l'environnement cloud sur claude.ai.
Bibliothèque standard uniquement.

  python3 buffer2.py etat                       -> clé présente ? organisations et comptes (canaux) branchés
  python3 buffer2.py utilisees <channelId>      -> vidéos déjà utilisées sur ce canal (JSON)
  python3 buffer2.py poster <channelId> <dueAt ISO> <url vidéo> <fichier texte> [metadata JSON]
"""
import json, os, sys, time, urllib.error, urllib.request

API = "https://api.buffer.com"


def cle():
    k = os.environ.get("BUFFER_API_KEY_2", "").strip()
    if not k:
        print(json.dumps({"configure": False, "raison": "BUFFER_API_KEY_2 absente : compte n°2 pas encore branché"}))
        sys.exit(3)
    return k


def gql(query, variables=None, essais=3):
    corps = json.dumps({"query": query, "variables": variables or {}}).encode()
    for i in range(essais):
        req = urllib.request.Request(API, data=corps, headers={
            "Content-Type": "application/json", "Authorization": "Bearer " + cle()})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                rep = json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise SystemExit("clé refusée par Buffer (HTTP %d) : la régénérer et la recoller sur claude.ai" % e.code)
            if i == essais - 1:
                raise SystemExit("Buffer HTTP %d : %s" % (e.code, e.read()[:300]))
            time.sleep(5 * (i + 1)); continue
        except urllib.error.URLError as e:
            if i == essais - 1:
                raise SystemExit("Buffer injoignable : %s" % e)
            time.sleep(5 * (i + 1)); continue
        if rep.get("errors"):
            raise SystemExit("erreur GraphQL : %s" % json.dumps(rep["errors"])[:800])
        return rep["data"]


class Enum(str):
    """Valeur d'énumération GraphQL, écrite sans guillemets."""


def lit(v):
    """Écrit une valeur Python en littéral GraphQL (pas besoin de connaître les noms de types)."""
    if isinstance(v, Enum):
        return str(v)
    if isinstance(v, dict):
        return "{" + ", ".join("%s: %s" % (k, lit(x)) for k, x in v.items()) + "}"
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(lit(x) for x in v) + "]"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return json.dumps(v)
    return json.dumps(str(v), ensure_ascii=False)


def organisations():
    return gql("query { account { organizations { id name } } }")["account"]["organizations"]


def etat():
    out = []
    for o in organisations():
        ch = gql("query { channels(input: {organizationId: %s}) { id name service } }" % lit(o["id"]))["channels"]
        out.append({"organisation": o, "canaux": ch})
    print(json.dumps({"configure": True, "organisations": out}, ensure_ascii=False, indent=1))


def utilisees(channel):
    """Nom de fichier de chaque vidéo déjà postée/programmée/en erreur sur ce canal."""
    res = {"scheduled": [], "sending": [], "sent": [], "error": [], "illisibles": 0}
    for o in organisations():
        apres = None
        while True:
            pagination = "first: 100" + (", after: %s" % lit(apres) if apres else "")
            entree = lit({"organizationId": o["id"], "filter": {"channelIds": [channel],
                          "status": [Enum(s) for s in ("scheduled", "sending", "sent", "error")]}})
            d = gql("""query { posts(%s, input: %s) {
                edges { node { id status dueAt assets { source } } }
                pageInfo { hasNextPage endCursor } } }""" % (pagination, entree))["posts"]
            for e in d["edges"]:
                n = e["node"]
                noms = [a["source"].rsplit("/", 1)[-1].split("?")[0] for a in (n.get("assets") or [])
                        if (a.get("source") or "").endswith(".mp4") or ".mp4?" in (a.get("source") or "")]
                if noms:
                    res.setdefault(n["status"], []).append({"fichier": noms[0], "dueAt": n.get("dueAt")})
                else:
                    res["illisibles"] += 1
            if not d["pageInfo"]["hasNextPage"]:
                break
            apres = d["pageInfo"]["endCursor"]
    print(json.dumps(res, ensure_ascii=False, indent=1))


def poster(channel, due, url, fichier_texte, metadata=None):
    entree = {"text": open(fichier_texte, encoding="utf-8").read().strip(),
              "channelId": channel, "schedulingType": Enum("automatic"), "mode": Enum("customScheduled"),
              "dueAt": due, "assets": [{"video": {"url": url}}]}
    if metadata:  # ex. {"youtube": {...}} : les valeurs entre <> sont des énumérations ("<public>" -> public)
        def enums(v):
            if isinstance(v, dict): return {k: enums(x) for k, x in v.items()}
            if isinstance(v, list): return [enums(x) for x in v]
            if isinstance(v, str) and v.startswith("<") and v.endswith(">"): return Enum(v[1:-1])
            return v
        entree["metadata"] = enums(json.loads(metadata))
    d = gql("""mutation { createPost(input: %s) {
        ... on PostActionSuccess { post { id dueAt } }
        ... on MutationError { message } } }""" % lit(entree))["createPost"]
    print(json.dumps(d, ensure_ascii=False))
    if "message" in d:
        sys.exit(1)


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] not in ("etat", "utilisees", "poster"):
        print(__doc__); sys.exit(2)
    {"etat": lambda: etat(), "utilisees": lambda: utilisees(a[1]),
     "poster": lambda: poster(*a[1:6])}[a[0]]()
