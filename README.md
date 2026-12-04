# Busbuddy

Avgångstavla för bussarna mellan hållplatserna kring Sandudden/Träkvista (Ekerö) och Brommaplan. Kan delas med grannar – var och en väljer sina hållplatser.

- **Till Brommaplan:** en gemensam lista i tidsordning med avgångar från ens utresehållplatser, med etikett "från …". Bussar som har Brommaplan som slutstation eller går via Brommaplan (samma tur avgår senare därifrån) visas. En buss som stannar vid flera hållplatser visas vid den första i prioritetsordning. Med gångtid hemifrån per hållplats (inställning) visas "Gå HH:MM", "Gå nu", "Spring" eller "Hinner inte". Gångtiderna följer inte med i delningslänken.
- **Hemresa → Härifrån:** använder mobilens GPS och SL:s reseplanerare (alla färdmedel, promenad inräknad) till de ordinarie hemhållplatserna. Visar när man ska gå, restid och hemma-tid, vilken resa som är sista smidiga och varnar när nästa resa innebär väntan till morgonen. Väljs automatiskt efter kl 20.
- **Hem från Brommaplan:** bussar som stannar vid någon av ens hemresehållplatser. Bussen visas med den första hållplatsen i prioritetsordning som den passerar, och ankomsttiden dit. Hållplatser markerade som reserv visas under "Reservalternativ". Vilka linjer som gäller räknas ut från SL:s realtidsdata (samma linje och tur-id vid Brommaplan och vid hållplatsen); restiderna lärs in för turer som ligger för långt fram.
- **Hinner gå / Spring / Hinner inte:** utgår från gångtiden från tunnelbanan till bussen på Brommaplan (inställning, förval 4 min; springa = halva tiden).
- **Skjuts:** tryck på Skjuts vid en avgång hem. WhatsApp öppnas med ett färdigt meddelande med linje, avgångstid och upphämtningstid vid hållplatsen man kliver av vid.
- **Karta:** tryck på en buss för att se var den är just nu (uppdateras var 10:e sekund). Fungerar för hållplatser i Ekerö och vid Brommaplan.
- **Inställningar (⚙️):** hållplatser för utresa och hemresa i prioritetsordning, reservhållplatser, gångtid, namn och WhatsApp-nummer. Allt sparas bara i telefonen.
- **Dela:** knappen i inställningarna skapar en länk (`?s=…`) med samma hållplatser och gångtid, men utan namn och nummer.
- **Självuppdatering:** sidan laddar om sig själv när en ny version har publicerats.

Förval: utresa Sanduddens vägskäl, Träkvista, Träkvista idrottsplats; hemresa samma tre plus Ekvägen som reserv. SL-id: Sandudden 3080, Sanduddens vägskäl 3081, Träkvista 3065, Träkvista idrottsplats 3069, Ekvägen 3047, Brommaplan 9109.

Data i realtid från SL:s öppna API (SL Transport, via Trafiklab). Ingen nyckel krävs för avgångarna.

**Kartan** kräver två gratisnycklar från Trafiklab (samma projekt):
- *GTFS Regional Realtime* → miljövariabeln `TRAFIKLAB_RT_KEY` i Cloudflare Pages (Settings → Variables and Secrets, typ Secret). Används av `functions/api/vehicle.js`, som hämtar bussarnas GPS-positioner och cachar dem 15 s.
- *GTFS Regional Static* → GitHub-hemligheten `TRAFIKLAB_STATIC_KEY` (Settings → Secrets and variables → Actions). Används av `.github/workflows/trip-index.yml`, som varje morgon bygger ett tur-index ur SL:s tidtabell (`scripts/build_trip_index.py`) och lägger det på grenen `data`. Indexet kopplar linje + avgångstid vid hållplatsen till rätt buss, eftersom SL:s avgångs-API och GPS-flödet använder olika id:n.

Felsökning: `https://busbuddy.pages.dev/api/vehicle?debug=1` visar några fordon ur GPS-flödet.
Publiceras på https://busbuddy.pages.dev (Cloudflare Pages) från grenen `main`. Den gamla adressen carlhedin-droid.github.io/ridebuddy/ skickar vidare dit och tar med sparade inställningar.
