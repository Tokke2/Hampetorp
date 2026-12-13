# Hampetorp – översiktssida

En statisk webbplats för **Hampetorp** vid Hjälmarens södra strand i Örebro kommun:
vad som finns att göra, evenemang, affär & bolag, förfrågningar, köp & sälj,
tjänstetips, FAQ – plus en hemlig admin-sida med besöksstatistik.

## Sidor

| Fil | Innehåll |
|---|---|
| `index.html` | Hem – översikt, snabbfakta, höjdpunkter |
| `aktiviteter.html` | Vad som finns att göra + närområdet |
| `evenemang.html` | Evenemang & tillställningar (kalender + inlämning) |
| `foretag.html` | Affär & bolag – katalog, lokaler, etablering |
| `forfragan.html` | Förfrågningar – medhandling, affär, bolag, fastighet |
| `kopsalj.html` | Köp & sälj mellan privatpersoner (bilder, max 5, optimerade) |
| `annonser.html` | Annonstavla – erbjudan & eftersökan |
| `tjanster.html` | Tjänster & tips – privattips (snickare, VVS, el …) |
| `faq.html` | Vanliga frågor (FAQPage-strukturerad data) |
| `upprop.html` | 📣 Öppet upprop till Örebro kommun – skriv på (mål 1 000), kräv svar av politikerna, NA-tipset |
| `kontakt.html` | Hitta hit, kontakter, länkar |
| `annons.html` | Enskild annons (lokala annonser via `?id=`) |
| `annons-*.html` | Egen sida per annons i `kopsalj.json` (byggs automatiskt) |
| `bw-admin.html` | 🔐 Hemlig admin (besöksstatistik, systemstatus, fellogg) – kod: `bw-admin` |

## Bygg & kör

```bash
python3 build_site.py      # bygger om alla sidor
python3 robot.py           # en körning: rot, prunings, logg, bygg
python3 robot.py --loop    # roboten: kör var 30:e minut (ange --interval)
```

### Robot & logg

* **Sidhållning** – roboten bygger om **hela sajten** varje körning och fyller
  automata sektioner: startsidan (kommande evenemang + nyhetsflöde), Aktiviteter
  (säsong + aktuellt), Affär & bolag (aktuellt), Evenemang (kalender) och
  uppropet (**beslut.json** – nya politiska beslut läggs in med
  `python3 robot.py --add-beslut --titel "..." --beskrivning "..." --kalla URL`,
  valfritt `--vad-sagdes` och `--kommentar`)

* **Import** (`import-kallor.json`) – roboten hämtar nya nyheter via RSS (nyckelord filtrerar
  mot Hampetorp med omnejd) och evenemang via ICS-kalendrar; nytt visas i sektionen
  "Nytt från Hampetorp & omnejd" på startsidan
* **Evenemang** – sortering, borttag 3 dagar efter passerat datum
* **Köp & sälj** – osåld: påminnelse på e-post efter **7 dagar**, bort efter **14 dagar**;
  såld (markerad av skaparen): bort **3 dagar** efter markeringen
  (`python3 robot.py --mark-sold --titel "..."`); varje annons får en egen sida
* **Logg** (`logg.py` + `log/`): dagens **3 filer** (`info-`, `varning-`, `fel-ÅÅÅÅ-MM-DD.log`)
  ligger direkt i `log/`, arkiv i `log/arkiv/` i **7 dagar** sedan raderat,
  `log/fel-samlad.log` = ej åtgärdade fel (rensas automatiskt när felet åtgärdas)

### Bilder & lightbox

Alla bilder på sajten öppnas i en lightbox vid klick (pil, Esc eller klick för att stänga).
Köp & sälj-bilder optimeras i webbläsaren (max 1200 px, JPEG ~0.72, max 5 st per annons).

### Upprop & underskrifter (0 kr)

* `upprop.html`: skriv på (mål 1 000, räknare + stapel), kräv-svar-knappar till
  `kommunstyrelsen@orebro.se` och `kommun@orebro.se` (färdigt kravbrev via e-post-appen)
* Vid 1 000: automatiskt tips till NA på `nyhet@na.se`
* **`upprop-backend/`** (valfritt, gratis): `UPPROP.gs` = Google Apps Script-backend som
  sparar underskrifter globalt och skickar NA-tipset + veckovisa krav till politikerna.
  Klistra in webb-appens URL som `ENDPOINT` i upprop-skriptet i `build_site.py` – se
  `upprop-backend/LÄS-MIG.md`. **Inga kostnader någonstans.**

## SEO & AI

* Canonical-URL, Open Graph, Twitter-kort och JSON-LD (WebSite, TouristAttraction, FAQPage,
  Event, Product, BreadcrumbList) på respektive sida
* `sitemap.xml` och `llms.txt` skrivs om vid varje bygge (innehåller fakta, sidlista och aktuella annonser)
* `robots.txt` uttryckligen välkomnar AI-krawlare (GPTBot, ClaudeBot, PerplexityBot, m.fl.)
* **Ärligt förbehåll:** nr 1 på Google kan ingen lova – men allt tekniskt är på plats
  (snabba statiska sidor, ren semantik, strukturerad data, sitemap). Innehåll och
  länkar inifrån regionen avgör resten.

### Datafiler

* `evenemang.json` – kalenderns evenemang
* `kopsalj.json` – köp & sälj-annonser (ägare, e-post, såld-datum)

## Backend – allt i JavaScript (Google Apps Script,0 kr)

* `upprop-backend/UPPROP.gs` – hela bakänden: global uppropsräknare, auto-tips till NA
  vid1000, kravbrev till KS+KF+**alla ledamöter i bcc**, testmail och sociala medier
  (Bluesky, Mastodon, Facebook, Instagram, X). Deploy-anvisning: `upprop-backend/LÄS-MIG.md`
* I `bw-admin.html` → **Google Apps Script**: klistra in webb-appens URL, anslut och
  skicka **testmail till dig själv** för att granska layouten innan skarpt skick
* Sociala konton kopplas i adminpanelen – tokens sparas hos Google, aldrig i källkoden
* `server.py` + `mejl.py` är nu **valfria** (förhandsvisning/lokalt) och kan tas bort
* `python3 robot.py --skicka-krav` – kravbrevet via SMTP (`smtp.json` fylls i manuellt
  om roboten ska skicka; annars går kravet via knapparna på uppropssidan)

## Publicering på GitHub Pages

1. Skapa ett repo på github.com (t.ex. `hampetorp`) – **tomt**, utan README/licitation
2. Pusha allt (zippen innehåller `.git` med full historik):
   ```bash
   git remote add origin https://github.com/DITT-NAMN/hampetorp.git
   git push -u origin main
   ```
   *Eller* ladda upp filerna via webben: **Code → Download ZIP**-mappen →
   github.com → **Add file → Upload files** (välj allt **utom** `.git`)
3. I repot: **Settings → Pages → Source: GitHub Actions**
4. Vänta på workflow:n **"Build och deploy till GitHub Pages"** – sedan är sajten live på
   `https://DITT-NAMN.github.io/hampetorp/`
5. Byt ut `hampetorp.example` mot din riktiga domän (säg till – alla länkar, sitemap och
   robots uppdateras) och lägg till domänen via **Settings → Pages → Custom domain**

## Anmärkningar

* Sidorna är helt statiska med **inbäddade bilder/styles** (fungerar offline och på Pages).
* Uppropet har riktig backend i JavaScript (`upprop-backend/UPPROP.gs`, se `LÄS-MIG.md`);
  K&S-annonser och evenemang hanteras lokalt via adminpanelen.
* **Byt admin-koden** i `build_site.py` (ADMIN-skriptet) innan du publicerar.
* Loggar och körsdata (`log/`) är ignorerade av git via `.gitignore`.
