// Hymer B544 – pokrov za AS5600 namesto originalnega Veglia pokrova (drag cup)
// Privijači se na isti 2 navojni luknji na cinkovem ohišju.
// Vse mere v mm. Popravi spodnje številke po svojih meritvah, nato F6 -> Export STL.

// ---- MERITVE (izmeri!) ----
razdalja_lukenj   = 46;   // (1) središče–središče obeh navojnih lukenj za vijaka pokrova
premer_vijaka     = 3.2;  // vijak M3 -> 3.2, M3.5 -> 3.7, M4 -> 4.3
visina_magneta    = 9;    // (3) od naležne ploskve vijakov do VRHA magneta (+ če je magnet višje)
dolzina_magneta   = 26;   // (3) dolžina paličastega magneta (da ga pokrov ne drgne)
zracnost          = 2.0;  // razdalja čip–magnet: AS5600 želi 0.5–3 mm

// ---- AS5600 modul (izmeri svojega) ----
plosca_x = 23.5;  plosca_y = 23.5;  plosca_d = 1.6;
cip_pod_plosco = 1.0;     // čip je na spodnji strani modula, debelina ohišja čipa

// ---- ostalo ----
debelina = 3;
sirina_usesa = 10;
$fn = 64;

notranji_r = dolzina_magneta/2 + 2;          // prostor za vrtenje magneta
visina_zvona = visina_magneta + zracnost + cip_pod_plosco;  // od naležne ploskve do spodnje strani modula

difference() {
  union() {
    // ušesi z luknjama za vijaka
    hull() {
      translate([-razdalja_lukenj/2,0,0]) cylinder(d=sirina_usesa, h=debelina);
      translate([ razdalja_lukenj/2,0,0]) cylinder(d=sirina_usesa, h=debelina);
    }
    // zvon nad magnetom
    cylinder(r=notranji_r+debelina, h=visina_zvona+debelina);
  }
  // luknji za vijaka
  for (s=[-1,1]) translate([s*razdalja_lukenj/2,0,-1]) cylinder(d=premer_vijaka, h=debelina+2);
  // prostor za magnet
  translate([0,0,-1]) cylinder(r=notranji_r, h=visina_zvona+1);
  // okno za čip, točno na osi gredi
  translate([0,0,visina_zvona-1]) cube([6,6,debelina+4], center=true);
}

// gnezdo za modul AS5600 (čip navzdol, točno na osi)
translate([0,0,visina_zvona+debelina]) difference() {
  translate([-(plosca_x/2+1.6), -(plosca_y/2+1.6), 0]) cube([plosca_x+3.2, plosca_y+3.2, plosca_d+1.2]);
  translate([-plosca_x/2-0.2, -plosca_y/2-0.2, 0]) cube([plosca_x+0.4, plosca_y+0.4, 10]);
  // izhod za kabel
  translate([plosca_x/2-1, -4, 0]) cube([6, 8, 10]);
}
