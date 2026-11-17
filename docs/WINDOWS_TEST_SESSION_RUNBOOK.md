# Sessió de proves prioritàries — Windows 11, branca native-patch

**Estat:** instruccions per al tester. **Cap prova d'aquesta nova sessió es considera aprovada fins a registrar-ne el resultat.** L'informe anterior de la fita 4 va documentar 14/16 PASS al Windows 11 amb la revisió `cfbcb32`. Des d'aleshores s'han modificat el codi, l'eina CD-DA i les eines de traducció; cal tornar a verificar el comportament de la versió exacta actual.

**Instal·lacions de referència de l'informe anterior (ajusta les rutes si han canviat):**
- **Original intacte:** `E:\Games\Genesis3part1`.
- **Còpia de proves ja modificada:** `E:\Games\Genesis3part1_NativeTest`.
- **Dades de quatre discos consolidades:** `C:\Temp\Genesis3-unified-disc`.
- **Diari d'instal·lació de la fita 4:** `C:\Temp\Genesis3-m4-install-state`, **només si encara existeix**.

**No sobreescriguis la còpia original.** No reinstal·lis damunt una còpia que ja estigui modificada, ni esborris carpetes d'estat per provar de repetir una instal·lació. Guarda qualsevol partida nova en una ranura lliure. Les dades de joc, l'àudio original, els fitxers `.sav` i els registres privats no han d'anar a GitHub.

## A. Preflight no destructiu: primer

Obre PowerShell a l'arrel d'una còpia local del repositori. Si tens canvis locals pendents, revisa'ls abans de fer el pull.

```powershell
git status --short
git branch --show-current
git switch native-patch
git pull --ff-only origin native-patch
git rev-parse HEAD
py -3 -m unittest discover -s tests
py -3 tools/verify_disc_stage.py --stage "C:\Temp\Genesis3-unified-disc"
```

**Esperat:** branca `native-patch`, proves Python sense errors, 617 fitxers en l'estadi dels discos, amb `all_hashes_match: true`. Si el directori de dades no existeix o té una altra ruta, **no** preparis un estadi nou sobre els fitxers existents sense revisar-ne la destinació.

Si es conserva el diari de la instal·lació, consulta'l en mode lectura:

```powershell
py -3 tools/native_installer.py verify --target-game "E:\Games\Genesis3part1_NativeTest" --state "C:\Temp\Genesis3-m4-install-state"
```

**Esperat:** `installed-verified`, normalment 33 fitxers. Si el diari ja no és a aquesta ruta, marca `BLOCKED / missing-state` i continua sense forçar instal·lacions.

## B. Arrencada i gràfics: observar la nova versió

**B1. Mode finestra:** tanca el joc, després executa des del checkout complet:

```powershell
.\tools\test_native_transitions_windowed.cmd
```

Esperat: no apareix `GENERIC - Current Color Depth is not 16bit`, els colors es veuen correctament, les fonts i el cursor són visibles i pots sortir netament. El llançador fa una assignació de lletra d'unitat i modifica temporalment `CDRoot` i opcions de compatibilitat al registre: llegeix el missatge final de neteja. **No l'executis amb una còpia del joc que encara tingui `ddraw.dll` o `DDrawCompat.ini` externs no inventariats; l'script refusarà sobreescriure'ls.**

**B2. Mode normal / pantalla completa:** amb el joc ja tancat:

```powershell
.\tools\test_native_transitions.cmd
```

El camí de pantalla completa té una configuració DirectDraw diferent. Registra'l separadament. El fet que B1 passi no prova B2.

**Nota:** l'script actual encara conté una indicació antiga sobre carregar la ranura 10. La prova històrica documentada a Windows 11 fou la **ranura 1 / `G30000.sav`**, si encara la tens i és apta per provar una transició. No sobreescriguis cap ranura existent.

## C. Regressió funcional curta amb la còpia instal·lada

| ID | Acció manual | Què observar / condició PASS |
| --- | --- | --- |
| C1 | Episodi 1, escena d'obertura | Text anglès, noms atribuïts correctament, controls de salt de línia i paginació normals |
| C2 | Batalla de Cardis | Textos de `Btls/0006.dlg` visibles, noms i interfície sense text tallat |
| C3 | Tutorial | Instruccions angleses en els fitxers `Btls/*.dlg`, controls i botons llegibles |
| C4 | Nou joc, episodi 2 | Escena i mapa carreguen **sense** petició de Disc 2 |
| C5 | Nou joc, episodi 3 | Pròleg/mapa carreguen **sense** petició de Disc 3 |
| C6 | Carrega una partida **existent** a la frontera de capítol | Passa de l'escena a la següent sense canviar de disc; si la partida d'aquell punt falta, marca `BLOCKED` |
| C7 | Guarda en una ranura lliure; surt, reinicia i carrega | La partida es recupera i la suma de verificació no dona error |
| C8 | Torna a sortir del joc | La lletra d'unitat temporal i els valors de registre preexistents s'han restaurat |

No cal repetir la desinstal·lació ara mateix: ja va ser documentada a la fita 3/4. Repetir-la només per rutina incrementa el risc d'alterar el banc de proves. Programa una nova prova de restauració quan canviï el codi de l'instal·lador.

## D. CD-DA: principal bloqueig funcional

**D0. Inventari de l'origen.** Determina si tens un disc físic original o una imatge **BIN/CUE de sectors de 2352 bytes amb pistes AUDIO**. Les carpetes de dades `G3Part1Disk0..3` i un ISO de dades **no** permeten recuperar per si sols les pistes d'àudio CD-DA.

Si tens CUE, fes primer una inspecció **sense extracció** (ruta d'exemple):

```powershell
py -3 tools/native_cd_audio.py cue-plan --cue "C:\OwnedDiscs\Genesis3Disc1.cue"
```

**D1. Extracció privada, només si D0 detecta `TRACK 02 AUDIO` i la resta de pistes.** L'output ha de ser una carpeta **inexistent**:

```powershell
py -3 tools/native_cd_audio.py extract-cue --cue "C:\OwnedDiscs\Genesis3Disc1.cue" --output "C:\Temp\Genesis3-private-CDDA"
py -3 tools/native_cd_audio.py inspect --tracks "C:\Temp\Genesis3-private-CDDA"
```

Si ja tens els teus WAV/FLAC/OGG/MP3 correctament numerats (`Track02`, `Track03`, etc.), pots saltar l'extracció i fer l'`inspect` directament.

**D2. Instal·lació opcional de Direct-WinMM x86.** Fes-la **només si** tens pistes pròpies i la DLL oficial x86 obtinguda separadament del projecte upstream. Verifica que la còpia de proves no tingui `winmm.dll` preexistent ni un altre emulador que hi entri en conflicte. Mantén tancat el joc.

```powershell
py -3 tools/native_cd_audio.py install --game "E:\Games\Genesis3part1_NativeTest" --tracks "C:\Temp\Genesis3-private-CDDA" --wrapper "C:\Temp\DirectWinMM-x86\winmm.dll" --state "C:\Temp\Genesis3-cdda-install-state"
py -3 tools/native_cd_audio.py verify --game "E:\Games\Genesis3part1_NativeTest" --state "C:\Temp\Genesis3-cdda-install-state"
```

La verificació SHA-256 anterior només prova **que els fitxers són al lloc previst**, no que el joc faci sonar música.

**D3. Prova d'àudio en partida.** Amb el CD físic **sense muntar** i les dades unificades actives, arrenca amb el llançador normalitzat. A la mateixa escena, documenta:
- música de fons **audible**? Sí / no / no se sap si hi havia d'haver música;
- canvi de pista i repetició després de final de pista;
- efectes de so (SFX) simultanis i controls de volum;
- transició de capítol/episodi sense diàleg de canvi de CD;
- si una pista d'un segon disc es confon amb `Track02` d'un altre disc.

**No declaris CD-DA PASS** si només existeix la DLL, els WAV o la verificació d'integritat. Si no hi ha música, deixa la prova a `FAIL/BLOCKED` i anota l'escena concreta per investigar si s'envien ordres MCI i quina pista se sol·licita.

**D4. Retirada opcional**, quan hagis acabat la sessió i vulguis tornar a l'estat inicial; comprova que els fitxers no hagin estat modificats després de la instal·lació:

```powershell
py -3 tools/native_cd_audio.py uninstall --game "E:\Games\Genesis3part1_NativeTest" --state "C:\Temp\Genesis3-cdda-install-state"
```

## E. Registre breu de la sessió

No pengis logs sencers que continguin dades personals, música, partides o arxius originals. Conserva les captures privadament i comparteix les observacions i errors necessaris.

| Test | PASS / FAIL / BLOCKED / NOT RUN | Evidència en una frase | Revisió del repo |
| --- | --- | --- | --- |
| A. Preflight | NOT RUN | | |
| B1. Finestra | NOT RUN | | |
| B2. Pantalla completa | NOT RUN | | |
| C1–C3. Diàlegs | NOT RUN | | |
| C4–C6. Transicions | NOT RUN | | |
| C7. Save/reload | NOT RUN | | |
| D0–D1. Pistes originals | NOT RUN | | |
| D2. Instal·lació de música | NOT RUN | | |
| D3. Música audible | NOT RUN | | |
| D4. Retirada | NOT RUN | | |

**Prioritat:** si avui només fas una tanda, comença per A, B1, C1/C4 i D0. Si ja tens pistes i la DLL x86, continua directament amb D2/D3; és el bloqueig funcional que aportarà més informació nova.

**Windows 10** continua pendent d'una altra màquina i no s'ha de simular a Windows 11.
