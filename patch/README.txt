THE WAR OF GENESIS III PART 1 - RUNTIME ENGLISH TRANSLATION TEST

VERSION 1.04A BUILD
This package now requires the official Part 1 version 1.04a update. It checks
alpha.dll before launch and stops without changing anything if another version
is installed.

This launcher keeps the validated game archives untouched. It starts the game
through your Locale Emulator "Coreano admin" profile, supplies CD data from
the four dumped-disc folders, then applies English text only after the game
has loaded it into writable memory.

USE
1. Close every Genesis III window.
2. Double-click Launch_Genesis3_English_Names.cmd for the original fullscreen
   mode, or Launch_Genesis3_English_Windowed.cmd for compatibility borderless
   mode.
3. Approve the single Windows administrator prompt.
4. Start or continue the game normally.

The physical or mounted original CD is not required by this launcher. On its
first run, it creates G3Part1LocalCD beside the disc dumps. This directory is a
merged view made with hardlinks, so it consumes almost no additional space and
does not alter the source dumps. The view starts with the Disc 0 identity so the
tutorial remains available. When another scenario is selected, the runtime
patch changes the game's logical disc number while continuing to read files
from the merged view. Disc-change prompts are therefore skipped.
A temporary drive letter is created while the game runs and removed when the
game closes.

CD MUSIC
The short .bgm files are normal loop segments. Battle music is stored as audio
tracks on the original discs, so a folder-backed no-CD drive cannot play it.
With Disc 1 mounted, use Launch_Genesis3_English_CD_Music.cmd, or
Launch_Genesis3_English_Windowed_CD_Music.cmd for windowed mode. These variants
retain the translation patch but point the game at the real mounted optical
drive, allowing its original CD-audio playback path to work.

The Korean locale is required. Without it, Korean dialogue becomes garbled and
the game may close when a scene changes.

If a previous session left an invisible launcher process behind, this version
closes that stale process automatically. It will not close an active game
window.

Do not Alt+Tab while playing. This old DirectDraw game does not restore its
graphics surfaces correctly after losing focus, which causes magenta graphics,
old portraits remaining on screen, and damaged text boxes.

The patch is temporary and disappears when the game closes. It never replaces
scenario, battle, tutorial, character, executable, or DLL files. The monitor
attaches as soon as the game process is created and translates fixed-size data
only in memory, before the opening window appears.

FIRST PLAYABLE TRANSLATION SLICE
- Opening speaker tags retain the original color and line-break controls. The
  complete name, controls, dialogue, and terminator are replaced atomically.
  Visible brackets are removed consistently from translated story name tags.
- The complete initial story sequence in Flds.pak member 0001.flg is
  translated: the visitors, Al Mufasa's briefing, the Cardis mission, and the
  approach to the secret passage.
- Opening dialogue preserves the original control-token count and page
  structure. Shortened records terminate immediately; unused fixed-field bytes
  are null-filled so they cannot appear as spaces or empty dialogue pages.
- The 13 text entries in the first Cardis cave battle are translated.
- This includes the opening cave conversation, location title, victory and
  defeat conditions, entrance message, and the remaining cave dialogue.
- The post-opening approach to Cardis uses complete record replacements, fixing
  the shortened Saladin name and extra spaces in Marzana's tag.
- All 155 identified interface strings in the 1.04a executable are translated,
  including battle, options, world-map, shop, deployment, terrain, rewards,
  legion commands, episode labels, save prompts, factions, mounting, and class
  changes. Archive-specific item, class, and ability names remain a separate
  database-translation stage.
- The data-driven menu pass now contains 440 mappings. It covers all 181 item
  records, all 93 jobs, and every Korean name in the 177 ability records,
  including internal equipment, advanced attacks, mounts, mercenary commands,
  armor, shields, firearms, accessories, coatings, and consumables.
- The complete 408-record attack table is translated in v26. Numbered spell
  tiers, weapon attacks, mercenary variants, summons, and special attacks are
  resolved from the installed 1.04a Attack.dat table. Both its inverted
  30-byte fields and the decoded runtime buffers are covered without changing
  the original 94-byte records.
- One hundred eighty-six standalone chapter-map labels are translated, covering towns,
  regions, forts, sea routes, early mission maps, and the first later-episode
  locations. Decoded map buffers are translated as well as archived labels.
- The compact world-map date keeps `654Y` and the day value plus `D` as two centered groups,
  with the day suffix directly beside its number.
- Fixed shop currency captions no longer draw a second `Eld` over the changing
  amount. Currency remains visible in item rows and other non-overlapping views.
- The game's invalid default-white color is corrected to real white. Formerly
  solid-black menu labels now use white text with their original black outline;
  gray, yellow, cyan, and other explicit colors remain unchanged.
- The cave line that previously split the word "fine" has been shortened to fit
  the small battle dialogue box cleanly.
- The stray "n" before "From the Caliph?" is removed, and Saladin's following
  sentence is shortened so "mercenary" no longer breaks across two lines.
- Opening and battle dialogue are patched during process startup, before the
  first scene is parsed. The early attachment prevents mixed Korean and English
  records without triggering the game's file-integrity check.
- The complete Disc 0 tutorial is translated from Tomb 1F through its finale:
  basic controls, character selection, commands, equipment, classes, stats,
  abilities, temperature, chests, deployment, legion combat, all floor goals,
  the Jigokdo conversations, and the ending scene.
- All 256 tutorial records preserve their original byte lengths. Compact speech
  uses safe spacing, warning panels retain explicit line controls, and unused
  decoded-buffer bytes are null-filled so they cannot appear as dotted pages.
- The 20-line scene before Tomb 1F is also translated, with Saladin and
  Gipayrang spelled in full. It uses the same valid `/m1/n` name-and-body
  separator as the working main-story scenes, preventing merged text and the
  loss of the first dialogue letter. Tutorial records are monitored directly
  from startup so text decoded before the first floor loads cannot escape the
  translation pass.
- Every instruction in the first Tomb floor is compact enough for its small
  battle bubble. This prevents automatic wrapping from splitting words such as
  `moving`, `attacked`, and `Its`.
- Ability labels are limited to 14 visible characters, leaving a guaranteed gap
  before the fixed `LV` column in character and tutorial status panels.
- The 1.04a character table now supplies English for 143 distinct full status
  names and 76 short battle names. Replacements preserve the original 24-byte
  and 10-byte fields, and established spellings such as Mukafa, Bala Evil Eye,
  Shahriyar, Mukabala, and Gipayrang override older internal romanizations.
- Shiban Fortress weapon, item, mercenary-guild, and inn greetings are
  translated, together with townspeople, class guidance, tomb dialogue, the
  visible early shop inventory, and recruit names.
- Long character fields now cover Bala Evil Eye, Ghazi, Bashi-Bazouk, and their
  early variants. The remaining visible Thunder Bow entry is translated too.

COMPATIBILITY BORDERLESS MODE
The game's dormant internal window mode still uses its fragile 1999 DirectDraw
surfaces and does not prevent Alt+Tab corruption. The Windowed launchers now
use DDrawCompat v0.7.1 in borderless mode with video-memory preservation. The
wrapper and its configuration are copied to the game directory only while the
game is running, then removed. This improves modern-display compatibility but
cannot make Alt+Tab reliable in this game. The original executable is never
modified.

DDrawCompat is distributed under the 0BSD license. Project and documentation:
https://github.com/narzoul/DDrawCompat
