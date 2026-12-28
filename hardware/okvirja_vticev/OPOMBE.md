# Okvirja vtičev K2+K1 in K4+K3 (28. 12. 2026)

Izvor: preverjeni posamezni okvirji **v12** (`Hymer_okvir_K1..K4.stl`, 9. 12.), v katere vtiči zaskočijo, in vložka
`Hymer_vlozek_A_K1K2.stl` / `Hymer_vlozek_B_K3K4.stl` z istega dne (razpored v paru).
`zgradi.py` zloži v12 v dva para **brez zasuka, brez zrcaljenja in brez spremembe prereza**; para se ujemata z vložkoma A in B
(slika `Okvirja_primerjava_z_v12.png`). Dodani so mostič v reži med okvirjema ter (zunaj žepov) dva krajna bloka in trije T-utori za vodila na zadnjem pokrovu.

**Tisk: ravna stran (osnovna stena z režo za jeziček) na mizi, ustje žepa zgoraj.**

## Napaka v datoteki z 22. 12.

Datoteka z 22. 12. (iz generatorja ohišja v6f) je bila **zrcalna slika** okvirjev v12: prerez je bil zasukan za 180°, osnovna stena pa
na nasprotnem koncu, zato je vtič od ustja videl zrcaljen žep. K1 je skoraj simetričen in gre vseeno noter, K2 in K3 sta si približno
zrcalna, K4 pa ne ustreza nobenemu – natisnjeno 28. 12., vtič K4 ni šel v okvir. Poleg tega: pokvarjena mreža (okoli 950 odprtih robov),
hrbtni trak čez proste vogale, reža 1,8 namesto 2,2 mm, tisk z ustjem na mizi.
Generatorja `ohisje_v6f/gen_*.py` imata isto napako (levosučne osi) – okvirjev iz njiju ne uporabljaj.

## Lega v ohišju

x kot jezički plošče (K1 115–140, K2 155–185, K3 215–245, K4 261–291; reže okvirjev so na teh mestih),
reža (y 0–2,2 v datoteki) na jezičku, prečka okvirja proti motorju, ustje navzdol.
Mere: višina 14 mm (osnovna stena 1,5, žep 11, zobje 0,5, posnetje 1), globina okvirja 13,35–13,6 mm.
Pritrditev na pokrov: glej `hardware/ohisje_v7/OPOMBE.md`.
