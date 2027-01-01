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
| `forfragan.html` | Förfrågningar – förmedling mellan privatpersoner, samåkning, affär, bolag och fastighet |
| `kopsalj.html` | Köp & sälj mellan privatpersoner (bilder, max 5, optimerade) |
| `annonser.html` | Annonstavla – erbjudan & eftersökan |
| `tjanster.html` | Tjänster & tips – privattips (snickare, VVS, el …) |
| `faq.html` | Vanliga frågor (FAQPage-strukturerad data) |
| `upprop.html` | 📣 Öppet upprop till Örebro kommun – skriv på (mål 1 000) och kräv svar av politikerna |
| `kontakt.html` | Hitta hit, kontakter, länkar |
| `annons.html` | Enskild annons (lokala annonser via `?id=`) |
| `annons-*.html` | Egen sida per annons i `kopsalj.json` (byggs automatiskt) |
| `bw-admin.html` | 🔐 Adminsida – inte länkad i navigering eller sitemap, lösenord skyddas av Apps Script |

## Bygg & kör

```bash
python3 build_site.py      # bygger om alla sidor
python3 robot.py           # en körning: rot, prunings, logg, bygg
python3 robot.py --loop    # roboten: kör var 30:e minut (ange --interval)
```

GitHub Actions-workflowen `.github/workflows/daily-robot.yml` kör roboten dagligen kl. 03:17 UTC
(04:17 svensk vintertid / 05:17 sommartid) och kan även startas manuellt från fliken Actions.
Den bygger om sajten och skickar ändringar till standardgrenen; GitHub Pages publicerar dem enligt
repoets Pages-inställning. `python3 robot.py --loop` finns fortfarande för en egen server och kör
var 30:e minut så länge processen är igång.

Adminfliken **Logg** har både en byggögonblicksbild och en livehämtning via Apps Script. Liveflödet
kräver engångsinställning; se `upprop-backend/LÄS-MIG.md`. GitHub Actions kör robotskriptet även om
den valfria live-loggkopplingen inte är konfigurerad.

### Robot & logg

* **Sidhållning** – roboten bygger om **hela sajten** varje körning och fyller
  automatiserade sektioner: startsidan (kommande evenemang + nyhetsflöde), Aktiviteter
  (säsong + aktuellt), Affär & bolag (aktuellt), Evenemang (kalender) och
  uppropet (**beslut.json** – nya politiska beslut läggs in med
  `python3 robot.py --add-beslut --titel "..." --beskrivning "..." --kalla URL`,
  valfritt `--vad-sagdes` och `--kommentar`)

* **Import** (`import-kallor.json`) – roboten hämtar nya nyheter via RSS (nyckelord filtrerar
  mot Hampetorp med omnejd) och evenemang via ICS-kalendrar; nytt visas i sektionen
  "Nytt från Hampetorp & omnejd" på startsidan
* **Källsäkrat fast innehåll** (`content_refresh.py`, `site-content.json`) – varje dygn hämtas Hampetorp-sidan från Örebro kommuns officiella webbplats. Endast vitlistade fält kan ändras: kommunens uttryckligen märkta GPS-koordinater samt Servicecenter-telefon/e-post om de går att extrahera entydigt i direkt anslutning till Servicecenter. Kontaktvärden som inte hittas behålls och flaggas för granskning; befintlig text eller kontakt skrivs aldrig över med tomt, tvetydigt eller okänt innehåll. Källa, senaste kontrolltid, status och vid ändring föregående värde sparas i `site-content.json`. Fel och saknade/tvetydiga fält loggas, men stoppar inte övrig robotkörning eller bygget. Mallarna läser dessa värden vid ordinarie bygge; workflowet kör roboten, bygger, committar ändringar och låter Pages publicera från standardgrenen. Befolknings-/arealuppgifter och andra fasta texter utan maskinläsbar, godkänd källa lämnas manuella tills en verifierbar extraktionsregel införs.
* **Underhållsläge vid varje schemalagd/manuell publiceringskörning** – workflowet slår först på `maintenance.json` och väntar tills Pages bekräftat underhållsskärmen. Efter uppdateringsförsöket stängs läget av och den färdiga webbplatsen publiceras. Om uppdateringen misslyckas publiceras inte delvis genererade sidor; underhållsläget stängs ändå av och den senast fungerande versionen ligger kvar. Om själva GitHub Pages-publiceringen misslyckas markeras workflowkörningen som misslyckad för uppföljning.
* **Kvalitetskontroll av webbplatsen** (`site_quality_check.py`) – körs efter bygget och rapporterar brutna interna länkar, trasiga fragment och bilder utan `alt`. Externa länkar provas också som bästa-förmåga; tillfälliga fel och blockeringar visas som varningar i Actions-sammanfattningen. Kontrollen skriver aldrig om eller tar bort innehåll automatiskt.
* **Apps Script-synk** (`.github/workflows/apps-script-sync.yml`) – daglig kontroll av `upprop-backend/UPPROP.gs` mot Apps Script och uppdatering av den befintliga deploymenten endast när källan eller live-deploymenten är inaktuell. Kräver att repoägaren ställer in GitHub Actions-secret `CLASP_CREDENTIALS` och variablerna `CLASP_SCRIPT_ID` och `CLASP_DEPLOYMENT_ID`; se `upprop-backend/LÄS-MIG.md`. Synken är avstängd tills dessa anslutningsvärden är konfigurerade och kör endast från standardgrenen.
* **Förfrågningar och Köp & sälj** – privatpersoner publicerar direkt. Båda får egen delbar länk, och telefonnummer krävs och visas offentligt som klickbar kontakt. E-postadressen är privat som standard för båda; publiceraren kan välja att visa den öppet. Den används också för utgångsmejl och Köp & sälj-frågor via formuläret. Köp & sälj tillåter upp till fem Drive-hostade bilder. Båda tas bort efter sju dagar och ägaren får utgångsmejl. Rättelseförslag förblir lokala utkast och granskas manuellt. Apps Script och Actions-variabel aktiveras via guiden i Admin och `upprop-backend/LÄS-MIG.md`.
* **Källor och kontrolldatum** – faktarutor anger separata kontrolldatum för kartpunkt, Hjälmarens medelarea och Vinöleden. Aktuell färjetidtabell/störning visas endast via Trafikverkets officiella sida och karta. Badvattenprover länkas direkt till Havs- och vattenmyndigheten; äldre resultat dupliceras inte som aktuella.
* **Evenemang** – sortering, borttag 3 dagar efter passerat datum
* **Köp & sälj** – varje annons tas bort efter **7 dagar**; äldre manuella poster markerade sålda får tas bort tidigare (3 dagar efter markeringen)
  (`python3 robot.py --mark-sold --titel "..."`); varje annons får en egen sida
* **Logg** (`logg.py` + `log/`): dagens **3 filer** (`info-`, `varning-`, `fel-ÅÅÅÅ-MM-DD.log`)
  ligger direkt i `log/`, arkiv i `log/arkiv/` i **7 dagar** sedan raderat,
  `log/fel-samlad.log` = ej åtgärdade fel (rensas automatiskt när felet åtgärdas)

### Bilder & lightbox

Alla bilder på sajten öppnas i en lightbox vid klick (pil, Esc eller klick för att stänga).
Köp & sälj-bilder optimeras i webbläsaren (max 1200 px, JPEG ~0.72, max 5 st per annons).
Redigerbara vektororiginal för Hampetorps logotyp och ikon finns i `brand/hampetorp-logo.svg` och `brand/hampetorp-icon.svg`; trycknoteringar finns i `brand/README.md`.

### Upprop & underskrifter (0 kr)

* `upprop.html`: skriv på (mål 1 000, räknare + stapel); inga manuella politikermejl från sidan
* När mejlutskick har aktiverats skickas en sammanfattande uppdatering till politikerna vid 500 underskrifter och sedan var 500:e (kommunstyrelsen som mottagare, övriga i Bcc; inga underskriftsuppgifter delas). Mejlet kompletteras med högst fyra färska, källänkade publiceringar från godkända källor när sådana hittas. Press-tips skickas till NA vid 1 000 och därefter var 500:e underskrift, Aftonbladet vid 2 500, Expressen vid 3 500, P4 Örebro vid 5 000 samt TV4 och SVT vid 10 000. Tipsen sammanfattar uppropets huvudkrav och länk, aldrig namn eller e-postadresser. Utskick är pausade som standard; se `upprop-backend/LÄS-MIG.md`.
* **`upprop-backend/`** (valfritt, gratis): `UPPROP.gs` = Google Apps Script-backend som
  sparar underskrifter globalt och skickar automatiska politikeruppdateringar vid 500 och sedan var 500:e samt press-tips vid angivna milstolpar när skarpa utskick aktiverats. Lägg webbappens URL i
  `UPPROP_ENDPOINT` i `build_site.py`, bygg om och publicera – se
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

* `upprop-backend/UPPROP.gs` – global uppropsräknare, automatiska uppdateringar till politikerna,
  testmejl och sociala medier (Bluesky, Mastodon, Facebook, Instagram, X). Mejlen är pausade
  som standard; testmejl går endast till adminens registrerade adress. Adminlösenordet skapas
  och återställs säkert via Google Apps Script. Se `upprop-backend/LÄS-MIG.md`.
* I `bw-admin.html` → **Google Apps Script**: klistra in webb-appens URL, anslut och
  skicka **testmail till dig själv**. Välj testläge eller aktivera skarpa mejl direkt i adminpanelen.
* Sociala konton kopplas i adminpanelen – tokens sparas hos Google, aldrig i källkoden
* `server.py` + `mejl.py` är nu **valfria** (förhandsvisning/lokalt) och kan tas bort
* Manuella utskick till politikerna är avstängda överallt. Endast testmejl till adminens registrerade adress kan skickas manuellt.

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
5. Den publicerade sajten ligger på `https://tokke2.github.io/Hampetorp/`. Vid egen domän, ändra
   `DOMÄN` i `build_site.py` och konfigurera **Settings → Pages → Custom domain**

## Anmärkningar

* Sidorna är statiska med **inbäddade foton/styles** och lokala SVG-filer för logotyp/ikon (fungerar offline när alla lokala filer följer med och på Pages).
* Uppropet har riktig backend i JavaScript (`upprop-backend/UPPROP.gs`, se `LÄS-MIG.md`);
  K&S-annonser och evenemang hanteras lokalt via adminpanelen.
* Adminlösenord finns inte i HTML eller källkod. Första installationen och återställning
  kräver ägarens engångsnyckel/e-post i Google Apps Script; se `upprop-backend/LÄS-MIG.md`.
* Loggar och körsdata (`log/`) är ignorerade av git via `.gitignore`.
