# Prières — API d'horaires de prière auto-hébergée

Horaires **calculés sur ton serveur** (calcul astronomique) : aucun service
extérieur, aucune clé, fonctionne même sans Internet.

```
prieres/
├── compose.yaml        stack Docker (construit l'image localement)
├── Dockerfile
├── requirements.txt    FastAPI, Uvicorn, hijridate (date hégirienne)
└── app/
    ├── prayertimes.py  moteur de calcul (méthodes, Asr, hautes latitudes, fuseau)
    ├── main.py         API FastAPI
    └── kiosk.html      page plein écran pour l'écran du serveur
```

## Lancer

1. Remplis la section **Prières** de `global.env` (ville, coordonnées, méthode).
2. `./pixobordj.sh setup && ./pixobordj.sh up prieres`
3. Ouvre `http://192.168.1.30:8090`

## Routes

| Route | Contenu |
|---|---|
| `/` | page plein écran : heure, dates, prochaine prière + compte à rebours |
| `/api/today` | horaires du jour, date hégirienne, prochaine prière |
| `/api/next` | prochaine prière seulement |
| `/api/day/2026-11-13` | horaires d'un jour |
| `/api/month/2026/11` | horaires d'un mois (pour imprimer un calendrier) |
| `/api/config` | réglages utilisés |
| `/docs` | documentation interactive, pour tester chaque route |

Exemple de `/api/today` (raccourci) :

```json
{
  "date": "2026-11-13",
  "date_text": "vendredi 13 novembre 2026",
  "hijri": { "text": "3 Joumada ath-thania 1448", "day": 3, "month": 6, "year": 1448 },
  "timings": { "fajr": "06:44", "sunrise": "07:56", "dhuhr": "12:35",
               "asr": "14:50", "maghrib": "17:13", "isha": "18:25" },
  "next": { "name": "asr", "label": "Asr", "label_ar": "العصر",
            "time": "14:50", "in_minutes": 21, "in_text": "21 min" }
}
```

## Coller aux horaires de ta mosquée

1. Choisis la méthode : `PRAYER_METHOD=UOIF` (12°, la plus courante en France)
   ou `MWL` (18°/17°). Demande à ta mosquée laquelle elle suit.
2. Compare quelques jours avec le calendrier de la mosquée.
3. Corrige les écarts constants avec `PRAYER_TUNE`, en minutes :
   `PRAYER_TUNE=dhuhr:5,maghrib:3`
4. `./pixobordj.sh up prieres`

Chaque ajustement ne touche que sa prière (ajouter 3 min à Maghrib ne décale pas Isha).

La date hégirienne suit le calendrier Umm al-Qura. Si ta mosquée a un jour
d'écart (observation de la lune), mets `HIJRI_OFFSET=-1` ou `1`.

## Modifier le code

Après une modification dans `app/` : `./pixobordj.sh update prieres`
(reconstruit l'image et relance le conteneur).

Le calcul a été vérifié contre la bibliothèque de référence `adhanpy`
(Paris, UOIF et MWL, été comme hiver, changements d'heure) : écart maximal
d'1 minute, dû à l'arrondi.
