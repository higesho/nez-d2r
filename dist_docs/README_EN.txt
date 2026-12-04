Nezeramontias -> Diablo II: Resurrected 3.3 port
Build: {stamp}

A port of "Nezeramontias (Nez) 1.09", a Japanese mod for Diablo II 1.10,
to Diablo II: Resurrected 3.3.93787.

The mod's own text (item and skill names, descriptions) is English, as in
the original; text inherited from D2R follows your game language.
The Japanese version of these notes is in README_JA.txt.


== INSTALL ==
   1. Extract this zip.
   2. Copy the resulting "nez" folder into your D2R installation's
      "mods" folder. (Create "mods" if it does not exist.)

      e.g. ...\Diablo II Resurrected\mods\nez\nez.mpq\data\...
      That layout means it is placed correctly.


== LAUNCH ==
   In the Steam library, right-click D2R -> Properties -> Launch Options
   and set:

       -mod nez -txt

   Add -w if you want windowed mode.

   From a shortcut instead:

       steam.exe -applaunch 2536520 -mod nez -txt


== SAVES ==
   The mod uses its own save area (savepath: nez/), so its characters
   stay separate from your normal ones.


== REQUIREMENTS ==
   Built against D2R 3.3.93787.


== UPDATING / REMOVING ==
   To update, replace mods\nez wholesale.
   To remove, delete mods\nez and you are back to stock D2R.


== CHANGES IN THIS BUILD (2026-12-05) ==
   - Fixed a crash when walking toward the stairs down in Catacombs
     Level 2 (GitHub issue #1).
   - Skill bonuses such as "+4 to Raise Skeleton" were shown as
     "to Fire Skills". They now show the value and the skill (issue #2).
   - Bags of Experience and stat point bags now show their amount in the
     tooltip (issue #3). The experience shown is the bag's base amount;
     "Boosts the effectiveness of experience bags" can make it larger.


== DIFFERENCES FROM THE ORIGINAL NEZ ==
   D2R lets you add data but not art or models, so every appearance Nez
   added is implemented as an alias onto an existing official asset.
   The main changes:

   - 56 monsters and some item icons reuse official D2R models.
   - Nez's skill effects (missiles, overlays) are replaced with the
     nearest official equivalents.
   - The soul counter is reimplemented, because the original mechanism
     does not work in D2R (shown as "Kill Count"; one shard = +1024).
   - A raw Soul Shard drops from every monster at 1/1024. This is an
     addition, not in the original.
   - Item codes were renumbered to 3 characters, because D2R cannot
     resolve 4-character codes.
   - The enlarged inventory (10x6) and cube (10x8) are reproduced by
     overriding the HD panel layouts (classic display mode unsupported).
   - Golem Gear is now an armor piece with Required Strength 9999 (so it
     cannot be worn; it still works as Iron Golem material).
   - A Socket Screwer opens one socket in an unsocketed item only.

   See PORTING_NOTES.en.md (English) / PORTING_NOTES.md (Japanese) for the
   full list, and nez-spoiler.html (JA/EN) for the game content.


== KNOWN ISSUES ==
   - In classic (legacy graphics) mode the enlarged inventory and cube
     are misaligned. Play in HD mode.
   - A Socket Screwer cannot add a second socket.
   - The character-select screen shows level minus 256 for level 256+
     (e.g. 257 -> 1). In-game display, experience and resuming are fine.
   - Saved base life / mana / stamina cap at 8,191 (same as the original);
     Elixirs beyond that may wrap.
   - Harem1.ds1 (Act 2) is missing; the official Harem is used instead.
   - Entering Pit Level 2 is unverified.
   - The Elemental Orb automagic does not apply (same as the original).
   - The cro and cr2 icons share one picture.


== REPORTING BUGS ==
   Please use GitHub Issues. These help a lot:

   1. blz-log.txt (in the root of your D2R installation; it is
      overwritten on every run, so save a copy right after the symptom)
   2. The kind of symptom (will not launch / crash / freeze / missing
      artwork / wrong numbers)
   3. Where it happened, the class and skills in use, the item involved
   4. The build timestamp at the top of this file


== RIGHTS ==
   This mod contains work by the original author of Nezeramontias. The
   mod has been unavailable for over ten years and no means of contact
   could be found, which is why it is published in this form. If the
   original author gets in touch, we will act on it.

   Diablo II and Diablo II: Resurrected are the property of Blizzard
   Entertainment. If they get in touch, we will act on it.
