# Uppropets backend och admininloggning

Google Apps Script sköter den globala underskriftsräknaren, automatiska politikeruppdateringar,
testmejl och sociala medier. Manuella mejl till politikerna är avstängda. Administrationen skyddas av ett eget lösenord som inte
ligger i HTML eller källkoden.

## 1. Uppdatera och driftsätt Apps Script

1. Öppna projektet på <https://script.google.com> och ersätt koden med hela `UPPROP.gs`.
2. Spara. I editorn välj funktionen `authorizeAdminMail`, klicka **Kör** och godkänn
   mejlbehörigheten med Google-kontot som ska stå som avsändare.
3. Välj **Driftsätt → Hantera driftsättningar → Redigera**, välj **Kör som: Jag** och åtkomst
   **Alla**, publicera en ny version och kopiera webbappens `/exec`-URL.

**Utskick är avstängda som standard.** Medan `EXTERNAL_EMAILS_ENABLED` saknas eller inte
är exakt `true` skickas inga kampanjmejl till andra: varken automatiska uppdateringar till politikerna eller press-tips (NA, Aftonbladet, Expressen, P4 Örebro, TV4, SVT). Manuella mejl till politikerna är alltid avstängda. Säkerhetsmejl om lösenordsåterställning skickas bara till den redan registrerade adminadressen och är tillåtna även när kampanjutskick är pausade. Testmejl kan fortfarande skickas,
men endast till den administratörsadress som angavs vid första lösenordsinställningen.

När du har granskat testmejlet och själv vill aktivera utskick, logga in i adminpanelen och
klicka **Aktivera skarpa mejl**. Då skickas en uppdatering till politikerna vid 500 underskrifter och därefter var 500:e (ett samlat mejl per milstolpe, till kommunstyrelsen med kommunfullmäktige och ledamöterna i Bcc). Mejlet visar signaturantalet och frågar efter kostnader, beslutsunderlag, efterfrågan och alternativ för större satsningar, exempelvis Citylinjen. Citylinjen nämns som en fråga, inte som ett verifierat påstående om kostnad eller efterfrågan. Källroboten försöker läsa rubrik, datum, kort beskrivning och länk från Örebro kommuns, Region Örebro läns/Länstrafikens och Citylinjens sitemaps, NA:s RSS samt SVT:s och P4:s sitemaps. Den stöder RSS och Atom, väljer de nyaste träffarna först, kräver lokal koppling i nyhetskällorna och filtrerar bort träffar som nämner Askersund. Den hämtar underlaget när ett testmejl eller milstolpsmejl skapas, tar med högst fyra relevanta publiceringar från de senaste 120 dagarna och cachelagrar resultatet i sex timmar. Saknas eller ändras en feed/sitemap hoppas källan över. Källornas tekniska format och tillgänglighet har inte verifierats från den här miljön. Robotens rubriker och beskrivningar är inte faktakontrollerade; de visas med källa och länk som lästips, inte som belägg eller granskad redigering. Ingen namn- eller e-postlista skickas. Historiska milstolpar före aktivering skickas inte i efterhand. Endast testmejl till adminens registrerade adress kan skickas manuellt. Dessutom skickas NA vid 1 000 och sedan var 500:e, Aftonbladet vid
2 500, Expressen vid 3 500, P4 Örebro vid 5 000 samt TV4 och SVT vid 10 000. Adminaviseringar följer samma skarpa mejllägesinställning. Tipsadresser: `tipsa@aftonbladet.se`, `tipsa@expressen.se`,
`nyheter.orebro@sverigesradio.se`, `nyheterna@tv4.se` och `orebro@svt.se`. Klicka
**Pausa utskick (testläge)** för att stänga av dem igen. Detta styr skriptegenskapen
`EXTERNAL_EMAILS_ENABLED` bakom kulisserna.
Om panelen inte är tillgänglig kan ägaren ändra egenskapen manuellt under
**Projektinställningar → Skriptegenskaper**; värdet måste vara exakt `true` för skarpt läge.

## 2. Daglig automatisk synk och publicering från GitHub (valfritt)

Workflowen `.github/workflows/apps-script-sync.yml` körs dagligen kl. 04:17 UTC på standardgrenen. Den hämtar projektets aktuella källkod med `clasp`, jämför Apps Script-filen som innehåller `BACKEND_VERSION` med `upprop-backend/UPPROP.gs` och uppdaterar den befintliga webbappens deployment bara om källan eller den publicerade versionen är inaktuell. Om det saknas inställningar hoppas körningen över; om projektet eller deployment-ID inte kan identifieras avbryts körningen utan att publicera.

Detta uppdaterar och publicerar kod automatiskt från **standardgrenen**. Mergade ändringar i `UPPROP.gs` kan därför börja köras live vid nästa dagliga synk. Skydda standardgrenen och granska/merga kod före publicering. Efter konfiguration är GitHub-filen källan som gäller: manuella ändringar i Apps Script-editorn skrivs över vid nästa synk, så gör fortsatta kodändringar i repot.

### Engångskonfiguration

1. I Apps Script → **Projektinställningar**, kopiera **Script ID**. Under **Driftsätt → Hantera driftsättningar**, kopiera ID:t för den befintliga webbappens deployment. Använd samma befintliga projekt och deployment som adminsidan redan använder.
2. Aktivera Apps Script API för Google-kontot på <https://script.google.com/home/usersettings>. Kontot som används för `clasp` måste ha redigerings- och driftsättningsrätt till Apps Script-projektet.
3. På en betrodd dator: installera `@google/clasp` och kör `clasp login` med ägarkontot. Lägg hela autentiseringsfilen `~/.clasprc.json` som en **GitHub Actions Secret** med namnet `CLASP_CREDENTIALS`. Den innehåller en OAuth-uppdateringstoken: committa eller klistra aldrig in den i chatten.
4. I GitHub-repot → **Settings → Secrets and variables → Actions → Variables**, skapa `CLASP_SCRIPT_ID` och `CLASP_DEPLOYMENT_ID` med ID:na från steg 1. Lägg inte OAuth-filen i Variables; den ska vara en Secret.
5. Efter att ändringarna har mergats till standardgrenen, kör workflowen **Sync and deploy Apps Script** manuellt en gång från Actions för att kontrollera anslutningen. Därefter görs den dagliga kontrollen automatiskt. Samma deployment-ID och `/exec`-adress behålls.

Om GitHub-kontot inte kan skapa Actions Secrets/Variables behöver en repo-administratör lägga in dem. Dela aldrig OAuth-filen, Script Properties, adminlösenord eller återställningskoder.

## 3. Första besöket: välj eget lösenord

Första lösenordet kan inte skapas av vem som helst som hittar den dolda URL:en. Ägaren
måste först lägga in en engångsnyckel i Apps Script:

1. I Apps Script öppna **Projektinställningar → Skriptegenskaper**.
2. Lägg till `ADMIN_SETUP_KEY` med en lång, slumpmässig engångsnyckel. Skapa den i Bitwarden
   och förvara den tillfälligt i en säker anteckning.
3. Öppna den dolda adminsidan och ange Apps Script-URL:en.
4. Välj **Första besöket – skapa adminlösenord**. Ange engångsnyckeln, din återställningsadress
   och ett nytt lösenord på minst 16 tecken.
5. Låt Bitwarden skapa och spara lösenordet. Webbplatsen sparar bara en saltad hash, aldrig
   själva lösenordet. Engångsnyckeln tas bort automatiskt när installationen lyckas.

Kontrollera att du får aviseringen om att lösenordet skapades. Avsändaren är Google-kontot
som äger Apps Script-projektet.

## 4. Live-loggar från roboten i adminpanelen

Adminflikens **Logg**-vy kan hämta de senaste robotraderna direkt från Apps Script. Loggrader
skickas över HTTPS från den dagliga GitHub Actions-körningen, e-postadresser maskeras före
överföringen och bara den inloggade adminsessionen får läsa dem. Apps Script sparar en liten,
begränsad historik i Script Properties. Den statiska ögonblicksbilden finns kvar som reserv.

Engångskonfiguration:

1. Driftsätt den senaste `UPPROP.gs` som en **ny version av samma webbapp**. Adminpanelen ska visa backendversion `admin-robot-log-v21-email-opt-in-public`.
2. Skapa en slumpmässig nyckel med minst 32 tecken. Lägg den tillfälligt i Apps Script → Projektinställningar → Skriptegenskaper som `ROBOT_LOG_SETUP_KEY`.
3. Kör funktionen `configureRobotLogKey` en gång från Apps Script-editorn. Den lagrar en hash och raderar den tillfälliga klartext-egenskapen.
4. I GitHub-repot: Settings → Secrets and variables → Actions. Skapa hemligheterna `UPPROP_BACKEND_URL` (Apps Script-webbappens `/exec`-URL) och `ROBOT_LOG_KEY` (samma nyckel som nyss användes). Lägg aldrig nyckeln i källkod eller i en commit.
5. Säkerställ att GitHub Actions får skriva innehåll till standardgrenen och att workflow-token får starta en GitHub Pages-build. Workflowen gör en automatisk push till standardgrenen (Pages-inställningarna pekar för närvarande på `main`) och anropar sedan Pages bygg-endpoint. Starta workflowen **Daily site robot** manuellt en gång eller invänta nästa schemalagda körning.
6. Logga in i adminpanelen → fliken **Logg** → **Hämta senaste robotloggen**.

Om Actions-hemligheterna inte är satta publiceras webbplatsen ändå enligt robotschemat, men live-loggen
kan inte hämtas; byggögonblicksbilden visas fortfarande. Om du byter nyckel behöver du sätta en ny
tillfällig `ROBOT_LOG_SETUP_KEY`, köra konfigurationsfunktionen igen och uppdatera GitHub-hemligheten.

## 5. Inloggning, rotation och återställning

- Lösenordet måste bytas efter **60 dagar (ungefär varannan månad)**. Inloggning kräver då lösenordsbyte innan admin
  öppnas. En session gäller högst 8 timmar.
- Vid lösenordsbyte skickas en avisering till återställningsadressen. Fem felaktiga
  inloggningsförsök låser inloggningen i 15 minuter.
- **Glömt lösenord?** Välj den länken på adminsidan. En slumpmässig engångskod skickas till
  den registrerade adminadressen och gäller i 15 minuter; använd den för att själv välja ett
  nytt lösenord på minst 16 tecken. Detta säkerhetsmejl fungerar även när övriga utskick är
  pausade, utan att kampanjmejl aktiveras. Driftsätt backendversion `admin-robot-log-v21-email-opt-in-public` först.
- Den här chatten kan inte komma åt ditt Google-konto, se lösenord eller återställa det åt dig.
  Jag kan däremot guida dig genom återställningen här; koden ska bara komma till din egen
  återställningsadress och ska aldrig klistras in i chatten.

## Publika förfrågningar med sju dagars livstid

Privatpersoner publicerar själva förfrågningar och Köp & sälj-annonser direkt via Apps Script.
Varje inlägg får en egen delbar länk (`forfragan.html?id=…` respektive `annons.html?id=…`).
E-postadressen är privat som standard för båda typerna av inlägg; publiceraren kan frivilligt
välja att visa den öppet med en separat kryssruta. Den används för utgångsmejl och, på Köp & sälj,
för köparfrågor via formuläret. Telefonnummer krävs och visas offentligt som klickbar ringlänk på
båda inläggstyperna. Annonser kan ha upp till fem
optimerade foton som lagras i ägarens Google Drive och delas med offentlig läsbehörighet så länge
annonsen finns. Båda inläggstyperna blir otillgängliga efter sju dagar. Den timvisa tidsstyrda
uppgiften skickar utgångsmejl och raderar datan samt annonsbilderna. Misslyckade mejl/bildraderingar
försöks igen nästa timme. Rättelseförslag fortsätter att vara lokala utkast för manuell granskning.

**Aktivera från Adminpanelen – steg för steg:**

1. I Adminpanelen öppna **Steg-för-steg: aktivera självpublicering och Apps Script**. Där finns
   direktlänkar till <https://script.google.com/home>, Apps Script-synken, Actions-variablerna och
   Daily site robot.
2. Välj Hampetorps befintliga Apps Script-projekt. Säkerställ att den nya `UPPROP.gs`-versionen
   är driftsatt. Om GitHub-synken är konfigurerad, kör arbetsflödet **Sync and deploy Apps Script**
   på `main`; annars uppdatera befintlig webbappsdeployment.
3. I Apps Script-editorn kör `authorizePublicRequestExpiry` manuellt som projektägare och godkänn
   mejl-, Drive- och tidsstyrd triggerbehörighet. Detta skapar en körning varje timme.
4. Kopiera befintlig publika `/exec`-URL och klistra in den i Adminpanelens Apps Script-URL-fält.
5. Öppna GitHub **Settings → Secrets and variables → Actions → Variables** och skapa `UPPROP_ENDPOINT`
   med samma `/exec`-URL. Nästa körning av **Daily site robot** bygger om sajten; kör den manuellt
   från `main` om du vill aktivera funktionen direkt.
6. Testa en förfrågan och en Köp & sälj-annons. Kontrollera deras unika länkar, att utgångsdatum
   visas och att ägarmejlet är privat på annonsen. Använd e-postadresser du själv kontrollerar.

Publicering begränsas till en post per e-postadress och dygn, ett honeypotfält och högst 40 aktiva
poster per typ. Annonsbeskrivning är högst 2 000 tecken och bilduppladdning begränsas till fem
optimerade JPEG-bilder. Detta är grundskydd, inte fullständig spamfiltrering.

## 6. Anslut den publika uppropsräknaren

För att besökares underskrifter ska sparas globalt:

1. Lägg webbappens URL i `UPPROP_ENDPOINT` högst upp i `build_site.py`.
2. Kör `python3 build_site.py` och publicera den uppdaterade sajten.

Utan detta sparas underskrifter bara lokalt i respektive besökares webbläsare.

## Funktioner

| Åtgärd | Funktion |
|---|---|
| `underskrift` | Global räknare; stoppar dubbletter. Skickar politikeruppdatering vid 500 underskrifter och därefter var 500:e till kommunstyrelsen samt kommunfullmäktige/ledamöterna i Bcc (utan namn eller e-postuppgifter från signerare). Skickar NA-tips vid 1 000 och därefter var 500:e, Aftonbladet vid 2 500, Expressen vid 3 500, P4 Örebro vid 5 000 och TV4/SVT vid 10 000. Press-tipsen sammanfattar uppropets huvudönskemål, förklarar att vi menar att behoven delas av de flesta landsbygdsorter och innehåller en länk, men inga namn eller e-postadresser. |
| `krav` | Avstängd: endpointen avvisar manuella mejl till politikerna. |
| `testmail` | Förhandsvisar politikeruppdateringen vid 500 eller press-tips till NA, Aftonbladet, Expressen, P4 Örebro, TV4 och SVT med samma HTML-mall och meddelandetext som skarpa utskick, endast till adminens registrerade adress. Ingen kravbrevsmall kan skickas manuellt. Ämnet får prefixet `TEST`. |
| `social-*` | Ansluter, testar och publicerar till Bluesky, Mastodon, Facebook, Instagram och X. |

Google Apps Script har sändningskvoter. Kontrollera aktuella gränser i Google-kontot innan
regelbundna utskick. Sociala kontouppgifter sparas i Apps Script och ska inte läggas i
källkoden.
