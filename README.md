# IV 3DS pour OBS

Affiche dans OBS les **IV moyens** de ton Pokémon et ton **nombre de runs** quand tu joues à un IronMON sur 3DS avec [IronMON-FR](https://github.com/Ryuziix-FR/IronMON-FR).

- IV exacts, lus dans le jeu au début et à la fin de chaque combat, et quand tu changes de Pokémon.
- Numéro de run identique à celui du tracker. Une nouvelle seed remet les IV à « – ».
- Les IV de l'adversaire ne sont jamais affichés.
- Le programme lit seulement : il ne modifie ni le jeu, ni la sauvegarde, ni IronMON-FR.

## Ce qu'il te faut

- Windows et OBS Studio.
- IronMON-FR, avec un jeu 3DS qui fonctionne déjà. Python est fourni dedans : rien d'autre à installer.

Aucune ROM n'est fournie.

## Installation

1. Sur cette page, clique sur **Code**, puis **Download ZIP**.
2. Extrais tout le ZIP dans un dossier, par exemple sur ton Bureau. Garde tous les fichiers ensemble.
3. Si ton dossier `IronMON FR` n'est pas sur le Bureau : clic droit sur `Lancer IV 3DS.bat`, **Modifier**, puis écris son chemin à la ligne `IRONMON` :

   ```bat
   set "IRONMON=D:\Jeux\IronMON FR"
   ```

## Ajouter les cases dans OBS

À faire une seule fois.

1. Dans **Sources**, clique sur **+**, puis **Navigateur**.
2. Coche **Fichier local** et choisis `IV 3DS - OBS.html`.
3. Mets **560** en largeur et **180** en hauteur, puis valide.
4. Place les cases où tu veux dans ta scène.

## À chaque session

1. Lance ton jeu 3DS depuis IronMON FR.
2. Double-clique sur `Lancer IV 3DS.bat` et laisse la fenêtre ouverte.

La première fois, fais l'essai hors live et sauvegarde ta partie avant.

## Jeux

| Jeu | État |
|---|---|
| Pokémon X | Testé en jeu |
| Pokémon Y | Prévu, pas testé en jeu |
| Rubis Oméga / Saphir Alpha | Prévu, pas testé en jeu |
| Soleil / Lune | Prévu, pas testé en jeu |
| Ultra-Soleil / Ultra-Lune | Prévu, pas testé en jeu |

## En cas de problème

| Ce que tu vois | Que faire |
|---|---|
| Dossier « IronMON FR » introuvable | Indique son chemin dans `Lancer IV 3DS.bat` (étape 3 de l'installation) |
| « Attente : lance ton jeu 3DS… » | Le tracker n'est pas ouvert : lance le jeu depuis IronMON FR |
| « Attente : le jeu démarre » | Normal : la lecture reprend quelques secondes après le démarrage |
| « Attente : Citra ne répond pas » | Vérifie qu'un seul émulateur 3DS est ouvert |
| Les cases restent sur « – » | Il faut un Pokémon dans l'équipe, et la fenêtre du programme ouverte |
| Rien dans OBS | Vérifie que `IV 3DS - OBS.html` est resté dans le même dossier que les autres fichiers |
| Citra plante | Ferme le programme, relance le jeu, puis ouvre une *issue* avec le texte de la fenêtre |

Si tu fermes le programme, les derniers chiffres restent affichés dans OBS.

## Changer les couleurs

Ouvre `IV 3DS - OBS.html` avec le Bloc-notes. Les couleurs sont dans la partie `<style>` : `#1c7fc4` (fond), `#ffc61a` (contour) et `#ffe14d` (chiffres).

## Comment ça marche

- Le tracker d'IronMON-FR indique en local (`127.0.0.1:8765`) le Pokémon en jeu, le combat en cours et la seed.
- Le programme lit l'équipe dans la mémoire de Citra (port 45987), déchiffre les données et calcule la moyenne des 6 IV.
- Citra peut planter si on lit sa mémoire pendant que le jeu redémarre. Le programme surveille donc son journal et suspend la lecture à ce moment-là.
- Le résultat est écrit dans `iv_3ds.json`, lu par la page OBS. Rien n'est envoyé sur Internet ; la page télécharge seulement ses polices chez Google Fonts.

## Crédits

- [IronMON-FR](https://github.com/Ryuziix-FR/IronMON-FR) de Ryuziix : le tracker utilisé, et la découverte du plantage de Citra au redémarrage.
- [Citra-Tracker-v2](https://github.com/kcblack42/Citra-Tracker-v2) de kcblack42 : les adresses mémoire.
- Code écrit avec l'aide de Claude (Anthropic).

Projet de fan gratuit, sans lien avec Nintendo, Creatures Inc. ou GAME FREAK inc.

## Licence

[MIT](LICENSE)
