Nezeramontias -> Diablo II: Resurrected 3.3 port
Build: {stamp}

A port of "Nezeramontias (Nez) 1.09", a Japanese mod for Diablo II 1.10,
to Diablo II: Resurrected 3.3.93787.

The mod's in-game text is Japanese, as in the original mod.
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

   See PORTING_NOTES on the GitHub page for the full list.


== KNOWN ISSUES ==
   - The Horadric Cube is fixed at 3x4, so 48 of Nez's recipes cannot
     be used.
   - Harem1.ds1 (Act 2) is missing.
   - Tooltip body text for Nez's added skills may still use old numbers.
   - Elixir / Book of Learning / Bag of Experience are under verification.
   - Entering Pit Level 2 is under verification.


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
