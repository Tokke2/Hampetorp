# Uppropets backend i JavaScript (Google Apps Script) –0 kr

Allt bakom uppropet och adminpanelen körs som **ren JavaScript** i Google Apps
Script – ingen Python-server behövs. Detta skript skickar kravet till politikerna,
tells NA vid1000 underskrifter, testmail och publicerar till sociala medier.

##1. Skapa skriptet (5 minuter, kräver Google-konto)

1. Gå till <https://script.google.com> → **Nytt skript**
2. Byt namn till `Hampetorp backend`
3. **Radera** allt som står där och klistra in **hela innehållet i `UPPROP.gs`**
4. Klicka i sparen 🖫

##2. Implementera som webb-app

1. högst upp till höger: **Implementera** → **Ny implementation** → typ: **Webb-app**
2. Kör som: **Jag**
3. Vem som har åtkomst: **Alla**
4. Klicka **Implementera** → kopia **webb-appens URL** (slutar med `/exec`)

##3. Klistra in URL:en

* I adminpanelen (`bw-admin.html`) → sektionen **Google Apps Script** → klistra in
  URL:en → **Anslut & testa** → skicka **testmail till dig själv** och granska layouten
* Skicka gärna URL:en till den som sköter sajten, så byggs den också in i uppropets
  publika räknare (annars räknas bara i din webbläsare)

##4. Vad skriptet kan

| Åtgärd | Vad den gör |
|---|---|
| `underskrift` | Global räknare (dubbletter stoppas), auto-tips till NA vid1000 |
| `krav` | Kravbrevet till KS + KF **med alla65 ledamöter i bcc** (1 gång/dag – Gmils kvot) |
| `testmail` | Testmail med sajtens layout till dig själv |
| `social-*` | Koppla/testa/publicera: Bluesky, Mastodon, Facebook, Instagram, X |
| `spara-ledamoter` | `{kod, epost:[...]}` – roboten kan uppdatera ledamöterlistan |

## Bra att veta

* **Kvoter (gratisnivån):** MailApp100 mejl/dag – kravet (67 mottagare) räcker1 gång/dag,
  det skyddas automatiskt. Underskrifter lagras i skriptets egenskaper (inga kalkylark).
* **Ingen annan installning krävs** – inga API-nycklar, inga databaser,0 kr.
* Sociala konton kopplas i adminpanelen; tokens sparas **hos Google** (PropertiesService),
  aldrig i sajtens källkod.
* Den gamla `server.py`/`mejl.py` är nu **valfrit** – de kan tas bort när du vill.
