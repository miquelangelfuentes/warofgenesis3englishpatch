# Fita 5 — pla d'execució integral de la traducció de Part 1

Aquest és un **pla de producció** de l'anglès complet de `The War of Genesis III Part 1` (edició coreana PC amb l'actualització 1.04a), no un calendari garantit. Les altres parts de la franquícia requeririen un inventari propi.

Document complementari a [l'estimació del corpus](TRANSLATION_PRODUCTION_PLAN.md), [l'auditoria de veu](CHARACTER_VOICE_AUDIT.md), [el pilot de l'obertura](OPENING_VOICE_PILOT_01.md) i [el pla de proves de Windows](WINDOWS_TEST_SESSION_RUNBOOK.md).

## Prioritat actual i responsabilitat editorial

La producció de nous textos queda **en pausa temporal** fins a validar
la selecció d'àudio CD-DA entre els episodis. Això no impedeix
investigar les condicions de victòria i preparar les eines de depuració.

L'usuari **no necessita saber coreà**: l'editor del projecte escollirà
la millor traducció anglesa a partir de l'original, els registres
socials, la caracterització, el context i la coherència terminològica.
Els casos que no tinguin evidència suficient quedaran marcats amb
incertesa i una decisió editorial raonada, en lloc d'inventar una
certesa. Les comprovacions assistides per IA es distingiran
explícitament de la revisió humana independent.

## 1. Mètrica de base i marge d'incertesa

| Concepte | Base auditada | Implicació |
| --- | ---: | --- |
| Ocurrències identificades | **10.329** | Una mateixa frase pot aparèixer en diferents contextos o amb diferents límits de bytes. |
| Cadenes exactes diferents | **8.536** | Màxim inicial de decisions distintes abans de contextualitzar; no són totes frases dramàtiques. |
| Coincidències completes de patró | **542** | Només indica que existeix una correspondència de bytes; totes necessiten revisió lingüística. |
| Coincidències parcials | **812** | Cal revisar el registre complet. |
| Sense coincidència | **7.182** | Candidats principals a nova traducció i investigació. |
| Coincidències parcials + absents | **7.994** | No equival directament a 7.994 frases de diàleg sense traduir. |
| Síl·labes hangul en cadenes diferents | **198.335** | Mesura d'escala; no és el recompte de paraules. |
| Seqüències hangul | **62.196** | Segmentació automàtica, no paraules lingüístiques coreanes. |

Distribució de les **ocurrències**: `Flds` 6.238; `Btls` 3.240; `Chps` 851. La documentació identifica 683 membres amb candidats, però **l'ordre dels fitxers no demostra l'ordre narratiu**. Queden sense inventari exhaustiu `Dats/Chars/Eps`, executables, imatges i variants de disc. Qualsevol percentatge de cobertura global sense aquest inventari complet seria enganyós.

La cobertura jugable demostrada no és igual a la cobertura completa de catàleg: el pedaç natiu compila 63 entrades d'obertura, 13 registres de la primera batalla i 256 assignacions tutorial en 30 fitxers; hi ha també 66 entrades de camp en el catàleg del projecte que requereixen la seva pròpia anàlisi de desplegament i context.

## 2. Torns de treball i responsables

Distingim un **lot** (grup de registres contextualitzats), un **torn de revisió** (traspàs de feina i informe d'una especialitat) i una **sessió de joc** (validació a Windows). No són la mateixa unitat ni equivalen necessàriament a un missatge de ChatGPT.

**Mida de treball inicial:** lots de **40–70 ocurrències** d'una escena o conjunt coherent. Partint de les 10.329 ocurrències inventariades, l'ordre de magnitud és **uns 150–260 lots**, abans d'investigar famílies de fitxers encara no cobertes. El lot pilot inicial serà més petit i ajudarà a ajustar la mida.

| Torn dins de cada lot | Funció | Evidència que ha de deixar |
| --- | --- | --- |
| **T1** | Font i context: identificar registre, original coreà, parlant, relacions i situació | Font SHA-256, `member:offset`, context, incerteses, codis i pressupost de bytes |
| **T2** | Traducció coreà-anglès de primera versió | Candidat anglès complet, notes de significat, variants per a restriccions |
| **T3** | **Revisió coreana independent** de fidelitat i honorífics | Correccions, omissions i diferències de poder/registre; no pot autocertificar-se el redactor |
| **T4** | **Editor de veu** i terminologia: personatges, canon, referències, efecte dramàtic | Revisió independent de trets de parla, decisions de glossari i divergències pendents |
| **T5** | Enginyeria tècnica i integració editorial | Fitxer compilable, límits reals de bytes i codis, comprovacions, decisió d'acceptació del registre |
| **T6**, si escau | Iteració de retorn després de qualsevol error semàntic, estilístic o tècnic | Nova proposta i noves aprovacions dels camps afectats |

**Escala provisional:** aproximadament **4–6 traspassos/editorials per lot** després que el glossari estigui estabilitzat, o **600–1.560 torns especialitzats** per als **150–260 lots**. És una estimació de *passades de revisió*, no de xats humans inevitables: diversos controls automàtics i informes es poden agrupar en una sola interacció o executar en paral·lel. Tampoc no són 600–1.560 proves de Windows; aquestes es concentren per escena, bloc i fita.

La verificació **dins del joc (T7)** és un control separat, no es pot simular amb la suite Python. Per estalviar sessions, agruparem diversos lots que comparteixin zona o seqüència i comprovarem el resultat un cop l'editor hagi signat la integració.

### Condició d'independència

Separar indicacions o crear diverses respostes de la **mateixa IA no proporciona per si sol una revisió humana independent**. En diàlegs de trama, relacions de rang, girs i noms, cal un revisor competent en coreà que pugui discutir les traduccions. Podem executar crítiques automàtiques diferenciades per trobar errors, però les identificarem com a revisions assistides per IA fins que hi hagi una confirmació externa. Un editor anglès separat és el responsable de mantenir la caracterització.

## 3. Seqüència de fases i resultats

| Fase | Abast | Producte verificable | Porta de sortida |
| --- | --- | --- | --- |
| **P0. Congelació** | Fonts, narració, noms, terminologia i guia de personatges | Corpus amb identificadors estables, glossari i fitxes de veu | No hi ha noms contradictoris en els registres prioritaris; registres dubtosos marcats |
| **P1. Pilot** | **80–150 ocurrències** de l'obertura i primeres escenes connectades | Traduccions candidates, 5 revisions per registre i recompte d'esmenes | Cadena editorial demostrada i rendiment mesurat |
| **P2. Episodi 1** | Escenes en ordre narratiu comprovat, camp, batalles i tutorials | Lots integrats progressivament, informes de regressió | Cobertura de les escenes incloses al seu inventari; no només coincidències byte |
| **P3. Episodis 2 i 3** | Escenes, capítols, batalles, NPC i etiquetes | Paquets per àrees i capítols amb proves de continuïtat | No resten passatges sense classificar del flux principal |
| **P4. Famílies especials** | `Dats/Chars/Eps`, strings de l'EXE, grafismes, controls alternatius i variants | Inventari ampliat, parsers i validacions pròpies | Tots els espais de text identificats o límits explicats |
| **P5. Edició i regressió** | Revisions transversals de personatges, terminologia, límits i escenes | Pedaç reproduïble, capítols repassats i incidències classificades | No hi ha errors de trama/veu ni desbordaments bloquejants |
| **P6. Publicació** | Paquet reversible, llicències, àudio i compatibilitat | Notes de versió amb abast honest, instal·lació i desinstal·lació | Proves de les plataformes que realment s'anunciïn; CD-DA no es proclama resolt sense so audible |

**Les fases P2 i P3 no es poden pressupostar de forma independent encara:** cal reconstruir primer la correspondència entre membres, episodis i capítols. És incorrecte repartir les 8.536 cadenes equitativament entre tres episodis sense aquesta informació. L'inventari de Part 1 segueix sent la unitat de càlcul.

## 4. Persones-hores i calendari orientatiu

| Bloc de feina | Persones-hores |
| --- | ---: |
| Classificar fonts, glossari, parlant i continuïtat | 30–60 |
| Redactar traduccions contextualitzades | 200–360 |
| Revisió coreana independent | 120–220 |
| Revisió de personatges i edició literària anglesa | 90–180 |
| Formats, bytes, compilar, integrar i corregir | 120–250 |
| Regressió visual/jugable, guardat i recorregut narratiu | 100–220 |
| Coordinació, acceptacions i documentació | 40–80 |
| **Corpus identificat** | **700–1.370** |
| Risc addicional de formats o text no inventariat | 150–450 |
| **Forquilla Part 1** | **850–1.820** |

Amb **15 hores de feina efectiva/setmana** de l'equip, aquesta forquilla equival aproximadament a **57–121 setmanes**; amb **25 hores/setmana**, a **34–73 setmanes**. És temps acumulat de feina i dependrà de la capacitat de traducció, la qualitat de la font, el revisor humà i la freqüència de proves de joc. Un gran nombre de torns automàtics no fa desaparèixer les hores de control de qualitat.

La primera estimació s'ha de recalibrar **després de P1**, mesurant quantes frases necessiten una segona revisió i quant temps ocupen les restriccions de bytes.

## 5. Què fem exactament als pròxims torns

**A la primera sessió amb el joc disponible:**
- executar A/B/C i obtenir D0 del [runbook de Windows](WINDOWS_TEST_SESSION_RUNBOOK.md);
- si hi ha pistes originals de CD, completar D1–D3 i deixar documentat si la música sona de debò;
- anotar el `git rev-parse HEAD` corresponent, l'escena, què s'observa i els errors, sense compartir fitxers propietaris;
- capturar només les pantalles necessàries per comparar diàlegs i paginació.

**Primers 5 torns editorials, sense esperar nous fitxers del joc:**
1. **Torn 1:** fixar terminologia (Shiban Schmitter / Shivan Scimitars, Cardis, Tour, Sherazard) i els registres socials dels set personatges de l'obertura.
2. **Torn 2:** revisió bilingüe de les **8 alternatives** del [pilot de 13 registres](OPENING_VOICE_PILOT_01.md) i anotació explícita de significats ambigus.
3. **Torn 3:** revisió de veu i continuïtat; reescriptura dels textos que continuïn sent massa genèrics.
4. **Torn 4:** validació dels bytes i controls, integració *només* d'entrades aprovades en un catàleg de prova i execució de CI.
5. **Torn 5:** comparar a Windows l'obertura amb el nou catàleg, aprovar o retornar els registres. Després obrir el primer paquet del camp, Cardis i el candidat `Btls/0007.dlg`, amb el parlant encara **no verificat**.

**Després:** repetir el cicle cada 40–70 registres, integrar cada 3–5 lots si passen totes les comprovacions i reservar la validació de joc per a seqüències connectades. Mantenir una taula amb nombres d'ocurrències `identificades → interpretades → redactades → revisades → compilades → vistes al joc`, separant sempre aquestes condicions.

## 6. Limitació actual de les eines de lots

`tools/translation_workflow.py` genera paquets per **membre complet** i té un límit de registres; els membres de més de 70 ocurrències no es poden fragmentar arbitràriament amb la interfície actual. Abans de l'escalat massiu cal implementar **rang d'ocurrències/offset** i un sistema de resum que mantingui els identificadors originals sense duplicats ni omissions. Això és una tasca de la fase P0, no una capacitat que s'hagi de donar per implementada avui.

L'estat `PASS` d'una eina només significa que ha superat les seves comprovacions; no prova per si sol que la lectura coreana sigui correcta, que la veu del personatge sigui coherent ni que el joc renderitzi els textos.
