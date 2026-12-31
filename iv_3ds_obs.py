"""IV 3DS pour OBS : IV moyens et nombre de runs, à côté du tracker IronMON-FR.

- Le tracker (http://127.0.0.1:8765/state.json) dit quel Pokémon est en jeu, si un combat est en cours et la seed.
- Les IV sont lus dans la mémoire de Citra au début et à la fin de chaque combat, et si le Pokémon en jeu change.
- Le résultat va dans iv_3ds.json (même format que iv_result.json d'IVKayzo), lu par les pages OBS du dossier.
Lecture seule : ni le jeu, ni la sauvegarde, ni les fichiers d'IronMON-FR ne sont modifiés.
"""
import itertools
import json
import os
import random
import re
import socket
import struct
import sys
import time
import urllib.request
from pathlib import Path

ICI = Path(__file__).resolve().parent
SORTIE = ICI / "iv_3ds.json"
# Copie facultative : seulement si une page iv_3ds.html existe déjà dans le dossier IVKayzo
DIRECT = Path(os.environ.get("IV3DS_DIRECT") or Path.home() / "IVKayzo") / "iv_3ds.json"
SIGNE_DE_VIE = 2   # secondes
TOUJOURS = 4102444800000   # an 2100 : les cases restent affichées même programme fermé
THEMES = {0x8CE1CE8: "xy", 0x8CF727C: "saphiralpha", 0x34195E10: "soleillune", 0x33F7FA44: "soleillune"}
EQUIPES = {  # identifiant du jeu -> (nom, adresse de l'équipe)
    "0004000000055D00": ("Pokémon X", 0x8CE1CE8), "0004000000055E00": ("Pokémon Y", 0x8CE1CE8),
    "000400000011C400": ("Rubis Oméga", 0x8CF727C), "000400000011C500": ("Saphir Alpha", 0x8CF727C),
    "0004000000164800": ("Soleil", 0x34195E10), "0004000000175E00": ("Lune", 0x34195E10),
    "00040000001B5000": ("Ultra-Soleil", 0x33F7FA44), "00040000001B5100": ("Ultra-Lune", 0x33F7FA44)}
VERDICTS = ((20, "good", "Bons", "Good"), (11, "medium", "Moyens", "Average"), (0, "low", "Faibles", "Low"))
PAUSE_DEMARRAGE = 6   # secondes sans lecture après un (re)démarrage du jeu


class Attendre(Exception):
    """Lecture impossible pour l'instant : on réessaie plus tard."""


# ------------------------------------------------------------ Journal de Citra
class Journal:
    """Dit quel jeu tourne et interdit la lecture pendant qu'il démarre (sinon Citra plante)."""
    DEBUT, CHARGE = b"GMainWindow::BootGame:", b"ParseKernelCaps"
    LIGNE = re.compile(rb"^\[\s*(\d+\.\d+)\]")
    TITRE = re.compile(rb"for title ([0-9A-Fa-f]{16})")

    def __init__(self, chemin):
        self.chemin = Path(chemin)
        self._vider()

    def _vider(self):
        self.position, self.reste = 0, b""
        self.demarrage = self.dernier = self.titre = None
        self.charge = False

    def suivre(self):
        try:
            with open(self.chemin, "rb") as f:
                fin = f.seek(0, 2)
                if fin < self.position:      # Citra relancé : nouveau journal
                    self._vider()
                f.seek(self.position)
                texte = self.reste + f.read(fin - self.position)
                self.position = fin
        except OSError:
            raise Attendre("journal de Citra introuvable")
        *lignes, self.reste = texte.split(b"\n")
        for ligne in lignes + ([self.reste] if self.DEBUT in self.reste else []):
            m = self.LIGNE.match(ligne)
            if m:
                self.dernier = float(m[1])
            if self.DEBUT in ligne:
                t = self.TITRE.search(ligne)
                if t:
                    self.titre = t[1].decode().upper()
                if b"Citra starting" in ligne or self.demarrage is None:
                    self.demarrage, self.charge = self.dernier or 0.0, False
            elif self.CHARGE in ligne:
                self.charge = True

    def verifier(self):
        self.suivre()
        if self.demarrage is None or not self.charge or self.dernier - self.demarrage < PAUSE_DEMARRAGE:
            raise Attendre("le jeu démarre")


# ------------------------------------------------------------ Mémoire de Citra
class Citra:
    def __init__(self, journal, port=45987):
        self.journal, self.adresse = journal, ("127.0.0.1", port)
        self.prise = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.prise.settimeout(1)

    def lire(self, adresse, taille):
        sortie = b""
        while len(sortie) < taille:
            self.journal.verifier()          # avant CHAQUE demande
            n, numero = min(32, taille - len(sortie)), random.getrandbits(32)
            try:
                self.prise.sendto(struct.pack("<6I", 1, numero, 1, 8, adresse + len(sortie), n), self.adresse)
                while True:
                    r = self.prise.recv(2048)
                    if len(r) >= 16 and struct.unpack_from("<I", r, 4)[0] == numero:
                        break
            except OSError:
                raise Attendre("Citra ne répond pas")
            if len(r) != 16 + n:
                raise Attendre("lecture refusée par Citra")
            sortie += r[16:]
        return sortie


ORDRES = list(itertools.permutations(range(4)))


def crypter(d, g):
    o = bytearray(d)
    for i in range(0, len(o) - 1, 2):
        g = (g * 0x41C64E6D + 0x6073) & 0xFFFFFFFF
        o[i] ^= (g >> 16) & 255
        o[i + 1] ^= g >> 24
    return bytes(o)


def stats_ok(s):
    pv, pvmax = struct.unpack_from("<HH", s, 8)
    return 1 <= s[4] <= 100 and 0 < pvmax <= 999 and pv <= pvmax


def lire_equipe(citra, base):
    """Pokémon de l'équipe : dict(nom, espece, niveau, pvmax, ivs). Fiche en cours d'écriture : Attendre."""
    equipe = []
    for i in range(6):
        a = base + 484 * i
        tete = citra.lire(a, 8)
        ec, _, somme = struct.unpack("<IHH", tete)
        if not ec:
            continue
        brut, stats = citra.lire(a + 8, 224), citra.lire(a + 344, 22)
        juste = lambda b: sum(struct.unpack("<112H", b)) & 0xFFFF == somme
        corps = crypter(brut, ec)
        if not juste(corps):
            corps = brut                     # le jeu laisse parfois la fiche en clair (menus, fin de combat)
        clair = crypter(stats, ec)
        clair = clair if stats_ok(clair) else stats
        if not juste(corps) or not stats_ok(clair):
            raise Attendre("fiche en cours d'écriture")
        blocs = [b""] * 4
        for place, bloc in enumerate(ORDRES[((ec >> 13) & 31) % 24]):
            blocs[bloc] = corps[place * 56:place * 56 + 56]
        d = tete + b"".join(blocs)
        iv, = struct.unpack_from("<I", d, 0x74)
        if iv >> 30 & 1:                     # œuf
            continue
        equipe.append(dict(espece=struct.unpack_from("<H", d, 8)[0], niveau=clair[4],
                           pvmax=struct.unpack_from("<H", clair, 10)[0],
                           nom=d[0x40:0x58].decode("utf-16-le", "replace").split("\0")[0],
                           ivs=[(iv >> 5 * k) & 31 for k in range(6)]))
    return equipe


def choisir(equipe, mon):
    """Fiche du Pokémon que le tracker montre en jeu (PV max, puis niveau, puis nom)."""
    if not equipe:
        raise Attendre("équipe vide")
    nom = mon["name"].lower()
    def points(p):
        return (4 * (p["pvmax"] == mon["maxhp"]) + 2 * (p["niveau"] == mon["level"])
                + 3 * bool(p["nom"] and p["nom"].lower() in nom))
    meilleur = max(equipe, key=points)       # égalité : le premier de l'équipe
    if points(meilleur) < 2:
        raise Attendre("Pokémon en jeu pas encore dans l'équipe lue")
    return meilleur


# ------------------------------------------------------------ Sortie pour OBS
def ecrire(donnees, chemin=SORTIE):
    tmp = Path(chemin).with_suffix(".tmp")
    tmp.write_text(json.dumps(donnees, ensure_ascii=False), encoding="utf-8")
    for _ in range(20):
        try:
            os.replace(tmp, chemin)
            return
        except PermissionError:              # OBS est en train de lire le fichier
            time.sleep(0.05)


def resultat(runs, pokemon="", espece=None, niveau=None, ivs=None):
    r = {"schema": 3, "ts": int(time.time() * 1000), "source": "iv-3ds", "attempts": runs,
         "pokemon": pokemon, "iv_moyen": "–", "exact": True}
    if ivs:
        m = round(sum(ivs) / 6, 1)
        _, v, fr, en = next(x for x in VERDICTS if m >= x[0])
        r.update(pokemon_id=espece, level=niveau, iv_moyen=m, iv_min=m, iv_max=m, verdict=v,
                 verdict_label={"fr": fr, "en": en},
                 ivs=dict(zip(("hp", "atk", "def", "spe", "spa", "spd"), ivs)))
    return r


class Suivi:
    """Décide quand relire : début et fin de combat, Pokémon en jeu différent, nouvelle seed."""
    def __init__(self, citra, journal, chemin=SORTIE, dire=print):
        self.citra, self.journal, self.chemin, self.dire = citra, journal, chemin, dire
        self.seed = self.combat = self.nom = self.runs = None
        self.raison, self.actuel = None, None

    def tour(self, etat):
        seed, mon, combat = etat.get("seed"), etat.get("mon"), etat.get("enemy") is not None
        numero = int(seed) if str(seed or "").isdigit() else 0
        runs = max(numero, int(etat.get("runs") or 0) + 1)   # même calcul que le tracker
        if seed != self.seed or self.actuel is None:
            self.seed, self.nom, self.combat, self.raison = seed, None, False, None
            self._publier(resultat(runs))
            self.dire(f"Run {runs} : en attente du Pokémon")
        elif runs != self.runs and etat.get("ko") is None:
            self._publier(dict(self.actuel, attempts=runs))
        self.runs = runs
        if etat.get("citra_off") or not mon:
            return
        if combat != self.combat:
            self.raison = "début de combat" if combat else "fin de combat"
        elif mon["name"] != self.nom:
            self.raison = self.raison or "Pokémon en jeu"
        self.combat, self.nom = combat, mon["name"]
        if not self.raison:
            return
        self.journal.verifier()
        jeu = EQUIPES.get(self.journal.titre)
        if not jeu:
            raise Attendre("jeu non pris en charge")
        p = choisir(lire_equipe(self.citra, jeu[1]), mon)
        self._publier(resultat(self.runs, mon["name"], p["espece"], p["niveau"], p["ivs"]))
        self.dire(f"{time.strftime('%H:%M:%S')}  {self.raison} : {mon['name']}  "
                  f"IV moyens {self.actuel['iv_moyen']} ({self.actuel['verdict_label']['fr']})  Run {self.runs}")
        self.raison = None

    def signe_de_vie(self):
        if self.actuel and DIRECT.with_suffix(".html").is_file():
            jeu = EQUIPES.get(self.journal.titre)
            ecrire(dict(self.actuel, vivant=TOUJOURS, theme=THEMES[jeu[1]] if jeu else "xy"), DIRECT)

    def _publier(self, r):
        ecrire(r, self.chemin)
        self.actuel = r


def trouver_citra():
    if len(sys.argv) > 1:
        return Path(sys.argv[1])
    maison = Path.home()
    for bureau in (maison / "OneDrive" / "Bureau", maison / "OneDrive" / "Desktop", maison / "Desktop"):
        for d in (bureau / "IronMON-FR" / "IronMON FR", bureau / "IronMON FR"):
            if (d / "Emulateur3DS").is_dir():
                return d / "Emulateur3DS"
    sys.exit("Dossier « IronMON FR » introuvable sur le Bureau : indique-le dans « Lancer IV 3DS.bat » (voir README).")


def principal(port_tracker=8765, port_citra=45987):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    journal = Journal(trouver_citra() / "user" / "log" / "citra_log.txt")
    suivi = Suivi(Citra(journal, port_citra), journal)
    ouvrir = urllib.request.build_opener(urllib.request.ProxyHandler({})).open
    print("IV 3DS pour OBS. Laisse cette fenêtre ouverte pendant que tu joues.\n", flush=True)
    dernier, vie = None, 0.0
    try:
        journal.suivre()
    except Attendre:
        pass
    while True:
        message = None
        try:
            with ouvrir(f"http://127.0.0.1:{port_tracker}/state.json", timeout=2) as r:
                etat = json.load(r)
            try:
                suivi.tour(etat)
            except Attendre as e:
                message = f"Attente : {e}"
            if time.monotonic() - vie >= SIGNE_DE_VIE:
                suivi.signe_de_vie()
                vie = time.monotonic()
        except (OSError, ValueError):
            message = "Attente : lance ton jeu 3DS depuis IronMON FR (tracker non détecté)"
        if message and message != dernier:
            print(message, flush=True)
        dernier = message
        time.sleep(0.5)


if __name__ == "__main__":
    try:
        principal(*map(int, os.environ.get("IV3DS_PORTS", "8765,45987").split(",")))
    except KeyboardInterrupt:
        pass
