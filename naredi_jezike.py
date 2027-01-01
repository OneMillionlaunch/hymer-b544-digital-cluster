#!/usr/bin/env python3
"""it/de/fr/es.html iz index.html. Ob spremembi angleške strani popravi še pare spodaj (angleško|italijansko) in
prevodi_de_fr_es.txt (isti vrstni red, # = začetek angleškega besedila za nadzor) in zaženi znova: python3 naredi_jezike.py"""
import json, re, subprocess
VIR = open("index.html", encoding="utf8").read()
P = """
lang="en"><head>|lang="it"><head>
<title>Camper Cluster – digital cluster for classic motorhomes|<title>Camper Cluster – quadro strumenti digitale per camper d'epoca
A digital instrument cluster that fits the original dashboard opening of classic motorhomes on the Fiat Ducato 280 / 290. Pre-order from the first batch.|Un quadro strumenti digitale che entra nell'apertura originale del cruscotto dei camper d'epoca su Fiat Ducato 280 / 290. Preordina dalla prima serie.
Camper Cluster – a digital cluster for your classic motorhome|Camper Cluster – un quadro digitale per il tuo camper d'epoca
Fits the original opening and the original plugs. Pre-order from the first batch.|Entra nell'apertura originale e usa i connettori originali. Preordina dalla prima serie.
rel="canonical" href="https://camper-cluster.eu/"|rel="canonical" href="https://camper-cluster.eu/it"
og:url" content="https://camper-cluster.eu/"|og:url" content="https://camper-cluster.eu/it"
>Themes and navigation</a>|>Temi e navigatore</a>
>Functions</a>|>Funzioni</a>
>Fit</a>|>Compatibilità</a>
>Model kit</a>|>Modellino</a>
>Pre-order</a>|>Preordina</a>
<h1>A digital cluster for your classic motorhome|<h1>Un quadro digitale per il tuo camper d'epoca
It fits the original opening, takes the original plugs, and adds navigation, camp and service pages to a 1990s dashboard.|Entra nell'apertura originale, usa i connettori originali e porta navigatore, pagina sosta e pagina manutenzione su un cruscotto degli anni '90.
>Pre-order yours<|>Preordina il tuo<
>Watch the video<|>Guarda il video<
Illustration of a cream 1991 Hymer B544 motorhome|Illustrazione di un camper Hymer B544 del 1991 color crema
No cutting of the original wiring|Nessun taglio all'impianto originale
Prototype driven in a 1991 B544|Prototipo provato su strada su un B544 del 1991
Same dashboard, 35 years newer|Stesso cruscotto, 35 anni più giovane
Drag the handle to swap the old cluster for the new one.|Trascina il cursore per passare dal vecchio quadro al nuovo.
Original analogue cluster in the dashboard|Quadro analogico originale nel cruscotto
Digital cluster in the same dashboard|Quadro digitale nello stesso cruscotto
>Now</b>|>Oggi</b>
Compare old and new cluster|Confronta il vecchio e il nuovo quadro
Real dashboard, with the final 12.3″ version visualised in place.|Cruscotto reale, con la versione definitiva da 12,3″ inserita al computer.
See how it goes together|Guarda come si monta
Old cluster out, new one in, and everything behind the display. 69 seconds, no sound.|Fuori il vecchio quadro, dentro il nuovo, e tutto quello che c'è dietro lo schermo. 69 secondi, senza audio.
<h2>Ten themes|<h2>Dieci temi
Pick the look you like and change it at any time.|Scegli l'aspetto che ti piace e cambialo quando vuoi.
alt="Retro theme"|alt="Tema Retrò"
>Retro</button>|>Retrò</button>
>Original 1991</button>|>Originale 1991</button>
>Deep 3D</button>|>Profondità 3D</button>
>Motorhome</button>|>Camper</button>
>Horizontal sweep</button>|>Arco orizzontale</button>
>Centre gauge</button>|>Strumento centrale</button>
>Rev ribbon</button>|>Nastro dei giri</button>
>Open arcs</button>|>Archi aperti</button>
>Minimal digital</button>|>Digitale minimale</button>
>Retro VFD</button>|>VFD retrò</button>
Navigation between the gauges|Il navigatore tra gli strumenti
When a route starts, the cluster switches to the Original 1991 theme: the gauges shrink into the corners and the map takes the middle. Afterwards your own theme comes back.|Quando parte un percorso, il quadro passa al tema Originale 1991: gli strumenti si rimpiccioliscono negli angoli e la mappa occupa il centro. Alla fine torna il tuo tema.
Navigation in the Original 1991 theme: 3D map with the next turn, speed limit and arrival time between two small gauges|Navigatore nel tema Originale 1991: mappa 3D con la prossima svolta, il limite di velocità e l'ora di arrivo tra due piccoli strumenti
Screens from the cluster software, with demo data and a demo map.|Schermate del software del quadro in inglese, con dati e mappa dimostrativi.
Turn-by-turn directions|Indicazioni svolta per svolta
You choose the destination on your phone and the route appears in the cluster, with the next turn, street, distance and arrival time.|Scegli la destinazione sul telefono e il percorso appare sul quadro, con la prossima svolta, la via, la distanza e l'ora di arrivo.
Made for tall vehicles|Pensato per i veicoli alti
The navigation app takes your motorhome into account and warns you about low bridges on the route.|L'app di navigazione tiene conto del tuo camper e ti avvisa dei ponti bassi sul percorso.
<h3>Day and night|<h3>Giorno e notte
The display dims by itself after sunset, and you can change the brightness at any time.|Dopo il tramonto lo schermo si abbassa da solo, e puoi regolare la luminosità in ogni momento.
Everything else it can do|Tutto il resto che sa fare
Extra pages open when you stop. Connect the sensors you want; whatever you leave out simply stays empty.|Le pagine extra si aprono quando ti fermi. Colleghi i sensori che vuoi; quello che non colleghi resta semplicemente vuoto.
Camp page with vehicle levelling, leisure battery, water, gas and temperatures|Pagina sosta con livella, batteria servizi, acqua, gas e temperature
Camp mode with levelling|Modalità sosta con livella
See which wheels to chock and by how many centimetres. Next to it: leisure battery, fresh and grey water, gas, and temperatures outside, inside and in the fridge.|Vedi quali ruote alzare e di quanti centimetri. Accanto: batteria servizi, acque chiare e grigie, gas e temperature esterna, interna e del frigorifero.
Camera page with a bird's-eye view, rear camera and guide lines|Pagina telecamere con vista dall'alto, retrocamera e linee guida
Reversing camera and 360° view|Retrocamera e vista a 360°
Connect a reversing camera or a 360° camera system. The picture opens when you select reverse, and the side view with the indicator at low speed.|Collega una retrocamera o un sistema di telecamere a 360°. L'immagine si apre quando inserisci la retromarcia, quella laterale con la freccia a bassa velocità.
Service page with live engine and living-area values|Pagina manutenzione con i valori attuali di motore e cellula
<h3>Service mode|<h3>Modalità manutenzione
Live values from the engine and the living area, reminders for oil, filters and timing belt, a lamp test and an event log.|Valori in tempo reale di motore e cellula, promemoria per olio, filtri e cinghia di distribuzione, prova delle spie e registro degli eventi.
Cooling page with temperatures and fan control|Pagina raffreddamento con temperature e controllo delle ventole
<h3>Cooling watch|<h3>Controllo del raffreddamento
Coolant and cylinder head temperature, coolant level and both radiator fans. It warns you before the engine overheats.|Temperatura del liquido e della testata, livello del liquido e le due ventole del radiatore. Ti avvisa prima che il motore si surriscaldi.
Demo data. Cameras and extra sensors are not included. Water and leisure battery values need the optional rear unit.|Dati dimostrativi. Telecamere e sensori aggiuntivi non sono inclusi. Per i valori di acqua e batteria servizi serve l'unità posteriore opzionale.
Sensors you can add|Sensori che puoi aggiungere
Oil pressure and temperature, cylinder head temperature, coolant level, several temperature probes, tank levels and battery current.|Pressione e temperatura dell'olio, temperatura della testata, livello del liquido refrigerante, varie sonde di temperatura, livelli dei serbatoi e corrente della batteria.
A rev counter, even if you never had one|Il contagiri, anche se non l'hai mai avuto
Engine speed is read from the W terminal of the alternator.|I giri del motore si leggono dal morsetto W dell'alternatore.
Lamps from the original wires|Le spie dai fili originali
Oil, charging, glow plugs, brakes and lights use the signals your van already has.|Olio, carica, candelette, freni e luci usano i segnali che il tuo camper ha già.
Your kilometres carry over|I tuoi chilometri restano
Enter the reading of the old odometer once and the cluster counts on from there.|Inserisci una sola volta il valore del vecchio contachilometri e il quadro continua da lì.
<h3>Phone remote|<h3>Telecomando sul telefono
Change the look, page, brightness and settings from your phone.|Cambia aspetto, pagina, luminosità e impostazioni dal telefono.
<h3>Voice and radio|<h3>Voce e radio
Spoken warnings, voice commands in English with a microphone or your phone, and internet radio.|Avvisi parlati, comandi vocali in inglese con un microfono o il telefono, e radio via internet.
<h2>Optional extras|<h2>Accessori opzionali
A panel for your dashboard and a rear unit for tanks and batteries. Pick them in the order form, or decide later.|Un pannello per il cruscotto e un'unità posteriore per serbatoi e batterie. Sceglili nel modulo d'ordine, o decidi più tardi.
Dashboard panel: choose the one that fits your opening|Pannello per il cruscotto: scegli quello adatto alla tua apertura
Both do the same: a rotary knob for the menu, brightness and volume, so you can use the cluster without a phone, five warning lamps (fuel reserve, oil, charging, glow plugs, temperature), a wake button, and USB-A and USB-C sockets. Symbols and sockets are lit.|Fanno la stessa cosa: una manopola per menu, luminosità e volume, così usi il quadro anche senza telefono, cinque spie (riserva, olio, carica, candelette, temperatura), un pulsante di accensione e prese USB-A e USB-C. Simboli e prese sono illuminati.
Wide black radio-slot panel with a wake button, rotary knob, five warning lamps and two USB sockets|Pannello nero largo per il vano radio con pulsante di accensione, manopola, cinque spie e due prese USB
<h3>Radio-slot panel|<h3>Pannello per il vano radio
Goes in the standard single-DIN radio opening, in place of the radio.|Va nel vano radio standard 1-DIN, al posto della radio.
Compact black panel with a wake button, rotary knob, five warning lamps and two USB sockets|Pannello nero compatto con pulsante di accensione, manopola, cinque spie e due prese USB
Compact panel, keeps your radio|Pannello compatto, la radio resta
Goes in the small opening above the radio slot. In our 1991 B544 it measures 86 × 69 mm. The frame is 88 × 75 mm and needs about 70 mm of free depth.|Va nella piccola apertura sopra il vano radio. Nel nostro B544 del 1991 misura 86 × 69 mm. La cornice è di 88 × 75 mm e servono circa 70 mm di profondità libera.
Please measure your opening before you order.|Misura la tua apertura prima di ordinare.
Rear unit with the lid raised, showing the circuit board and the screw terminals for the wires|Unità posteriore con il coperchio sollevato: si vedono la scheda e i morsetti a vite per i fili
<h3>Rear unit|<h3>Unità posteriore
Connects to the tank probes and batteries already in your motorhome. No cable to the front.|Si collega alle sonde dei serbatoi e alle batterie già presenti nel camper. Nessun cavo fino al cruscotto.
Fresh and grey water levels|Livelli di acque chiare e grigie
Voltage of both batteries|Tensione delle due batterie
Optional: battery current and temperatures, with extra sensors (not included)|Opzionale: corrente della batteria e temperature, con sensori aggiuntivi (non inclusi)
Tank probes differ between motorhomes.|Le sonde dei serbatoi cambiano da camper a camper.
>Send us a photo</a> of your panel and we will check yours.|>Mandaci una foto</a> della tua centralina e controlliamo la tua.
Computer images made from the design files. Small details may still change.|Immagini al computer ricavate dai file di progetto. Piccoli dettagli possono ancora cambiare.
>Does it fit yours?|>Va bene per il tuo?
It fits motorhomes on the Fiat Ducato 280 and 290 generation, built from about 1982 to 1994, and their sister vans.|Va bene per i camper su Fiat Ducato 280 e 290, costruiti all'incirca dal 1982 al 1994, e per i furgoni gemelli.
<h3>Fits</h3>|<h3>Compatibile</h3>
Hymer B-series such as B534, B544, B564, B694, and Tramp and Camp models on this base|Hymer serie B come B534, B544, B564, B694, e modelli Tramp e Camp su questa base
Other motorhomes on the Fiat Ducato 280 / 290|Altri camper su Fiat Ducato 280 / 290
Peugeot J5, Citroën C25 and Talbot Express|Peugeot J5, Citroën C25 e Talbot Express
Diesel engines, turbo or not|Motori diesel, turbo o aspirati
<h3>Does not fit|<h3>Non compatibile
Motorhomes on a Mercedes base|Camper su base Mercedes
Fiat Ducato from 2002 onward|Fiat Ducato dal 2002 in poi
Fiat Ducato 230, 1994–2002: its own version comes next|Fiat Ducato 230, 1994–2002: la sua versione sarà la prossima
Not sure what you have? Write it in the form and we will tell you.|Non sai quale hai? Scrivilo nel modulo e te lo diciamo noi.
<span>Coming soon:</span>|<span>In arrivo:</span>
The next version is for motorhomes on the 1994–2002 Fiat Ducato. Leave your email and you will hear first.|La prossima versione è per i camper su Fiat Ducato 1994–2002. Lascia la tua email e lo saprai per primo.
Tell me when it is ready|Avvisami quando è pronta
<strong>Thank you for your order.</strong> Once PayPal confirms the payment, we will email the ZIP to the address you used there. If you want it sent to a different address,|<strong>Grazie per il tuo ordine.</strong> Quando PayPal conferma il pagamento, inviamo lo ZIP all'indirizzo email che hai usato lì. Se lo vuoi a un altro indirizzo,
class="ct">write to us</a>|class="ct">scrivici</a>
Print your own 1:16 motorhome|Stampa il tuo camper in scala 1:16
A detailed model of a 1991 B544 for your 3D printer, with the engine under the cover and a full interior under the roof.|Un modellino dettagliato di un B544 del 1991 per la tua stampante 3D, con il motore sotto il cofano e gli interni completi sotto il tetto.
Computer animation of the model coming apart and going back together. Shown with the stripes painted on.|Animazione al computer del modellino che si smonta e si rimonta. Mostrato con le strisce dipinte.
What you get|Cosa ricevi
A ZIP with 3MF files for 27 print plates, sorted by colour|Uno ZIP con i file 3MF per 27 piatti di stampa, divisi per colore
76 different parts, 122 pieces in total|76 parti diverse, 122 pezzi in totale
Step-by-step picture instructions and a parts list in English, German, Italian, French, Spanish and Slovenian|Istruzioni illustrate passo per passo ed elenco dei pezzi in italiano, inglese, tedesco, francese, spagnolo e sloveno
Templates for the side stripes, to paint or cut as stickers|Sagome per le strisce laterali, da dipingere o ritagliare come adesivi
What is inside|Cosa c'è dentro
Cab with dashboard, pedals and two seats|Cabina con cruscotto, pedali e due sedili
Kitchen, dinette, sofa, wardrobe and lockers|Cucina, dinette, divano, armadio e pensili
Bathroom with toilet and washbasin|Bagno con WC e lavabo
Drop-down bed over the cab|Letto basculante sopra la cabina
Engine, radiator, exhaust, axles and fuel tank|Motore, radiatore, scarico, assali e serbatoio
Entrance door, driver's door and engine cover on hinges|Porta d'ingresso, porta del conducente e cofano motore su cerniere
What you need</h3>|Cosa ti serve</h3>
Any printer with a 180 × 180 mm bed, such as the Bambu Lab A1 mini|Una stampante con piatto da 180 × 180 mm, come la Bambu Lab A1 mini
0.4 mm nozzle, layers of 0.12 and 0.16 mm|Ugello da 0,4 mm, strati da 0,12 e 0,16 mm
PLA for the body, PETG for the clips and clear windows|PLA per la carrozzeria, PETG per le clip e i vetri trasparenti
Metal pins of 1.5 and 2 mm, a few M2 screws, glue and paint|Perni in metallo da 1,5 e 2 mm, qualche vite M2, colla e colori
For the ZIP with all the files, sent by email. You print the model yourself.|Per lo ZIP con tutti i file, inviato via email. Il modellino lo stampi tu.
<h3>How to order|<h3>Come ordinare
Pay €10 with PayPal or card. No order form needed.|Paga €10 con PayPal o carta. Non serve compilare moduli.
We send the ZIP by email to the address you use at PayPal.|Inviamo lo ZIP all'indirizzo email che usi su PayPal.
352 mm long. For experienced model builders.|Lungo 352 mm. Per modellisti esperti.
The parts have been checked on the computer, but the complete model has not been test printed yet. Print the clips and one wall first to check the fit on your printer.|I pezzi sono stati controllati al computer, ma il modellino completo non è ancora stato stampato per prova. Stampa prima le clip e una parete per controllare gli incastri con la tua stampante.
>Pay €10 with PayPal or card<|>Paga €10 con PayPal o carta<
<strong>Thank you for your order.</strong> Your unit is reserved. Once PayPal confirms the payment, we will email you and start building it. We ship within 90 days. Questions?|<strong>Grazie per il tuo ordine.</strong> Il tuo quadro è prenotato. Quando PayPal conferma il pagamento ti scriviamo e iniziamo a costruirlo. Spediamo entro 90 giorni. Domande?
underline">Write to us</a>|underline">Scrivici</a>
Reserve yours from the first batch|Prenota il tuo dalla prima serie
First-batch price for the complete cluster, plus shipping.|Prezzo della prima serie per il quadro completo, più spedizione.
Shipping anywhere in Europe|Spedizione in tutta Europa
Outside the EU, your country may charge import duties and taxes. The buyer pays these.|Fuori dall'UE il tuo paese può applicare dazi e tasse di importazione. Sono a carico dell'acquirente.
>How it works<|>Come funziona<
Fill in the form and pick your extras.|Compila il modulo e scegli gli accessori.
Pay with PayPal, card or bank transfer. Once the payment arrives, your unit from the first batch is reserved.|Paga con PayPal, carta o bonifico. Quando arriva il pagamento, il tuo quadro della prima serie è prenotato.
We email you to confirm the order and build your unit.|Ti confermiamo l'ordine via email e costruiamo il tuo quadro.
We test it and ship it within 90 days of your payment.|Lo proviamo e lo spediamo entro 90 giorni dal pagamento.
<strong>This is a pre-order.</strong> The first batch is still being prepared. If your unit does not fit your motorhome or we cannot deliver it, you get a full refund, including shipping.|<strong>Questo è un preordine.</strong> La prima serie è ancora in preparazione. Se il quadro non va bene per il tuo camper o non possiamo consegnarlo, ti rimborsiamo tutto, spedizione compresa.
What would you like?|Cosa desideri?
Reserve and buy<small>€649 plus shipping|Prenota e acquista<small>€649 più spedizione
Keep me posted<small>No order, just news|Tienimi aggiornato<small>Nessun ordine, solo novità
>Name<input|>Nome<input
>Country<select|>Paese<select
>Your motorhome<select|>Il tuo camper<select
>Year<input|>Anno<input
>Engine<input|>Motore<input
placeholder="e.g. 1991"|placeholder="es. 1991"
placeholder="e.g. 1.9 TD"|placeholder="es. 1.9 TD"
Add a dashboard panel?|Aggiungere un pannello per il cruscotto?
<span>No panel</span>|<span>Nessun pannello</span>
Radio-slot panel<small>€99, single-DIN|Pannello vano radio<small>€99, 1-DIN
Compact panel<small>€99, 86 × 69 mm opening|Pannello compatto<small>€99, apertura 86 × 69 mm
Add the rear unit, €99|Aggiungi l'unità posteriore, €99
Anything we should know (optional)|Qualcosa che dobbiamo sapere (facoltativo)
I agree that my details are stored and used to contact me about Camper Cluster, as described in the <a href="#privacy">privacy note</a>.|Accetto che i miei dati siano conservati e usati per contattarmi riguardo a Camper Cluster, come descritto nell'<a href="#privacy">informativa sulla privacy</a>.
How would you like to pay?|Come vuoi pagare?
PayPal or card<small>You pay right away|PayPal o carta<small>Paghi subito
Bank transfer<small>We email you the bank details|Bonifico bancario<small>Ti inviamo i dati bancari via email
id="go">Reserve and pay|id="go">Prenota e paga
font-size:15px">You pay on the PayPal page, with PayPal or card.|font-size:15px">Paghi sulla pagina di PayPal, con PayPal o carta.
>Good to know<|>Buono a sapersi<
When will it ship?|Quando viene spedito?
The prototype has been driven in a 1991 B544, and the first batch is being prepared.|Il prototipo è stato provato su strada su un B544 del 1991 e la prima serie è in preparazione.
We ship within 90 days of your payment. If we cannot keep the date, you can wait or get a full refund, including shipping.|Spediamo entro 90 giorni dal pagamento. Se non riusciamo a rispettare la data, puoi aspettare o avere il rimborso completo, spedizione compresa.
What if my unit cannot be delivered?|E se il mio quadro non può essere consegnato?
You get all your money back, including shipping.|Ti restituiamo tutto, spedizione compresa.
Can I cancel?|Posso annullare?
Yes. Consumers in the EU can also withdraw from an online purchase within 14 days of receiving it. Write to us and we will sort it out.|Sì. I consumatori dell'UE possono inoltre recedere da un acquisto online entro 14 giorni dal ricevimento. Scrivici e sistemiamo tutto.
Can I go back to the original cluster?|Posso tornare al quadro originale?
Yes. The original wiring is not cut, so the old cluster can be fitted again.|Sì. L'impianto originale non viene tagliato, quindi il vecchio quadro si può rimontare.
What do I need to install it?|Cosa serve per montarlo?
You remove the old cluster, plug the original plugs into the new one and connect the speedometer cable to its sensor. For the rev counter you need a wire from the alternator W terminal.|Togli il vecchio quadro, colleghi i connettori originali a quello nuovo e il cavo del tachimetro al suo sensore. Per il contagiri serve un filo dal morsetto W dell'alternatore.
Koper, Slovenia<br>|Koper (Capodistria), Slovenia<br>
Contact us by email|Contattaci via email
>Privacy note.</strong> PayPal and card payments are handled by PayPal. The form stores your name, email, country and vehicle details so that Daniel Klavs can contact you about Camper Cluster. They are not passed on to anyone else, and you can ask for them to be deleted at any time. This page loads its fonts from Google Fonts.|>Informativa sulla privacy.</strong> I pagamenti con PayPal e carta sono gestiti da PayPal. Il modulo salva nome, email, paese e dati del veicolo, così che Daniel Klavs possa contattarti riguardo a Camper Cluster. Non vengono ceduti ad altri e puoi chiederne la cancellazione in qualsiasi momento. Questa pagina carica i caratteri da Google Fonts.
Camper Cluster is an independent project. It is not affiliated with or endorsed by Hymer, Fiat, Peugeot, Citroën or Talbot; their names are used only to describe which vehicles the product fits.|Camper Cluster è un progetto indipendente. Non è affiliato né approvato da Hymer, Fiat, Peugeot, Citroën o Talbot; i loro nomi servono solo a indicare per quali veicoli è adatto il prodotto.
b.textContent+' theme'|'Tema '+b.textContent
' + €99 '+(f.din.value==='hdin'?'compact':'radio-slot')+' panel'|' + €99 pannello '+(f.din.value==='hdin'?'compatto':'vano radio')
' + €99 rear unit'|' + €99 unità posteriore'
' shipping to '+co.text|' spedizione ('+co.text+')'
'We will email you the shipping cost for your country.'|'Ti comunichiamo via email il costo di spedizione per il tuo paese.'
We will check the fit first and then email you a payment link.|Prima controlliamo la compatibilità, poi ti inviamo il link per pagare.
'We email you the bank details. Your unit is reserved once the transfer arrives.'|'Ti inviamo i dati bancari via email. Il tuo quadro è prenotato quando arriva il bonifico.'
:'You pay on the PayPal page, with PayPal or card.'|:'Paghi sulla pagina di PayPal, con PayPal o carta.'
?'Keep me posted':ask?'Send request':(bank?'Order and pay by transfer':'Reserve and pay')|?'Tienimi aggiornato':ask?'Invia richiesta':(bank?'Ordina e paga con bonifico':'Prenota e paga')
Please fill in name, email, country and your motorhome.|Inserisci nome, email, paese e il tuo camper.
m.textContent='Please tick the consent box.'|m.textContent='Spunta la casella del consenso.'
'Sending…'|'Invio in corso…'
'Thank you, we have your order'+(j.id?' (number CC-'|'Grazie, abbiamo ricevuto il tuo ordine'+(j.id?' (numero CC-'
'. We will email you the bank details for the transfer of €'+sum+'. Your unit is reserved once the transfer arrives.'|'. Ti inviamo via email i dati bancari per il bonifico di €'+sum+'. Il tuo quadro è prenotato quando arriva il bonifico.'
'Your details are saved. Taking you to PayPal… <a href="'+url+'">Open PayPal</a>'|'I tuoi dati sono salvati. Ti portiamo su PayPal… <a href="'+url+'">Apri PayPal</a>'
'Thank you, we have your request. We will check it and email you a payment link. Nothing to pay yet.'|'Grazie, abbiamo ricevuto la tua richiesta. La controlliamo e ti inviamo il link per pagare. Per ora non devi pagare nulla.'
'Thank you. We will write to you when there is news.'|'Grazie. Ti scriviamo quando ci sono novità.'
j.error||'Something went wrong. Please try again.'|({'Please check your name, email and country.':'Controlla nome, email e paese.','Too many sign-ups today. Please try again tomorrow.':'Troppe iscrizioni oggi. Riprova domani.'})[j.error]||'Qualcosa è andato storto. Riprova.'
'No connection. Please try again.'|'Nessuna connessione. Riprova.'
""".strip().split("\n")
PARI = {j: [] for j in ("it", "de", "fr", "es")}
D = open("prevodi_de_fr_es.txt", encoding="utf8").read().rstrip("\n").split("\n")
for v in P:
    a, b = v.split("|") if v.count("|") == 1 else re.split(r"(?<!\|)\|(?!\|)", v, maxsplit=1)
    if D[0].startswith("#"):
        assert a.startswith(D[0][1:]), (D[0], a); D.pop(0)
    d = D.pop(0).split("|"); assert len(d) == 3, d
    for j, x in zip(PARI, [b] + d): PARI[j].append((a, x.replace("⎮", "|")))
assert not D, D[:2]
# izbire: vrednost, ki gre v seznam prijav, ostane angleška
IZB_IT = dict(x.split("=") for x in """Austria=Austria|Belgium=Belgio|Bosnia and Herzegovina=Bosnia ed Erzegovina|Croatia=Croazia|Cyprus=Cipro|Czechia=Cechia|Denmark=Danimarca|Finland=Finlandia|France=Francia|Germany=Germania|Greece=Grecia|Hungary=Ungheria|Iceland=Islanda|Ireland=Irlanda|Italy=Italia|Kosovo=Kosovo|Latvia=Lettonia|Lithuania=Lituania|Luxembourg=Lussemburgo|Moldova=Moldavia|Netherlands=Paesi Bassi|North Macedonia=Macedonia del Nord|Norway=Norvegia|Poland=Polonia|Portugal=Portogallo|Slovakia=Slovacchia|Spain=Spagna|Sweden=Svezia|Switzerland=Svizzera|Turkey=Turchia|Ukraine=Ucraina|United Kingdom=Regno Unito|Other country=Altro paese|Hymer B-series, other model=Hymer serie B, altro modello|Other brand on Fiat Ducato 280 / 290=Altra marca su Fiat Ducato 280 / 290|Peugeot J5 base=Base Peugeot J5|Citroën C25 base=Base Citroën C25|Talbot Express base=Base Talbot Express|Fiat Ducato 230 base (1994–2002)=Base Fiat Ducato 230 (1994–2002)|Fiat Ducato 244 base (2002–2006)=Base Fiat Ducato 244 (2002–2006)|Fiat Ducato 250 base (2006 onwards)=Base Fiat Ducato 250 (dal 2006)|Mercedes base=Base Mercedes|Something else=Altro""".split("|"))
VOZILA = {"Hymer B-series, other model": ("Hymer B-Klasse, anderes Modell", "Hymer série B, autre modèle", "Hymer serie B, otro modelo"),
    "Other brand on Fiat Ducato 280 / 290": ("Andere Marke auf Fiat Ducato 280 / 290", "Autre marque sur Fiat Ducato 280 / 290", "Otra marca sobre Fiat Ducato 280 / 290"),
    "Fiat Ducato 250 base (2006 onwards)": ("Basis Fiat Ducato 250 (ab 2006)", "Base Fiat Ducato 250 (depuis 2006)", "Base Fiat Ducato 250 (desde 2006)"),
    "Something else": ("Etwas anderes", "Autre chose", "Otra cosa"), "Other country": ("Anderes Land", "Autre pays", "Otro país")}
KODE = dict(zip(re.findall(r'<option data-s="50">([^<]+)<', VIR), "AL AD AT BE BA BG HR CY CZ DK EE FI FR DE GR HU IS IE IT XK LV LI LT LU MT MD MC ME NL MK NO PL PT RO SM RS SK SI ES SE CH TR UA GB".split()))
assert len(KODE) == 44 and KODE["United Kingdom"] == "GB" and KODE["Kosovo"] == "XK", KODE
DRZ = json.loads(subprocess.check_output(["node", "-e", "const k=" + json.dumps(list(KODE.values())) + ";console.log(JSON.stringify(Object.fromEntries(['de','fr','es'].map(l=>[l,k.map(c=>new Intl.DisplayNames([l],{type:'region'}).of(c))]))))"]))
MALO = {"it": ("prezzo prima serie", "Scegli…"), "de": ("Preis der ersten Serie", "Auswählen …"), "fr": ("prix première série", "Choisir…"), "es": ("precio primera serie", "Elige…")}
VSI = {j: dict(PARI[j]) for j in PARI}
for jez, pari in PARI.items():
    t = VIR
    for a, b in pari:
        n = t.count(a); assert n == 1, (jez, n, a); t = t.replace(a, b)
    for a, b, n in (("first-batch price", MALO[jez][0], 3), ('<option value="">Choose…', '<option value="">' + MALO[jez][1], 2)):
        assert t.count(a) == n, (t.count(a), a); t = t.replace(a, b)
    IZB = dict(IZB_IT)
    if jez != "it":
        i = ("de", "fr", "es").index(jez)
        for b in IZB:
            if b in VOZILA: IZB[b] = VOZILA[b][i]
            elif b.endswith("base") or " base (" in b: IZB[b] = ("Basis " if jez == "de" else "Base ") + b.replace(" base", "")
        IZB.update(zip(KODE, DRZ[jez]))
    rab = set()
    def izb(m):
        b = m.group(2); rab.add(b)
        return '<option%s value="%s">%s</option>' % (m.group(1), b, IZB[b]) if b in IZB else m.group(0)
    t = re.sub(r'<option((?: data-s="50")?)>([^<]+)</option>', izb, t)
    assert not set(IZB) - rab, set(IZB) - rab
    def uredi(m):   # države po abecedi jezika, »druga država« zadnja
        kl = lambda x: re.sub("<.*?>", "", x).translate(str.maketrans("ÖÄÜÉÎÍ", "OAUEII"))
        return "".join(sorted(re.findall(r"<option data-s.*?</option>", m.group(0)), key=kl))
    t = re.sub(r"(?:<option data-s[^>]*>[^<]*</option>)+", uredi, t)
    t = t.replace('<option value="%s">' % ("/" + jez), '<option value="/%s" selected>' % jez)
    open(jez + ".html", "w", encoding="utf8").write(t)
