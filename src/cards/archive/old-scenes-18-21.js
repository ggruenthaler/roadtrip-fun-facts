// Archiv: Kopfbilder der alten Etappen 18–21 (Skagway, Atlin), bis Dezember 2026 Teil von SCENES in src/template.html.
// Nicht im Build. Zum Wiederverwenden: Eintrag (eine Pfeilfunktion) zurück in SCENES kopieren; die Bausteine (ridge, trees, water, cabins …) stehen im Template.
const OLD_SCENES_18_21=[
 // 18 Whitehorse → Skagway: Emerald Lake und die Dünen von Carcross
 ()=>{const a=ridge(181,176,104,44,216);return skyW()+sun(322,56,20)+sh(a.d,C.far)+caps(a.p,181,3)+trees(182,222,10,14,C.wood,.72)
  +sh("M-10 224H400V250C300 258 110 246 -10 254Z","#6FCDB4",.8)+sh("M40 236C120 230 220 242 330 234C250 246 130 248 40 236Z","#B9E6D6",.8)
  +sh("M-10 262C60 240 130 262 200 248C270 236 340 258 400 244V282C300 290 110 276 -10 286Z",C.sand,.92)+sh("M120 262C170 250 210 262 250 252C220 268 170 270 120 262Z","#CDB988",.6)},
 // 19 Skagway → Whitehorse: der Fjord, steile Wände, bunte Häuser
 ()=>{return skyW()+sun(196,60,20)+sh("M-10 250V96L40 70L92 132L120 190L150 250Z",C.near,.66)+sh("M400 250V84L352 60L306 120L276 184L250 250Z",C.mid,.62)
  +sh("M40 70L58 94L46 90L38 100L30 92Z M352 60L366 82L356 79L348 88L340 80Z",C.snow,.9)+sh("M120 250L170 196L200 214L232 190L278 250Z",C.far,.5)+water(246,C.water,.7)
  +cabins(118,250,[C.rose,C.gold,C.snow,C.teal,C.rose,C.sand])+trees(193,250,8,12,C.wood,.7,-10,110)+trees(194,250,8,12,C.wood,.7,292,400)},
 // 20 Whitehorse → Atlin: der große See, Gletscher, Inselberg
 ()=>{const a=ridge(201,170,110,42,214);return skyW()+sun(70,56,20)+sh(a.d,C.far)+caps(a.p,201,4,18)+sh("M230 214C246 196 262 190 276 172C286 190 300 202 318 214Z",C.snow,.95)
  +water(214,C.water,.62)+sh("M96 236C120 196 150 176 176 196C196 210 214 226 232 236Z",C.near,.7)+sh("M150 184L164 194L156 196L150 204L142 196Z",C.snow,.9)+trees(203,238,6,8,C.wood,.7,96,232)
  +trees(204,262,12,18,C.wood,.75,-10,90)+trees(205,262,12,18,C.wood,.75,300,400)},
 // 21 Atlin → Whitehorse: Abendlicht über See und Hügeln
 ()=>{const a=ridge(211,196,56,80,230,1),b=ridge(212,226,36,90,250,1);return skyW("#EADBC0",156)+sun(200,150,40,"#F2C99A",.85)+sh(a.d,C.far,.6)+sh(b.d,C.near,.6)+trees(213,250,10,14)+water(252,"#C9D6D2",.7)
  +sh("M150 262C180 258 220 258 250 262C220 268 180 268 150 262Z","#F2C99A",.7)}
];
