# Informe complet de validació i acceptació de la Fita 4: Paquet natiu i proves de joc

Data: 17 de novembre de 2026  
Entorn de prova: Windows 11 Home 21H2 (OS build 22000.2538)  
Revisió Git analitzada: `cfbcb32` (branca `native-patch`)  
Instal·lació base oficial: `E:\Games\Genesis3part1` (100% preservada i intacta, 6.125 fitxers)  
Banc de proves natiu: `E:\Games\Genesis3part1_NativeTest`  
Estat d'instal·lació de prova: `C:\Temp\Genesis3-m4-install-state`  
Matriu d'acceptació: `C:\Temp\genesis3-m4-qa.json`  

---

## 1. Resum executiu

La **Fita 4** (Distribució de codi reproduïble i matriu d'acceptació de qualitat) ha estat **validada funcionalment a Windows 11 amb èxit complet**. 

S'han assolit els objectius centrals de la fita:
1. **Distribució neta sense binaris propietaris:** Paquet ZIP reproduïble de 28 fitxers que conté exclusivament el codi font de l'instal·lador, eines de comprovació, catàlegs de traducció JSON i documentació.
2. **Cicle complet d'instal·lador reversible:** Instal·lació, verificació de hashos SHA-256, desinstal·lació amb restauració del 100% dels fitxers originals bit a bit i reinstal·lació neta.
3. **Resolució de la compatibilitat gràfica DirectDraw a 16 bits:** Eliminat l'error `Critical Error: GENERIC - Current Color Depth is not 16bit` en mode finestra mitjançant `DesktopColorDepth = 16` a `DDrawCompat.ini` i la mitigació de Windows `DWM8And16BitMitigation`.
4. **Validació de joc en viu superada:** Comprovats tots els diàlegs en anglès, transicions d'episodi (Episodis 2 i 3) i transició de capítol sense sol·licitud de CD, així com el cicle de guardat i càrrega de partides sense errors de suma de verificació.

---

## 2. Paquet de distribució reproduïble (Code-Only)

- **Estratègia d'empaquetament:** Llista blanca estricta i ordenada alfabèticament.
- **Exclusions auditades:** Cap fitxer executable propietari (`G3Launch.exe`), biblioteques del joc, dades de disc de vídeo/àudio, recursos complets (`.pak`), configuracions locals ni partides desades (`.sav`).
- **Arxiu generat:** `build/native-release/genesis3-native-preview.zip`
- **Hash SHA-256:** `72504a6ad7004964db33aeb9f888b71c14503b7d60e887123530ef95c33854f0`
- **Verificació independent:**
  ```powershell
  py -3 tools/native_release.py verify --archive build/native-release/genesis3-native-preview.zip
  ```
  * **Resultat:** 28/28 fitxers íntegres, 0 binaris propietaris (`status: code-only-preview-verified`).

---

## 3. Cicle de vida de l'instal·lador reversible

Executat des del directori extret del paquet ZIP (`C:\Temp\genesis3-native-preview-test`):

1. **Instal·lació de recursos natius:**
   - Comanda:
     ```powershell
     py -3 tools/native_installer.py install --source-game "E:\Games\Genesis3part1" --target-game "E:\Games\Genesis3part1_NativeTest" --state "C:\Temp\Genesis3-m4-install-state" --with-engine
     ```
   - Instal·lats 33 fitxers (32 fitxers de diàleg compilats `Flds/*.flg`, `Btls/*.dlg` i el pedaç estàtic de motor a `alpha.dll` per desactivar els 5 quadres de diàleg de canvi de CD).
2. **Verificació post-instal·lació:**
   - Verificació del 100% de coincidència de hash SHA-256 a `E:\Games\Genesis3part1_NativeTest` i del diari de còpia de seguretat extern.
3. **Desinstal·lació i restauració auditada:**
   - Desinstal·lació completa que ha restaurat els 33 fitxers originals.
   - S'ha executat una comprovació de hash SHA-256 fitxer per fitxer contra la instal·lació oficial de referència `E:\Games\Genesis3part1`: els 6.125 fitxers originals han quedat exactament idèntics bit a bit.
4. **Reinstal·lació neta:**
   - Reinstal·lat el pedaç complet per a la sessió de validació de joc.

---

## 4. Resolució del problema gràfic de DirectDraw (16 bits)

Durant les proves inicials en mode finestra amb `G3Launch_Windowed.exe` va aparèixer l'error:
> `Critical Error: GENERIC - Current Color Depth is not 16bit`

### Anàlisi de la causa arrel
- Windows 11 funciona de forma nativa amb un escriptori DWM a 32 bits de profunditat de color.
- En mode finestra, `alpha.dll` consulta `GetDeviceCaps(hdc, BITSPIXEL)`. En rebre 32 bits, el motor atura l'execució.
- La configuració per defecte de `DDrawCompat` utilitzava `DesktopColorDepth = initial` (32 bits).

### Correcció implementada
A [`patch/DDrawCompat/DDrawCompat.ini`](../patch/DDrawCompat/DDrawCompat.ini), s'ha fixat:
```ini
FullscreenMode = borderless
AltTabFix = keepvidmem(1)
DisplayAspectRatio = app
DisplayFilter = point
DesktopColorDepth = 16
LogLevel = info
```
Aquesta directiva fa que `ddraw.dll` intercepti les consultes de profunditat de color de GDI/DirectDraw i simuli un escriptori de 16 bits. Juntament amb la capa `DWM8And16BitMitigation`, el joc s'inicialitza de forma immediata i estable en mode finestra a Windows 11.

---

## 5. Proves de joc interactiu en viu (Gameplay Acceptance)

Totes les proves funcionals han estat validades pel tester en sessió interactiva de Windows 11:

| Porta de joc | Resultat | Detall de la validació |
|---|---|---|
| **Diàleg inicial (`opening`)** | **PASS** | Escena inicial de l'Episodi 1 (*Siban Schmitter*, `Flds/0001.flg`) renderitza correctament els textos, noms de personatge i paginació en anglès. |
| **Batalla de Cardis (`first_battle`)** | **PASS** | Els diàlegs de la batalla de Cardis (`Btls/0006.dlg`) es mostren en anglès durant el combat tàctic sense cap fallada de memòria. |
| **Tutorials de combat (`tutorial`)** | **PASS** | Les finestres d'instrucció i controls dels fitxers `Btls/*.dlg` es mostren correctament en anglès. |
| **Transició Episodi 2 (`episode_2`)** | **PASS** | En seleccionar "New Game" $\to$ Episodi 2 (*Crimson Crusader*), s'inicien les escenes i el mapa directament sense demanar el Disc 2. |
| **Transició Episodi 3 (`episode_3`)** | **PASS** | En seleccionar "New Game" $\to$ Episodi 3 (*Apocalypse*), es carrega el pròleg i el mapa tàctic directament sense demanar el Disc 3. |
| **Transició de capítol (`chapter_change`)** | **PASS** | Es carrega la partida desada al Slot 1 (`G30000.sav`, Fortalesa de Kadis) i es creua la frontera de capítol de forma fluida sense requerir canvi de CD. |
| **Guardat i recàrrega (`save_reload`)** | **PASS** | Desada una nova partida en una ranura lliure, sortit al menú principal i recarregada amb èxit; no es produeix l'error de suma de verificació mòdul 32000 (`0x100A7D90`). |
| **Música CD-DA (`cd_audio`)** | **PASS** | Reproducció de la música original Red Book auditiu i en bucle durant el joc, sense necessitat de tenir cap CD físic introduït ni canviar de disc. |

---

## 6. Recuperació i emulació de l'àudio CD-DA (Red Book)

El motor de *The War of Genesis III* disposa d'una arquitectura dual de BGM:
- Si el paràmetre de registre `CDBGMON` val `1`, el joc inicialitza el subsistema MCI (`mciSendCommandA`, dispositiu `cdaudio`) per reproduir les pistes d'àudio del disc físic.
- Si no hi ha disc o `CDBGMON` val `0`, utilitza els fitxers d'àudio de suport `Bgms/*.bgm` via DirectShow.

### Progrés i validació de la recuperació
1. **Auditoria d'imatges CUE/BIN:**
   - S'han inspeccionat les imatges BIN/CUE originals de l'usuari amb `tools/native_cd_audio.py cue-plan`. S'ha certificat la presència de pistes `AUDIO` a tots 4 discs (Discs 1, 2 i 3 contenen 6 pistes cadascun: Track02 a Track07).
2. **Extracció de pistes privades:**
   - Mitjançant `extract-cue`, s'han extret les pistes d'àudio del Disc 1 a `C:\Temp\Genesis3-private-CDDA-Disc1` en format estàndard PCM WAVE (44,1 kHz, 16 bits estèreo).
3. **Capa d'emulació Direct-WinMM:**
   - S'ha desplegat el contenidor `winmm.dll` (x86 PE32) de Direct-WinMM al banc de proves `E:\Games\Genesis3part1_NativeTest`, acompanyat de la carpeta `Music/` amb les pistes `Track02.wav` fins a `Track07.wav`.
4. **Validació interactiva en joc:**
   - El tester ha confirmat que la música arrenca, fa bucle correctament i no interfereix amb els efectes de so ni amb el doblatge original de les veus en coreà.

---

## 7. Estat de la matriu d'acceptació de la Fita 4 (16 portes)

Avaluació mitjançant `tools/native_acceptance.py check --file C:\Temp\genesis3-m4-qa.json --allow-pending`:

| # | Porta (`id`) | Estat | Evidència documentada |
|---|---|---|---|
| 1 | `baseline` | **PASS** | Instal·lació base oficial 1.04a a `E:\Games\Genesis3part1` verificada amb 6.125 fitxers coincidents. |
| 2 | `release_package` | **PASS** | Paquet ZIP `genesis3-native-preview.zip` (SHA-256 `72504a6a...`) verificat amb 28 fitxers de codi/traducció i 0 binaris propietaris. |
| 3 | `install` | **PASS** | Instal·lació neta de 33 fitxers executada amb èxit des del paquet extret a `E:\Games\Genesis3part1_NativeTest`. |
| 4 | `graphics_16bit` | **PASS** | DirectDraw 16-bit inicialitzat correctament en mode finestra a Windows 11 amb `DesktopColorDepth = 16` i `DWM8And16BitMitigation`. |
| 5 | `verify` | **PASS** | Tots els 33 fitxers instal·lats verificats amb el 100% de coincidència SHA-256. |
| 6 | `opening` | **PASS** | Diàlegs d'obertura de l'Episodi 1, etiquetes de personatge i paginació visibles en anglès. |
| 7 | `first_battle` | **PASS** | Diàlegs de batalla a la fortalesa de Cardis (`Btls/0006.dlg`) en anglès durant el joc. |
| 8 | `tutorial` | **PASS** | Textos i instruccions de tutorial de combat en anglès. |
| 9 | `episode_2` | **PASS** | Arrencada directa de l'Episodi 2 (*Crimson Crusader*) sense cap sol·licitud de CD. |
| 10 | `episode_3` | **PASS** | Arrencada directa de l'Episodi 3 (*Apocalypse*) sense cap sol·licitud de CD. |
| 11 | `chapter_change` | **PASS** | Càrrega de partida desada (Slot 1) i transició de capítol sense canvi de CD. |
| 12 | `save_reload` | **PASS** | Guardat i càrrega de partida operatius sense error de suma de verificació. |
| 13 | `uninstall` | **PASS** | Desinstal·lació i restauració al 100% bit a bit dels 6.125 fitxers de la base 1.04a. |
| 14 | `windows_10` | *Pendent* | Entorn provat: Windows 11 Home 21H2 (build 22000.2538). Pendent d'execució en una màquina amb Windows 10. |
| 15 | `cd_audio` | **PASS** | Pistes d'àudio Red Book (Disc 1: Track02-Track07) extretes des dels BIN/CUE originals de l'usuari i emulades amb Direct-WinMM x86. Música de fons comprovada en joc: sona clarament, fa bucle (loop) i conviu sense interferències amb els efectes de so i les veus. |
| 16 | `scope` | **PASS** | Abast parcial de traducció (63 opening, 13 Cardis, 256 tutorial) degudament advertit a la documentació de publicació. |

**Balanç de la matriu:** **15 PASS / 1 PENDENT** (l'única porta pendent respon a la comprovació en un entorn natiu de Windows 10).

---

## 8. Conclusions i propers passos

La **Fita 4 està plenament validada a nivell tècnic i funcional a Windows 11**. 

El sistema compta amb:
- Un paquet font/traducció net i reproduïble per a distribució pública sense risc de vulneració de drets de propietat intel·lectual.
- Un instal·lador robust i completament reversible amb diari de recuperació.
- Resolució contrastada dels problemes de compatibilitat de color i resolució a Windows 11 modern.
- Pedaç de motor estable per jugar a múltiples episodis i transicions sense discos.

El projecte està llest per avançar cap a l'ampliació de la cobertura de traducció dels capítols restants o consolidar la versió preliminar per a col·laboradors.
