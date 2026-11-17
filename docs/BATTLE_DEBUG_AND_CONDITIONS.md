# Battle debug mode — documented cheats and mission-state research

**Status:** a **non-invasive debug keyboard helper** and a read-only
static \`alpha.dll\` scanner are implemented. This is not a patch that
magically advances any mission. The condition variables for success,
failure and scene progression have **not yet been verified** from
the official 1.04a game executable. Never modify the pristine game
or save files to fake a win flag.

## 1. Strongest existing solution: native cheat entry

Multiple Korean guides document built-in typed cheats for
*The War of Genesis III Part 1*:

| Typed code | Best-supported effect | Limitation |
| --- | --- | --- |
| \`dukja\` | Defeats all enemies | **May not finish a mission with a non-kill victory condition.** |
| \`igo\` | Sets enemy HP to 1 | Not a guaranteed win; one old guide differs, reporting HP=0 |
| \`salja\` | Restores allied HP/energy | Does not advance scenes |

Enter a code during **your turn**, indicated by an inverted triangle
over an active character, not during dialogue or the chapter menu.
These are reports from community game guides, **not verified for
our exact official 1.04a binary in the current test run**.

Sources: [Korean GGGame guide](https://www.ggemguide.com/guides/pc/7081/),
[earlier GGGame guide](https://www.ggemguide.com/guides/pc/4510/),
[2010 independent Q&A with conflicting details](https://www.jisiklog.com/qa/11491565),
and [modern Part 1 game documentation](https://doogie838.tistory.com/1889).

### Keyboard-only debug helper

\`\`\`powershell
# In one terminal, from the checked-out repository:
py -3 tools/debug_battle_keys.py --game "E:\Games\Genesis3part1_NativeTest"

# Only to actually enable hotkeys; game runs separately:
py -3 tools/debug_battle_keys.py --game "E:\Games\Genesis3part1_NativeTest" --run
\`\`\`

With a game window inside the **specified disposable test folder**
focused during a **player turn**:

- **F9** types \`dukja\` into the game.
- **F8** types \`igo\`.
- **F7** types \`salja\`.

Close the helper terminal or Ctrl+C to disable it. It sends key input
only to a foreground process whose executable belongs to the selected
test directory. It never opens another process for memory writes,
modifies save/checksum data, injects DLLs or patches \`alpha.dll\`.
Administrative elevation/UIPI can prevent input reaching a game
launched with higher integrity; if it does not work, type the
cheat manually while the turn marker is visible.

**Do not claim that pressing F9 completed a mission**: verify the actual
victory result and subsequent scene on screen, and record them.
The first debug pilot should be a disposable save from the Cardis
opening/tunnel, then another mission with an **enemy-elimination**
objective, and finally a **special objective** mission.

## 2. Why victory and enemy defeat are distinct

The game's own first-battle translation catalogue
\`patch/catalogue/first_battle.json\` contains the Korean mission text:

- \`출구의 발견\` = **find/discover the exit** — victory objective
  candidate for the Cardis tunnel.
- \`아군 부대의 전멸\` = **all allied units wiped out** — defeat
  condition candidate.
- \`입구를 발견했다!\` = **Entrance found!** — a separate
  event/trigger text.

These are **source-text labels**, not engine variable names or proof
of a specific branch predicate. They strongly suggest mission-specific
outcomes: killing opponents alone may leave an exit/discovery condition
unmet.

Other plausible mission objectives include reaching a map location,
defeating a particular leader, surviving turns or triggering an
event, but **none of these has yet been confirmed as a variable
layout** in the game's 1.04a binary. The event/mission transition
routine and the scene index/flag storage require further reverse
engineering before an actual \`ForceVictory\` option is safe.

## 3. Read-only research on the tester's own alpha.dll

The repository contains no distributable engine binary. Use the
new \`tools/inspect_battle_engine.py\` to examine only the **tester's
original owned 1.04a alpha.dll**:

\`\`\`powershell
py -3 tools/inspect_battle_engine.py --dll "E:\Games\Genesis3part1\alpha.dll" --output "C:\Temp\Genesis3-battle-flags-audit.json"
\`\`\`

The tool verifies the binary is x86 PE32 and calculates its SHA-256,
then reports **file offsets and virtual addresses** for any matching
ASCII cheat strings (\`dukja\`, \`igo\`, \`salja\`), CP949 Korean labels
(\`승리\`, \`패배\`, \`목표\`, \`조건\`) and the imported MCI name.
It scans executable sections for **raw 4-byte pointers** to these
strings and the previously documented logical-disc-index
\`0x1011F2F8\`.

**Important:** an address-byte match is **not an instruction
disassembly, a code-flow proof or a confirmed variable**. A missing
string does not disprove the existence of a hidden routine: cheats
might be packed, compared as individual characters, hashed or reside
in another module.

The report deliberately leaves the following **unconfirmed**:

- battle status / result enum (victory, defeat, objective unresolved);
- condition flags or counters for individual mission scripts;
- function responsible for advancing from battle to field/story
  dialogue, and how save state is serialized.

Do **not** infer a constant "winning value" (e.g. write 1 into an
arbitrary byte), hook the save checksum routine, or jump directly
to another \`.dlg\` file. That can suppress branch events, rewards,
party state changes or the correct next scene. The previously known
value at \`0x1011F2F8\` relates to **disc handling**, not battle victory.

## 4. Evidence needed to implement a proper ForceVictory mode

1. On a disposable save, run \`dukja\` in an enemy-elimination battle
   and record whether the engine displays mission victory and advances.
2. Repeat in the **Cardis exit-objective** battle. If enemies vanish
   but the battle continues, we have evidence of a distinct objective
   predicate.
3. Correlate the static cheat function with the battle
   **objective-completion branch** in an offline disassembler using
   the original engine's known PE image base and the scanner's offsets.
4. Identify how success/defeat flags, event triggers, chapter ID and
   rewards are written to memory or save state, and map those to
   the conditional scenario transition.
5. Only then, develop a **separate opt-in reversible test-only**
   \`ForceVictory\` patch for the disposable copy, with fail-closed
   SHA-256 validation and a clean uninstall, plus checks that the
   next dialogue scene and save/reload remain consistent.

Until those gates pass, \`dukja\` is the most useful supported
**debug shortcut** for ordinary battles; no universal win/lose flag
has been demonstrated. The verified status is **research in progress**.
