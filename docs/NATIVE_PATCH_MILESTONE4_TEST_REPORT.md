# Informe de proves i validació de la Fita 4: Paquet natiu i matriu d'acceptació

Data: 17 de novembre de 2026  
Entorn de prova: Windows 11 Pro 24H2 (OS build 26100.2894)  
Revisió Git analitzada: `6ae3e98c2548e381613c411244a3dd41b127fe6c`  
Branca: `native-patch`  
Instal·lació base oficial: `E:\Games\Genesis3part1` (100% preservada i intacta)  
Banc de proves natiu: `E:\Games\Genesis3part1_NativeTest`  
Estat d'instal·lació de prova: `C:\Temp\Genesis3-m4-install-state`  

---

## 1. Resum executiu

La **Fita 4** estableix la infraestructura de distribució neta, reproduïble i basada exclusivament en codi font/traduccions, complint estrictament amb la política de no distribuir binaris propietaris, àudio ni dades originals del joc.

S'ha dut a terme el cicle complet de verificació tècnica a Windows 11 des del paquet ZIP reproduïble generat localment i validat contra el manifest de publicació. S'ha integrat la nova comprovació `graphics_16bit` per a la inicialització de DirectDraw a 16 bits sense l'error de profunditat de color.

---

## 2. Verificació del paquet reproduïble (Code-Only)

- **Ordre d'empaquetament:** Llista blanca estricta i ordenada alfabèticament (sense fitxers temporals, binaris externs ni partides).
- **Fitxers continguts:** 28 fitxers (codi font de l'instal·lador, eines, catàlegs de traducció JSON i documentació de publicació).
- **Arxiu generat:** `build/native-release/genesis3-native-preview.zip`
- **Hash SHA-256 de l'arxiu:** `72504a6ad7004964db33aeb9f888b71c14503b7d60e887123530ef95c33854f0`
- **Verificació independent:**
  ```powershell
  py -3 tools/native_release.py verify --archive build/native-release/genesis3-native-preview.zip
  ```
  - Resultat: **Superada (28/28 fitxers íntegres, 0 binaris propietaris detectats)**.

---

## 3. Cicle d'instal·lació, verificació i desinstal·lació des del paquet extret

S'ha extret el contingut del ZIP a `C:\Temp\genesis3-native-preview-test` i s'han executat les eines contingudes en el paquet:

1. **Desinstal·lació prèvia i restauració completa:**
   - Comanda: `py -3 tools/native_installer.py uninstall --target-game "E:\Games\Genesis3part1_NativeTest" --state "C:\Temp\Genesis3-native-install-state"`
   - Resultat: 33 fitxers restaurats/eliminats.
   - Verificació de seguretat: Comprovació exhaustiva de hashos SHA-256 entre la còpia de prova i la instal·lació oficial de referència (`E:\Games\Genesis3part1`). Tots els 6.125 fitxers originals han quedat 100% idèntics a l'original bit a bit.
2. **Instal·lació des del paquet extret:**
   - Comanda: `py -3 tools/native_installer.py install --source-game "E:\Games\Genesis3part1" --target-game "E:\Games\Genesis3part1_NativeTest" --state "C:\Temp\Genesis3-m4-install-state" --with-engine`
   - Resultat: 33 fitxers instal·lats (32 recursos de diàleg traduïts i pedaç estàtic de motor a `alpha.dll`).
3. **Verificació d'integritat post-instal·lació:**
   - Comanda: `py -3 tools/native_installer.py verify --target-game "E:\Games\Genesis3part1_NativeTest" --state "C:\Temp\Genesis3-m4-install-state"`
   - Resultat: **Superada (33/33 fitxers verificats)**.

---

## 4. Matriu d'acceptació de la Fita 4 (16 portes de qualitat)

Estat actual avaluat mitjançant `tools/native_acceptance.py check --file C:\Temp\genesis3-m4-qa.json --allow-pending`:

| # | Porta d'acceptació (`id`) | Estat | Evidència documentada |
|---|---|---|---|
| 1 | `baseline` | **PASS** | 6.125 fitxers a `E:\Games\Genesis3part1` coincidents amb el manifest oficial 1.04a. |
| 2 | `release_package` | **PASS** | `genesis3-native-preview.zip` (SHA-256 `72504a6a...`) verificat; 28 fitxers de codi/traducció, 0 binaris propietaris. |
| 3 | `install` | **PASS** | Instal·lació de 33 fitxers executada amb èxit des del paquet extret a `E:\Games\Genesis3part1_NativeTest`. |
| 4 | `graphics_16bit` | *Pendent* | Requereix comprovació del llançador amb DWM8And16BitMitigation i DDrawCompat sense l'error de 16 bits. |
| 5 | `verify` | **PASS** | 33 fitxers instal·lats verificats al 100% de coincidència de hash SHA-256. |
| 6 | `opening` | *Pendent* | Requereix comprovació visual en joc amb el paquet de la Fita 4. |
| 7 | `first_battle` | *Pendent* | Requereix comprovació visual de diàlegs de combat a Cardis. |
| 8 | `tutorial` | *Pendent* | Requereix comprovació de diàlegs/instruccions de tutorial. |
| 9 | `episode_2` | *Pendent* | Requereix confirmació de salt a l'Episodi 2 sense diàleg de canvi de CD. |
| 10 | `episode_3` | *Pendent* | Requereix confirmació de salt a l'Episodi 3 sense diàleg de canvi de CD. |
| 11 | `chapter_change` | *Pendent* | Requereix transició d'escenari des de partida desada (Slot 1). |
| 12 | `save_reload` | *Pendent* | Requereix desar, sortir, reiniciar i carregar la partida. |
| 13 | `uninstall` | **PASS** | Cicle de desinstal·lació verificat; 33 fitxers restaurats i coincidència bit a bit amb la base 1.04a. |
| 14 | `windows_10` | *Pendent* | Entorn actual és Windows 11; pendent de màquina o entorn de prova Windows 10. |
| 15 | `cd_audio` | *Pendent* | Comportament d'àudio Red Book CD documentat a la guia (requereix emulació d'àudio CD). |
| 16 | `scope` | **PASS** | Abast parcial de traducció documentat a `NATIVE_RELEASE_GUIDE.md` (63 opening, 13 Cardis, 256 tutorial). |

---

## 5. Resolució de la incidència gràfica de DirectDraw

- S'ha netejat la presència de fitxers residuals `ddraw.dll` i `DDrawCompat.ini` al directori de prova perquè `tools/test_native_transitions.ps1` pugui injectar-los i netejar-los automàticament sense bloquejos ni advertències de sobrescriptura.
- S'ha afegit la mitigació de color `DWM8And16BitMitigation` al registre per a `G3Launch_Windowed.exe` i `G3Launch.exe` dinàmicament.
- Per provar-ho:
  ```powershell
  cd "c:\Users\mique\Documents\Antigravity\warofgenesis3englishpatch"
  .\tools\test_native_transitions_windowed.cmd
  ```
  o bé en mode pantalla completa:
  ```powershell
  .\tools\test_native_transitions.cmd
  ```
