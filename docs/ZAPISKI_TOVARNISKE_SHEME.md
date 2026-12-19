# Zapiski iz tovarniških shem (Ducato 280/290) – za števec

Povzetek tega, kar sem razbral iz tovarniških shem in priročnika za popravila. Samih dokumentov ni v repozitoriju (avtorsko zaščiteni);
tu so samo ugotovitve. Stanje: 19. 12. 2026.

Viri (pri Danielu): Fiat »Elektrische Anlage – Schaltplan 55« za Ducato Diesel/Turbodiesel (14 strani, serija 280),
priročnik za popravila Ducato 290 (342 strani; sheme 1–13 veljajo za modele do '93, legenda na str. 304–305 priročnika).

## Vtiči števca (enota 60000)
Shema riše vtiče A, B, C, D od leve proti desni in šteje kontakte z leve. Daniel šteje K1–K4 z desne in kontakte z desne,
zato velja: A = K4, B = K3, C = K2, D = K1, številka kontakta je zrcalna (pri 6-polnem 7 − n, pri 5-polnem 6 − n).

| Danielov kontakt | Shema | Žica | Pomen (številka dela v shemi) |
|---|---|---|---|
| K4/6 | A1 | rumeno-rdeča | pozicijske luči (06300) in osvetlitev števca |
| K4/5 | A2 | zelena | dolge luči (06305); lučka je vezana proti masi |
| K4/4 | A3 | siva | zadnja meglenka (06310) |
| K4/3 | A4 | oranžno-bela | smerniki (06320) |
| K4/2 | A5 | rdeče-zelena | vsi štirje smerniki (06315) |
| K4/1 | A6 | črna | masa |
| K3/6 | B1 | črno-vijolična | polnjenje, D+ (06355) |
| K3/5 | B2 | – | skupni vod lučk polnjenja in olja |
| K3/4 | B3 | sivo-rdeča | tlak olja (06343), stikalo 03000 |
| K3/3 | B4 | oranžna | +15 prek varovalke: lučke in oba merilnika |
| K3/2 | B5 | modra | lučka previsoke temperature (06350), termostikalo 03029 |
| K3/1 | B6 | zeleno-bela | tipalo temperature hladilne tekočine (04700) za merilnik 07415 |
| K2/6 | C1 | belo-rdeča | rezerva goriva (06345) |
| K2/5 | C2 | belo-črna (BN) | zavore (06337): ročna 03006, nivo zavorne tekočine 07003, obraba ploščic 07015/07016 |
| K2/4 | C3 | oranžna (na vozilu izmerjeno) | zamašen zračni filter (06395), stikalo 03014 |
| K2/1 | C6 | modro-rdeča | plovec goriva (07050) za merilnik 07400 |
| K1/5 | D1 | rjavo-bela | svečke (06367), krmilnik 10101 |
| K1/4 | D2 | belo-modra ali belo-rumena | voda v filtru goriva (06371), tipalo 07033 |

## Kaj to pomeni
- Vezava plošče se ujema s tovarniško na vseh kontaktih, ki jih beremo.
- K2/4 (»neznan simbol«) je zamašen zračni filter – dodano v program ESP32 kot `filter`.
- K1/4 je po shemah za 1,93 D/TD lučka za vodo v filtru goriva, ne nivo hladilne tekočine. Popravljeno 19. 12. (aplikacija A1.10,
  program ESP32, spletni prikaz): lučka se imenuje `voda`, opozorilo je »VODA V FILTRU GORIVA«. Opozorilo za nizek nivo hladilne
  tekočine ostane samo za dodatni plovec (krmilnik hlajenja). Znak lučke je ostal isti; na vozilu še ni preverjeno.
- Lučka zavor združuje več stikal; pri nekaterih Hymerjih je nanjo vezana tudi vstopna stopnica.
- Plovec goriva: ko nivo pada, upornost raste. Vrednosti upornosti v priročniku niso navedene.
- Alternator je v shemah narisan samo s sponkama B+ in D+. Sponke W shema ne kaže; ali jo ima Danielov alternator, je treba
  pogledati na vozilu. Signala za obrate na vtičih števca ni.
- Lučka dolgih luči je med žico dolgih luči in maso; 3,6 V na tej žici pri kratkih lučeh (izmerjeno 19. 12.) torej pride iz vozila.

Popravek 19. 12.: v prvi različici te tabele sta bili barvi žic K2/4 in K2/5 zamenjani. Shema 13 v priročniku kaže zavorno lučko na C2 z belo-črno žico,
kar se ujema z meritvijo na vozilu (K2/5 belo-črna, K2/4 oranžna). Funkciji kontaktov se nista spremenili.
