# -*- coding: utf-8 -*-
"""Decode Nezeramontias 1.10 BINs from the original compiler field tables.

This decoder deliberately does not use the statistical layouts produced by
``bindec.py``.  The authoritative offsets come from the reconstructed Diablo II
1.10f ``D2BinFieldStrc`` tables in D2MOO, and are checked against the actual
record size in the Nezeramontias MPQ.

The current pass covers every count-prefixed fixed-record Excel BIN in the MPQ.
Most layouts come directly from the 1.10f field tables; cubemain's custom input
and output records are delegated to its source-defined parser.

Outputs are written to ``extracted/redecoded`` so that the earlier heuristic
results remain available for comparison.
"""

from __future__ import annotations

import csv
import json
import re
import struct
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


ROOT = Path(__file__).resolve().parents[1]
EXCEL = ROOT / "extracted" / "data" / "global" / "excel"
OUT = ROOT / "extracted" / "redecoded"
D2MOO = ROOT / "tools" / "reference" / "D2MOO"

sys.path.insert(0, str(ROOT / "tools"))
import calcdec  # noqa: E402
import cubedec  # noqa: E402
from bindec_run import build_tbl_maps  # noqa: E402


@dataclass(frozen=True)
class TableSource:
    source: Path
    function: str
    array: str
    record_size: int
    calc_blob: str | None = None
    calc_context: str = "skill"
    txt_name: str | None = None


TABLES = {
    "treasureclassex": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "MonsterTbls.cpp",
        "DATATBLS_LoadTreasureClassExTxt",
        "pTbl",
        736,
    ),
    "uniqueitems": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "ItemsTbls.cpp",
        "DATATBLS_LoadUniqueItemsTxt",
        "pTbl",
        332,
    ),
    "skills": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "SkillsTbls.cpp",
        "DATATBLS_LoadSkills_SkillDescTxt",
        "pSkillTbl",
        572,
        "skillscode.bin",
    ),
    "monstats": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "MonsterTbls.cpp",
        "DATATBLS_LoadMonStatsTxt",
        "pTbl",
        424,
    ),
    "runes": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "ItemsTbls.cpp",
        "DATATBLS_LoadRunesTxt",
        "pTbl",
        288,
    ),
    "monequip": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "MonsterTbls.cpp",
        "DATATBLS_LoadMonEquipTxt",
        "pTbl",
        28,
    ),
    "missiles": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "MissilesTbls.cpp",
        "DATATBLS_LoadMissilesTxt",
        "pTbl",
        420,
        "misscode.bin",
        "missile",
    ),
    "skilldesc": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "SkillsTbls.cpp",
        "DATATBLS_LoadSkills_SkillDescTxt",
        "pSkillDescTbl",
        288,
        "skilldesccode.bin",
        "skill",
    ),
    "itemstatcost": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "ItemsTbls.cpp",
        "DATATBLS_LoadItemStatCostTxt",
        "pTbl",
        324,
    ),
    "properties": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "ItemsTbls.cpp",
        "DATATBLS_LoadPropertiesTxt",
        "pTbl",
        46,
    ),
    "states": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "DataTbls.cpp",
        "DATATBLS_LoadStatesTxt",
        "pTbl",
        60,
    ),
    "weapons": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "ItemsTbls.cpp",
        "DATATBLS_LoadItemsTxt",
        "pTbl",
        424,
        "itemscode.bin",
        "item",
    ),
    "armor": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "ItemsTbls.cpp",
        "DATATBLS_LoadItemsTxt",
        "pTbl",
        424,
        "itemscode.bin",
        "item",
    ),
    "misc": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "ItemsTbls.cpp",
        "DATATBLS_LoadItemsTxt",
        "pTbl",
        424,
        "itemscode.bin",
        "item",
    ),
    "magicprefix": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "ItemsTbls.cpp",
        "DATATBLS_LoadMagicSuffix_Prefix_AutomagicTxt",
        "pTbl",
        144,
    ),
    "magicsuffix": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "ItemsTbls.cpp",
        "DATATBLS_LoadMagicSuffix_Prefix_AutomagicTxt",
        "pTbl",
        144,
    ),
    "automagic": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "ItemsTbls.cpp",
        "DATATBLS_LoadMagicSuffix_Prefix_AutomagicTxt",
        "pTbl",
        144,
    ),
    "sets": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "ItemsTbls.cpp",
        "DATATBLS_LoadSets_SetItemsTxt",
        "pSetsTbl",
        296,
    ),
    "setitems": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "ItemsTbls.cpp",
        "DATATBLS_LoadSets_SetItemsTxt",
        "pSetItemsTbl",
        440,
    ),
    "gems": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "ItemsTbls.cpp",
        "DATATBLS_LoadGemsTxt",
        "pTbl",
        192,
    ),
    "itemtypes": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "ItemsTbls.cpp",
        "DATATBLS_LoadItemTypesTxt",
        "pTbl",
        228,
    ),
    "rareprefix": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "ItemsTbls.cpp",
        "DATATBLS_LoadRareSuffix_PrefixTxt",
        "pTbl",
        72,
    ),
    "raresuffix": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "ItemsTbls.cpp",
        "DATATBLS_LoadRareSuffix_PrefixTxt",
        "pTbl",
        72,
    ),
    "qualityitems": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "ItemsTbls.cpp",
        "DATATBLS_LoadQualityItemsTxt",
        "pTbl",
        112,
    ),
    "monstats2": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "MonsterTbls.cpp",
        "DATATBLS_LoadMonStats2Txt",
        "pTbl",
        308,
    ),
    "monprop": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "MonsterTbls.cpp",
        "DATATBLS_LoadMonPropTxt",
        "pTbl",
        312,
    ),
    "objects": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "ObjectsTbls.cpp",
        "DATATBLS_LoadObjectsTxt",
        "pTbl",
        448,
    ),
    "objgroup": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "ObjectsTbls.cpp",
        "DATATBLS_LoadObjGroupTxt",
        "pTbl",
        52,
    ),
    "shrines": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "ObjectsTbls.cpp",
        "DATATBLS_LoadShrinesTxt",
        "pTbl",
        184,
    ),
    "overlay": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "OverlayTbls.cpp",
        "DATATBLS_LoadOverlayTxt",
        "pTbl",
        132,
    ),
    "lvltypes": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "LevelsTbls.cpp",
        "DATATBLS_LoadLevelTypesTxt",
        "pTbl",
        1928,
    ),
    "lvlprest": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "LevelsTbls.cpp",
        "DATATBLS_LoadLvlPrestTxt",
        "pTbl",
        432,
    ),
    "lvlwarp": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "LevelsTbls.cpp",
        "DATATBLS_LoadLvlWarpTxt",
        "pTbl",
        48,
    ),
    "lvlmaze": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "LevelsTbls.cpp",
        "DATATBLS_LoadLvlMazeTxt",
        "pTbl",
        28,
    ),
    "lvlsub": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "LevelsTbls.cpp",
        "DATATBLS_LoadLvlSubTxt",
        "pTbl",
        348,
    ),
    "automap": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "LevelsTbls.cpp",
        "DATATBLS_LoadAutomapTxt",
        "pTbl",
        44,
    ),
    "levels": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "LevelsTbls.cpp",
        "DATATBLS_LoadLevelsTxt",
        "pTbl",
        544,
    ),
    # Diablo II compiles a second fixed record from leveldefs.txt.  Nez ships
    # only its BIN; levels.txt is the compatible superset scaffold used for the
    # recovered column order and for anchor comparisons.
    "leveldefs": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "LevelsTbls.cpp",
        "DATATBLS_LoadLevelDefsBin",
        "pTbl",
        156,
        txt_name="levels",
    ),
    "monlvl": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "MonsterTbls.cpp",
        "DATATBLS_LoadMonLvlTxt",
        "pTbl",
        120,
    ),
    "hireling": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "MonsterTbls.cpp",
        "DATATBLS_LoadHirelingTxt",
        "pTbl",
        280,
    ),
    "experience": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "DataTbls.cpp",
        "DATATBLS_LoadAllTxts",
        "pTbl",
        32,
    ),
    "monsounds": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "MonsterTbls.cpp",
        "DATATBLS_LoadMonSoundsTxt",
        "pTbl",
        148,
    ),
    "pettype": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "DataTbls.cpp",
        "DATATBLS_LoadPetTypeTxt",
        "pTbl",
        224,
    ),
    "inventory": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "InvTbls.cpp",
        "DATATBLS_LoadInventoryTxt",
        "pTbl",
        240,
    ),
    "superuniques": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "MonsterTbls.cpp",
        "DATATBLS_LoadSuperUniquesTxt",
        "pTbl",
        52,
    ),
    "monumod": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "MonsterTbls.cpp",
        "DATATBLS_LoadMonUModTxt",
        "pTbl",
        32,
    ),
    "charstats": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "DataTbls.cpp",
        "DATATBLS_LoadCharStatsTxt",
        "pTbl",
        196,
    ),
    "npc": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "MonsterTbls.cpp",
        "DATATBLS_LoadNpcTxt",
        "pTbl",
        76,
    ),
    "montype": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "MonsterTbls.cpp",
        "DATATBLS_LoadMonTypeTxt",
        "pTbl",
        12,
    ),
    "itemratio": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "ItemsTbls.cpp",
        "DATATBLS_LoadItemRatioTxt",
        "pTbl",
        68,
    ),
    "difficultylevels": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "DataTbls.cpp",
        "DATATBLS_LoadDifficultyLevelsTxt",
        "pTbl",
        88,
    ),
    "books": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "ItemsTbls.cpp",
        "DATATBLS_LoadBooksTxt",
        "pTbl",
        32,
    ),
    "lowqualityitems": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "ItemsTbls.cpp",
        "DATATBLS_LoadLowQualityItemsTxt",
        "pTbl",
        34,
    ),
    "belts": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "BeltsTbls.cpp",
        "DATATBLS_LoadBeltsTxt",
        "pTbl",
        264,
    ),
    "gamble": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "ItemsTbls.cpp",
        "DATATBLS_LoadGambleTxt",
        "pTbl",
        12,
    ),
    "objtype": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "TokenTbls.cpp",
        "DATATBLS_LoadObjType_ModeTxt",
        "pTbl",
        52,
    ),
    "objmode": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "TokenTbls.cpp",
        "DATATBLS_LoadObjType_ModeTxt",
        "pTbl",
        52,
    ),
    "composit": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "TokenTbls.cpp",
        "DATATBLS_LoadCompositTxt",
        "pTbl",
        52,
    ),
    "armtype": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "TokenTbls.cpp",
        "DATATBLS_LoadArmTypeTxt",
        "pTbl",
        52,
    ),
    "monpreset": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "MonsterTbls.cpp",
        "DATATBLS_LoadMonPresetTxt",
        "pTbl",
        4,
    ),
    "monseq": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "SequenceTbls.cpp",
        "DATATBLS_LoadMonSeqTxt",
        "pTbl",
        6,
    ),
    "chartemplate": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "ArenaTbls.cpp",
        "DATATBLS_LoadCharTemplateTxt",
        "pTbl",
        240,
    ),
    "arena": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "ArenaTbls.cpp",
        "DATATBLS_LoadArenaTxt",
        "pTbl",
        28,
    ),
    "sounds": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "MonsterTbls.cpp",
        "DATATBLS_LoadSoundsTxt",
        "pTbl",
        2,
    ),
    "uniquetitle": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "MonsterTbls.cpp",
        "DATATBLS_LoadSomeMonsterTxts",
        "pTbl",
        2,
    ),
    "uniqueprefix": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "MonsterTbls.cpp",
        "DATATBLS_LoadSomeMonsterTxts",
        "pTbl",
        2,
    ),
    "uniquesuffix": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "MonsterTbls.cpp",
        "DATATBLS_LoadSomeMonsterTxts",
        "pTbl",
        2,
    ),
    "uniqueappellation": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "MonsterTbls.cpp",
        "DATATBLS_LoadSomeMonsterTxts",
        "pTbl",
        2,
    ),
    "plrtype": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "TokenTbls.cpp",
        "DATATBLS_LoadPlrType_ModeTxt",
        "pTbl",
        52,
    ),
    "plrmode": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "TokenTbls.cpp",
        "DATATBLS_LoadPlrType_ModeTxt",
        "pTbl",
        52,
    ),
    "monmode": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "TokenTbls.cpp",
        "DATATBLS_LoadMonModeTxt",
        "pTbl",
        52,
    ),
    "hiredesc": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "DataTbls.cpp",
        "DATATBLS_LoadSomeTxts",
        "pHireDescTbl",
        4,
    ),
    "playerclass": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "DataTbls.cpp",
        "DATATBLS_LoadSomeTxts",
        "pPlayerClassTbl",
        4,
    ),
    "storepage": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "DataTbls.cpp",
        "DATATBLS_LoadSomeTxts",
        "pStorePageTbl",
        4,
    ),
    "monai": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "DataTbls.cpp",
        "DATATBLS_LoadSomeTxts",
        "pMonAiTbl",
        2,
    ),
    "hitclass": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "DataTbls.cpp",
        "DATATBLS_LoadSomeTxts",
        "pHitClassTbl",
        4,
    ),
    "monplace": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "DataTbls.cpp",
        "DATATBLS_LoadSomeTxts",
        "pMonPlaceTbl",
        2,
    ),
    "compcode": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "DataTbls.cpp",
        "DATATBLS_LoadSomeTxts",
        "pCompCodeTbl",
        4,
    ),
    "skillcalc": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "DataTbls.cpp",
        "DATATBLS_LoadSomeTxts",
        "pSkillCalcTbl",
        4,
    ),
    "elemtypes": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "DataTbls.cpp",
        "DATATBLS_LoadSomeTxts",
        "pElemTypesTbl",
        4,
    ),
    "misscalc": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "DataTbls.cpp",
        "DATATBLS_LoadSomeTxts",
        "pMissCalcTbl",
        4,
    ),
    "bodylocs": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "DataTbls.cpp",
        "DATATBLS_LoadSomeTxts",
        "pBodyLocsTbl",
        4,
    ),
    "colors": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "DataTbls.cpp",
        "DATATBLS_LoadSomeTxts",
        "pColorsTbl",
        4,
    ),
    "events": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "DataTbls.cpp",
        "DATATBLS_LoadSomeTxts",
        "pEventsTbl",
        2,
    ),
    "monitempercent": TableSource(
        D2MOO / "source" / "D2Common" / "src" / "DataTbls" / "MonsterTbls.cpp",
        "DATATBLS_LoadMonItemPercentTxt",
        "pTbl",
        4,
    ),
}


# One transcription error remains in D2MOO's field table: the range offset is
# printed as an enum token.  The D2SkillsTxt structure places nRange at 0x14.
OFFSET_OVERRIDES = {
    ("skills", "range"): 0x14,
    ("skilldesc", "skillrow"): 0x03,
    ("skilldesc", "descatt"): 0x14,
    ("properties", "val6"): 0x14,
    ("sets", "name"): 0x02,
    ("setitems", "index"): 0x02,
    ("itemtypes", "equiv1"): 0x04,
    ("overlay", "filename"): 0x02,
    ("hireling", "id"): 0x04,
    ("superuniques", "name"): 0x02,
    # D2MOO repeats 0xDC for all four fields.  The adjacent uint16_t array in
    # D2LevelsTxt establishes the remaining three offsets unambiguously.
    ("levels", "camt2"): 0xDE,
    ("levels", "camt3"): 0xE0,
    ("levels", "camt4"): 0xE2,
}

ASCII_LENGTH_OVERRIDES = {
    ("overlay", "filename"): 64,
    ("missiles", "celfile"): 64,
    ("treasureclassex", "treasure class"): 32,
    **{("treasureclassex", f"item{index}"): 64 for index in range(1, 11)},
}


# Source linker variable -> the table whose row number is stored in the BIN.
LINKER_TARGETS = {
    "properties": "properties",
    "sounds": "sounds",
    "monsounds": "monsounds",
    "colors": "colors",
    "playerclass": "playerclass",
    "skilldesc": "skilldesc",
    "missiles": "missiles",
    "overlay": "overlay",
    "states": "states",
    "itemstatcost": "itemstatcost",
    "events": "events",
    "itemtypes": "itemtypes",
    "monstats": "monstats",
    "pettype": "pettype",
    "monmode": "monmode",
    "plrmode": "plrmode",
    "monstats2": "monstats2",
    "monprop": "monprop",
    "montype": "montype",
    "monai": "monai",
    "treasureclassex": "treasureclassex",
    "skills": "skills",
    "elemtypes": "elemtypes",
    "monseq": "monseq",
    "monumod": "monumod",
    "range": "range",
    "items": "items",
    "bodylocs": "bodylocs",
    "hitclass": "hitclass",
    "storepage": "storepage",
    "sets": "sets",
    "compcode": "compcode",
}


# Identifier columns used by legacy row-index linkers.
IDENT_COLUMNS = {
    "properties": "code",
    "sounds": "sound",
    "monsounds": "Id",
    "skilldesc": "skilldesc",
    "missiles": "missile",
    "overlay": "overlay",
    "states": "state",
    "itemstatcost": "stat",
    "events": None,
    "itemtypes": "code",
    "monstats": "Id",
    "pettype": "pet type",
    "monmode": "code",
    "plrmode": "Code",
    "monstats2": "Id",
    "monprop": "Id",
    "montype": "type",
    "monai": None,
    "skills": "skill",
    "elemtypes": "code",
    "monseq": "sequence",
    "monumod": None,
    "bodylocs": "Code",
    "hitclass": "Code",
    "storepage": "Code",
    "sets": "index",
    "compcode": "code",
}


# TXTFIELD_DWORD is used for both signed and unsigned C fields.  Most legacy
# tables only contain values small enough that the distinction is invisible,
# but Experience and MonLvl are explicitly uint32_t arrays and Nez raises the
# caps high enough to cross INT32_MAX.  Treating those records as signed made
# the recovered high-level experience thresholds wrap negative.
UNSIGNED_DWORD_TABLES = {"experience", "monlvl"}


PREFIXES = {
    "properties": "nez_prop",
    "monsounds": "nez_msnd",
    "skilldesc": "nez_skdesc",
    "missiles": "nez_mis",
    "overlay": "nez_ovl",
    "states": "nez_state",
    "itemstatcost": "nez_stat",
    "itemtypes": "nez_type",
    "monstats": "nez_mon",
    "pettype": "nez_pet",
    "monstats2": "nez_mex",
    "monprop": "nez_mprop",
    "montype": "nez_mtype",
    "skills": "nez_skill",
    "monseq": "nez_seq",
    "items": "nez_item",
    "sets": "nez_set",
    "compcode": "nez_comp",
}


ENTRY_RE = re.compile(
    r'\{\s*"(?P<column>[^"]+)"\s*,\s*'
    r'(?P<type>TXTFIELD_[A-Z0-9_]+)\s*,\s*'
    r'(?P<param>[^,]+?)\s*,\s*'
    r'(?P<offset>[^,]+?)\s*,\s*'
    r'(?P<linker>[^}]+?)\s*\}',
)


@dataclass
class Field:
    column: str
    kind: str
    param: str
    offset_token: str
    linker: str

    @property
    def offset(self) -> int | None:
        token = self.offset_token.strip()
        try:
            return int(token, 0)
        except ValueError:
            return None


def read_txt(name: str) -> tuple[list[str], list[list[str]]]:
    original = EXCEL / f"{name}.txt"
    decompiled = ROOT / "extracted" / "decompiled" / f"{name}.txt"
    vanilla = ROOT / "vanilla" / "D2R-Excel-main" / "base" / f"{name}.txt"
    scaffold = next(
        (candidate for candidate in (original, decompiled, vanilla) if candidate.is_file()),
        None,
    )
    if scaffold is None:
        if name in TABLES:
            # Some runtime-only tables (notably chartemplate) ship solely as
            # BIN.  The compiler field array itself supplies their exact TXT
            # column names; there are simply no source rows to use as anchors.
            return [field.column for field in extract_fields(name)], []
        raise FileNotFoundError(f"no TXT scaffold for {name}")

    # If the MPQ did not ship a TXT, use the old output for its legacy header
    # only.  Anchor values must come from the vanilla source prefix, never from
    # the heuristic decompiler we are auditing.
    data_path = original if original.is_file() else vanilla if vanilla.is_file() else scaffold

    def load(path: Path) -> list[list[str]]:
        with path.open("r", encoding="cp1252", errors="replace", newline="") as stream:
            return list(csv.reader(stream, delimiter="\t"))

    scaffold_rows = load(scaffold)
    source_rows = scaffold_rows if data_path == scaffold else load(data_path)
    header = [cell.strip() for cell in scaffold_rows[0]]
    source_header = [cell.strip() for cell in source_rows[0]]
    source_columns: dict[str, int] = {}
    for index, column in enumerate(source_header):
        source_columns.setdefault(column.lower(), index)

    data = []
    for source_row in source_rows[1:]:
        source_row = source_row + [""] * (len(source_header) - len(source_row))
        row = [
            source_row[source_columns[column.lower()]]
            if column.lower() in source_columns
            else ""
            for column in header
        ]
        if any(cell.strip() for cell in row):
            data.append(row[: len(header)])
    return header, data


def read_bin(name: str) -> tuple[list[bytes], int]:
    raw = (EXCEL / f"{name}.bin").read_bytes()
    count = struct.unpack_from("<I", raw, 0)[0]
    if count <= 0 or (len(raw) - 4) % count:
        raise ValueError(f"{name}: invalid fixed-record BIN")
    size = (len(raw) - 4) // count
    records = [raw[4 + i * size : 4 + (i + 1) * size] for i in range(count)]
    return records, size


def compiled_rows(rows: list[list[str]]) -> list[list[str]]:
    # Legacy tables use ``Expansion`` as a visible separator only.  The BIN
    # compiler omits that row (for example monstats jumps from source row 410's
    # separator to wakeofdestruction stored with hcIdx 410).
    return [
        row
        for row in rows
        if not row or row[0].strip().lower() != "expansion"
    ]


def extract_fields(name: str) -> list[Field]:
    source = TABLES[name]
    text = source.source.read_text(encoding="utf-8", errors="replace")
    definition = re.search(
        rf"\b{re.escape(source.function)}\s*\([^;{{}}]*\)\s*\{{",
        text,
    )
    if definition is None:
        raise ValueError(f"{name}: function definition {source.function} not found")
    function_at = definition.start()
    array_marker = f"D2BinFieldStrc {source.array}[]"
    array_at = text.index(array_marker, function_at)
    open_at = text.index("{", array_at)
    close_at = text.index("\n\t};", open_at)
    fields = []
    for match in ENTRY_RE.finditer(text[open_at:close_at]):
        if match.group("type") == "TXTFIELD_NONE":
            continue
        fields.append(
            Field(
                match.group("column"),
                match.group("type")[len("TXTFIELD_") :],
                match.group("param").strip(),
                match.group("offset").strip(),
                match.group("linker").strip(),
            )
        )
    if not fields:
        raise ValueError(f"{name}: no D2BinFieldStrc entries found")
    return fields


def zstr(record: bytes, offset: int, length: int) -> str:
    chunk = record[offset : offset + length]
    chunk = chunk.split(b"\x00", 1)[0]
    return chunk.decode("cp1252", errors="replace")


def raw_code(record: bytes, offset: int) -> str:
    return record[offset : offset + 4].rstrip(b"\x00 ").decode("cp1252", errors="replace")


def parse_int(value: str) -> int | None:
    value = value.strip()
    if not value:
        return None
    try:
        return int(value, 0)
    except ValueError:
        return None


def read_integer(record: bytes, offset: int, width: int, signed: bool) -> int:
    return int.from_bytes(record[offset : offset + width], "little", signed=signed)


def linker_name(token: str) -> str | None:
    if "iSkillCode" in token:
        return "skills"
    match = re.search(r"p([A-Za-z0-9]+)Linker", token)
    if not match:
        return None
    key = match.group(1).lower()
    return LINKER_TARGETS.get(key)


class Catalogs:
    def __init__(self) -> None:
        self._cache: dict[str, list[str]] = {}
        self.tbl_ids, _ = build_tbl_maps()

    def get(self, name: str) -> list[str]:
        if name in self._cache:
            return self._cache[name]
        if name == "range":
            result = ["none", "h2h", "rng", "both", "loc"]
        elif name == "playerclass":
            result = ["ama", "sor", "nec", "pal", "bar", "dru", "ass"]
        elif name == "colors":
            records, color_size = read_bin(name)
            if color_size != 4:
                raise ValueError(f"colors: record size {color_size}, expected 4")
            result = [raw_code(record, 0) for record in records]
        elif name == "treasureclassex":
            records, _ = read_bin(name)
            # The runtime treasure-class table is larger than treasureclassex.bin
            # and the compiled rows come LAST: index 0 is the empty entry, then
            # the generated item-type classes (armo3, armo6 ... level 96 for
            # every itemtypes row with the TreasureClass flag: 5 x 32 = 160 in
            # Nez), then the .bin rows.  Every monstats/superuniques reference
            # is therefore bin_row + 161.  (Verified 2026-09-05: fallen1's
            # TreasureClass1 value 1436 - 161 = 1275 = "Fallen Soul (Normal)",
            # nez_mon735 "Rogue" 1243 - 161 = 1082 = "Rogue 1"; the earlier
            # append-order decode mislabelled every Nez treasure class.)
            result = [""]
            item_type_records, item_type_size = read_bin("itemtypes")
            if item_type_size != 228:
                raise ValueError(f"itemtypes: record size {item_type_size}, expected 228")
            for record in item_type_records:
                if record[0x1D]:
                    code = raw_code(record, 0)
                    result.extend(f"{code}{level}" for level in range(3, 97, 3))
            result.extend(zstr(record, 0, 32) for record in records)
        elif name == "items":
            result = []
            for item_table in ("weapons", "armor", "misc"):
                records, item_size = read_bin(item_table)
                if item_size != 424:
                    raise ValueError(
                        f"{item_table}: record size {item_size}, expected 424"
                    )
                result.extend(raw_code(record, 0x80) for record in records)
        elif name == "bodylocs":
            records, bodyloc_size = read_bin(name)
            if bodyloc_size != 4:
                raise ValueError(
                    f"bodylocs: record size {bodyloc_size}, expected 4"
                )
            result = [raw_code(record, 0) for record in records]
        else:
            header, rows = read_txt(name)
            rows = compiled_rows(rows)
            requested = IDENT_COLUMNS.get(name)
            if requested is None:
                index = 0
            else:
                lowered = [column.lower() for column in header]
                index = lowered.index(requested.lower())
            result = [row[index].strip() for row in rows]
            bin_path = EXCEL / f"{name}.bin"
            if bin_path.is_file():
                records, _ = read_bin(name)
                prefix = PREFIXES.get(name, f"nez_{name}")
                if len(result) < len(records):
                    result.extend(f"{prefix}{i}" for i in range(len(result), len(records)))
                result = result[: len(records)]
        self._cache[name] = result
        return result

    def resolve(self, name: str, value: int) -> str | None:
        table = self.get(name)
        return table[value] if 0 <= value < len(table) else None


def header_index(header: list[str], column: str) -> int | None:
    lowered = [item.lower() for item in header]
    try:
        return lowered.index(column.lower())
    except ValueError:
        return None


def aligned_pairs(
    header: list[str], rows: list[list[str]], records: list[bytes], column: str
) -> list[tuple[str, bytes]]:
    index = header_index(header, column)
    if index is None:
        return []
    rows = compiled_rows(rows)
    return [(rows[i][index].strip(), records[i]) for i in range(min(len(rows), len(records)))]


def choose_signedness(
    pairs: list[tuple[str, bytes]], offset: int, width: int
) -> tuple[bool, float]:
    known = [(parse_int(text), record) for text, record in pairs]
    known = [(value, record) for value, record in known if value is not None]
    if not known:
        return False, 0.0
    scores = {}
    for signed in (False, True):
        scores[signed] = sum(
            read_integer(record, offset, width, signed) == value
            for value, record in known
        )
    signed = scores[True] > scores[False]
    return signed, scores[signed] / len(known)


def reference_anchor(
    pairs: list[tuple[str, bytes]], offset: int, width: int
) -> tuple[dict[int, str], float]:
    observed: dict[int, set[str]] = defaultdict(set)
    comparable = 0
    for text, record in pairs:
        value = read_integer(record, offset, width, False)
        if text:
            # An empty scaffold cell is not evidence that the compiled index
            # is empty.  Nez often places its only surviving value in BIN at
            # exactly such positions; recording "" as an anchor erased it.
            observed[value].add(text)
            comparable += 1
    result = {
        value: next(iter(texts))
        for value, texts in observed.items()
        if len(texts) == 1
    }
    covered = sum(1 for text, record in pairs if text and read_integer(record, offset, width, False) in result)
    return result, (covered / comparable if comparable else 0.0)


def blank_reference_encoding(
    pairs: list[tuple[str, bytes]], offset: int, width: int, sentinel: int
) -> str | None:
    """'sentinel' when blank decoy cells are stored as the all-ones value,
    'zero' when they are stored as 0, None when the decoy has no blank cell
    in this column (nothing to learn from)."""
    as_sentinel = as_zero = 0
    for text, record in pairs:
        if text:
            continue
        value = read_integer(record, offset, width, False)
        if value == sentinel:
            as_sentinel += 1
        elif value == 0:
            as_zero += 1
    if as_sentinel == as_zero == 0:
        return None
    return "sentinel" if as_sentinel >= as_zero else "zero"


def blank_style(header: list[str], rows: list[list[str]]) -> dict[str, bool]:
    result = {}
    for index, column in enumerate(header):
        values = [row[index].strip() for row in rows]
        result[column.lower()] = values.count("") >= values.count("0")
    return result


def field_offset(table: str, field: Field) -> int:
    override = OFFSET_OVERRIDES.get((table, field.column.lower()))
    if override is not None:
        return override
    offset = field.offset
    if offset is None:
        raise ValueError(f"{table}.{field.column}: non-numeric offset {field.offset_token!r}")
    return offset


def direct_decoder(
    width: int, signed: bool, offset: int, blank_zero: bool
) -> Callable[[bytes, int], str]:
    def decode(record: bytes, _: int) -> str:
        value = read_integer(record, offset, width, signed)
        return "" if value == 0 and blank_zero else str(value)

    return decode


def make_decoder(
    table: str,
    field: Field,
    header: list[str],
    rows: list[list[str]],
    records: list[bytes],
    catalogs: Catalogs,
    styles: dict[str, bool],
) -> tuple[Callable[[bytes, int], str], dict[str, object]]:
    offset = field_offset(table, field)
    pairs = aligned_pairs(header, rows, records, field.column)
    blank_zero = styles.get(field.column.lower(), True)
    kind = field.kind

    if kind == "ASCII":
        length = ASCII_LENGTH_OVERRIDES.get(
            (table, field.column.lower()), int(field.param, 0) + 1
        )
        return (lambda record, _: zstr(record, offset, length)), {
            "type": "ascii",
            "offset": offset,
            "length": length,
        }
    if kind == "RAW":
        return (lambda record, _: raw_code(record, offset)), {
            "type": "raw4",
            "offset": offset,
        }
    if kind == "ASCIITOCODE":
        return (lambda record, _: raw_code(record, offset)), {
            "type": "raw4",
            "offset": offset,
        }
    if kind == "UNKNOWN2":
        return direct_decoder(1, False, offset, blank_zero), {
            "type": "u8",
            "offset": offset,
        }
    if kind == "BIT":
        bit = int(field.param, 0)
        byte_offset = offset + bit // 8
        bit_in_byte = bit % 8
        return (
            lambda record, _: "1" if (record[byte_offset] >> bit_in_byte) & 1 else "",
            {"type": "bit", "offset": byte_offset, "bit": bit_in_byte},
        )
    if kind in {"BYTE", "WORD", "DWORD", "DWORD2"}:
        width = {"BYTE": 1, "WORD": 2, "DWORD": 4, "DWORD2": 4}[kind]
        if kind == "DWORD" and table in UNSIGNED_DWORD_TABLES:
            signed, score = False, choose_signedness(pairs, offset, width)[1]
        elif kind == "DWORD":
            signed, score = True, choose_signedness(pairs, offset, width)[1]
        elif kind == "DWORD2":
            signed, score = False, choose_signedness(pairs, offset, width)[1]
        else:
            signed, score = choose_signedness(pairs, offset, width)
        return direct_decoder(width, signed, offset, blank_zero), {
            "type": ("i" if signed else "u") + str(width * 8),
            "offset": offset,
            "anchor_score": score,
        }
    if kind in {"NAMETOINDEX", "NAMETOINDEX2"}:
        if table == "monseq":
            anchors, score = reference_anchor(pairs, offset, 2)

            def decode(record: bytes, _: int) -> str:
                value = read_integer(record, offset, 2, False)
                if value == 0 and not anchors.get(value):
                    return ""
                return anchors.get(value, f"nez_sequence_{value}")

            return decode, {
                "type": "monseq-name-index",
                "offset": offset,
                "anchor_score": score,
            }
        catalog = catalogs.get(table)
        return (
            lambda _record, row_index: catalog[row_index]
            if row_index < len(catalog)
            else f"nez_{table}{row_index}",
            {"type": "identity", "offset": offset},
        )
    if kind in {
        "CODETOBYTE",
        "CODETOWORD",
        "NAMETOWORD",
        "NAMETOWORD2",
        "NAMETODWORD",
        "KEYTOWORD",
    }:
        width = {
            "CODETOBYTE": 1,
            "CODETOWORD": 2,
            "NAMETOWORD": 2,
            "NAMETOWORD2": 1,
            "NAMETODWORD": 4,
            "KEYTOWORD": 2,
        }[kind]
        sentinel = (1 << (width * 8)) - 1
        anchors, score = reference_anchor(pairs, offset, width)
        target = "@tbl" if kind == "KEYTOWORD" else linker_name(field.linker)
        # How this column encodes an empty cell in the BIN: when the decoy
        # TXT is blank the record holds the sentinel (then a stored 0 is a
        # real reference to catalog row 0: skeleton1, Attack, ac, whit, DT)
        # or it holds 0 (then 0 means blank).
        blank_encoding = blank_reference_encoding(pairs, offset, width, sentinel)

        def decode(record: bytes, _: int) -> str:
            value = read_integer(record, offset, width, False)
            if value == sentinel:
                return ""
            if target == "@tbl":
                if value in anchors:
                    return anchors[value]
                if value == 0 and blank_zero:
                    return ""
                return catalogs.tbl_ids.get(value, f"__tblid_{value}")
            if target:
                # Row-number catalogs are authoritative (audit 2026-09-05:
                # every linker's index space verified against the BIN's own
                # identifiers).  Anchors learned from the decoy TXT come
                # second: where Nez re-pointed an official row they had
                # learned "new value -> old name" and rewrote 1,970 cells
                # (levels monster lists, superuniques Baal waves, hireling
                # skills, gems, monprop, magicsuffix etype, ... ) back to
                # vanilla, exactly as with treasureclassex (+161).
                if value == 0:
                    if blank_encoding == "zero" or (blank_encoding is None and blank_zero):
                        return ""
                resolved = catalogs.resolve(target, value)
                if resolved is not None:
                    return resolved
            if value in anchors:
                return anchors[value]
            if value == 0 and blank_zero:
                return ""
            return f"__{target or 'ref'}_{value}"

        return decode, {
            "type": f"ref-u{width * 8}",
            "offset": offset,
            "target": target,
            "anchor_score": score,
        }
    if kind == "UNKNOWN3":
        # The items linker stores the unified weapons+armor+misc row number.
        # It is a signed DWORD; -1 represents an empty rune slot.
        target = linker_name(field.linker)

        def decode(record: bytes, _: int) -> str:
            value = read_integer(record, offset, 4, True)
            if value < 0:
                return ""
            if target:
                resolved = catalogs.resolve(target, value)
                if resolved is not None:
                    return resolved
            return f"__{target or 'ref'}_{value}"

        return decode, {
            "type": "ref-i32",
            "offset": offset,
            "target": target,
        }
    if kind == "CALCTODWORD":
        if "ItemParamLinker" in field.linker:
            # This linker stores a numeric value, or a resolved skill/state/
            # monster-type row number, directly in the DWORD. It is not an AST.
            score = choose_signedness(pairs, offset, 4)[1]
            return direct_decoder(4, True, offset, blank_zero), {
                "type": "item-param-i32",
                "offset": offset,
                "anchor_score": score,
            }
        if not TABLES[table].calc_blob:
            raise ValueError(f"{table}.{field.column}: calc without a code blob")
        blob = (EXCEL / TABLES[table].calc_blob).read_bytes()

        def decode(record: bytes, _: int) -> str:
            value = read_integer(record, offset, 4, True)
            if value == -1:
                return ""
            calcdec.VARS = dict(
                calcdec.MISSILE_VARS
                if TABLES[table].calc_context == "missile"
                else calcdec.SKILL_VARS
            )
            result, error = calcdec.decompile(
                blob,
                value,
                {
                    "skill": catalogs.get("skills"),
                    "miss": catalogs.get("missiles"),
                    "stat": catalogs.get("itemstatcost"),
                },
                TABLES[table].calc_context,
            )
            return result if result is not None else f"__calc_{value}_{error or 'unresolved'}"

        return decode, {
            "type": "calc",
            "offset": offset,
            "blob": TABLES[table].calc_blob,
        }
    if kind == "CUSTOMLINK" and table == "monstats" and field.column.lower().startswith("sk"):
        position = int(field.offset_token, 0)
        mode_offset = 0x180 + position
        sequence_offset = 0x188 + 2 * position
        modes = catalogs.get("monmode")
        sequences = catalogs.get("monseq")

        def decode(record: bytes, _: int) -> str:
            skill = read_integer(record, 0x170 + 2 * position, 2, True)
            if skill < 0:
                return ""
            mode = record[mode_offset]
            sequence = read_integer(record, sequence_offset, 2, True)
            if mode == 14 and sequence >= 0:
                return sequences[sequence] if sequence < len(sequences) else f"nez_seq{sequence}"
            return modes[mode] if mode < len(modes) else f"__monmode_{mode}"

        return decode, {
            "type": "monstats-skill-mode",
            "mode_offset": mode_offset,
            "sequence_offset": sequence_offset,
        }
    if kind == "CUSTOMLINK" and table == "monpreset":
        # DATATBLS_MonPresetPlaceLinker writes [act:u8, kind:u8, id:u16].
        # kind 0 = monplace, 1 = monstats, 2 = superuniques.
        targets = {0: "monplace", 1: "monstats", 2: "superuniques"}

        def decode(record: bytes, _: int) -> str:
            kind_id = record[1]
            row_id = read_integer(record, 2, 2, False)
            target = targets.get(kind_id)
            if target:
                resolved = catalogs.resolve(target, row_id)
                if resolved is not None:
                    return resolved
            return f"nez_monpreset_{kind_id}_{row_id}"

        return decode, {
            "type": "monpreset-place-link",
            "kind_offset": 1,
            "id_offset": 2,
            "targets": targets,
        }
    if kind == "CUSTOMLINK" and table == "monstats2":
        position = int(field.offset_token, 0)
        count_offset = 0x15 + position
        choices_offset = 0x26 + 12 * position
        components = catalogs.get("compcode")

        def decode(record: bytes, _: int) -> str:
            count = min(record[count_offset], 12)
            result = []
            for component in record[choices_offset : choices_offset + count]:
                if component == 0xFF:
                    continue
                result.append(
                    components[component]
                    if component < len(components)
                    else f"nez_comp{component}"
                )
            return ",".join(result)

        return decode, {
            "type": "monstats2-component-list",
            "count_offset": count_offset,
            "choices_offset": choices_offset,
            "max_choices": 12,
        }
    raise ValueError(f"{table}.{field.column}: unsupported field type {kind}")


def compare_value(expected: str, actual: str, metadata: dict[str, object]) -> bool:
    expected = expected.strip()
    actual = actual.strip()
    if metadata["type"] == "calc":
        # Compiled expressions lose whitespace and sometimes source spelling.
        normalize = lambda value: re.sub(r"\s+", "", value).lower()
        return normalize(expected) == normalize(actual)
    if expected in {"", "0"} and actual in {"", "0"}:
        return True
    return expected.lower() == actual.lower()


def decode_table(name: str, catalogs: Catalogs) -> dict[str, object]:
    header, decoy_rows = read_txt(TABLES[name].txt_name or name)
    records, record_size = read_bin(name)
    expected_size = TABLES[name].record_size
    if record_size != expected_size:
        raise ValueError(f"{name}: record size {record_size}, expected {expected_size}")

    fields = extract_fields(name)
    # Nez's legacy levels.txt stops at mon10/nmon10/umon10, but the compiler
    # record contains the complete 25-slot arrays.  Those populated BIN-only
    # columns are valid D2R columns, so retain them in the recovered schema.
    if name in {"levels", "leveldefs"}:
        schema_fields = extract_fields("levels")
        existing = {column.lower() for column in header}
        extras = [field.column for field in schema_fields if field.column.lower() not in existing]
        if extras:
            header.extend(extras)
            for row in decoy_rows:
                row.extend([""] * len(extras))
    styles = blank_style(header, decoy_rows)
    by_column = {field.column.lower(): field for field in fields}

    # Row IDs are stored even though the original Skills.txt exposes them as a
    # second column, not as an explicit compiler field.
    synthetic_fields: dict[str, Field] = {}
    if name == "skills":
        synthetic_fields["id"] = Field("Id", "WORD", "0", "0", "NULL")
    if name == "monstats":
        synthetic_fields["hcidx"] = Field("hcIdx", "WORD", "0", "0", "NULL")

    decoders: dict[str, Callable[[bytes, int], str]] = {}
    metadata: dict[str, dict[str, object]] = {}
    errors = []
    for column in header:
        if not column or column.startswith("*"):
            continue
        field = by_column.get(column.lower()) or synthetic_fields.get(column.lower())
        if field is None:
            continue
        try:
            decoder, info = make_decoder(
                name, field, header, decoy_rows, records, catalogs, styles
            )
        except Exception as exc:  # retain a complete audit instead of hiding a column
            errors.append(f"{column}: {exc}")
            continue
        decoders[column.lower()] = decoder
        metadata[column.lower()] = info

    known_rows = compiled_rows(decoy_rows)
    output_rows = []
    for row_index, record in enumerate(records):
        row = []
        for column_index, column in enumerate(header):
            decoder = decoders.get(column.lower())
            if decoder is not None:
                row.append(decoder(record, row_index))
            elif row_index < len(known_rows):
                # Non-compiled comments/source-only columns are retained only
                # for the known vanilla prefix. No value is invented for Nez.
                row.append(known_rows[row_index][column_index].strip())
            else:
                row.append("")
        output_rows.append(row)

    # These labels are source-only columns: the compiler stores records in
    # level order and does not duplicate the index in each BIN record.  Extend
    # the deterministic labels beyond the short TXT scaffold instead of
    # leaving hundreds of valid recovered rows without an identity.
    if name == "experience":
        level_column = header_index(header, "Level")
        if level_column is not None:
            for row_index, row in enumerate(output_rows):
                row[level_column] = "MaxLvl" if row_index == 0 else str(row_index - 1)
    elif name == "monlvl":
        level_column = header_index(header, "Level")
        if level_column is not None:
            for row_index, row in enumerate(output_rows):
                row[level_column] = str(row_index)

    OUT.mkdir(parents=True, exist_ok=True)
    output_path = OUT / f"{name}.txt"
    with output_path.open("w", encoding="cp1252", errors="replace", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\r\n")
        writer.writerow(header)
        writer.writerows(output_rows)

    compiled_columns = []
    exact_columns = []
    column_scores = {}
    changed_cells = 0
    recovered_from_blank = 0
    changed_row_ids: set[int] = set()
    for column_index, column in enumerate(header):
        key = column.lower()
        if key not in decoders:
            continue
        compiled_columns.append(column)
        comparable = min(len(known_rows), len(output_rows))
        matches = 0
        for i in range(comparable):
            expected = known_rows[i][column_index]
            actual = output_rows[i][column_index]
            if compare_value(expected, actual, metadata[key]):
                matches += 1
            else:
                changed_cells += 1
                changed_row_ids.add(i)
                if not expected.strip() and actual.strip():
                    recovered_from_blank += 1
        score = matches / comparable if comparable else 0.0
        column_scores[column] = score
        if score == 1.0:
            exact_columns.append(column)

    custom_start = min(len(known_rows), len(output_rows))
    custom_rows = output_rows[custom_start:]
    important = {
        "uniqueitems": ["lvl", "lvl req", "rarity", "enabled", "code"],
        "skills": ["anim", "maxlvl", "reqlevel", "skilldesc", "EType"],
        "monstats": ["Level", "Level(N)", "Level(H)", "Exp", "Exp(N)", "Exp(H)"],
        "runes": ["complete", "rune1", "rune2", "rune3", "rune4", "rune5", "rune6"],
        "monequip": ["monster", "item1", "loc1", "item2", "loc2", "item3", "loc3"],
        "missiles": ["SubMissile2", "EType", "Skill", "CelFile", "DmgSymPerCalc", "EDmgSymPerCalc"],
        "skilldesc": ["str name", "str long", "descmissile1", "desccalca1", "desccalcb1"],
        "itemstatcost": ["add", "multiply", "op base", "descstr2", "op stat1", "op stat2", "op stat3"],
        "properties": ["stat5", "stat6", "stat7", "func5", "func6", "func7"],
        "states": ["stat", "removerlay", "offsound", "missile", "skill", "itemtype"],
        "weapons": ["code", "namestr", "level", "levelreq", "type", "invfile"],
        "armor": ["code", "namestr", "level", "levelreq", "type", "invfile"],
        "misc": ["code", "namestr", "level", "levelreq", "type", "invfile"],
        "magicprefix": ["name", "spawnable", "level", "mod1code", "mod2code", "mod3code"],
        "magicsuffix": ["name", "spawnable", "level", "mod1code", "mod2code", "mod3code"],
        "automagic": ["name", "spawnable", "level", "mod1code", "mod2code", "mod3code"],
        "sets": ["index", "name", "fcode1", "fcode8"],
        "setitems": ["index", "item", "set", "lvl", "lvl req", "prop1", "aprop5b"],
        "gems": ["name", "code", "weaponMod1Code", "helmMod1Code", "shieldMod1Code"],
        "itemtypes": ["Code", "Equiv1", "Equiv2", "BodyLoc1", "StorePage"],
        "rareprefix": ["name", "version", "itype1", "etype1"],
        "raresuffix": ["name", "version", "itype1", "etype1"],
        "qualityitems": ["nummods", "mod1code", "mod2code", "effect1", "effect2"],
        "monstats2": ["HDv", "TRv", "RHv", "S1v", "ResurrectMode", "ResurrectSkill"],
        "monprop": ["Id", "prop1", "prop1 (N)", "prop1 (H)", "chance1", "chance1 (H)"],
        "objects": ["Id", "Token", "Selectable0", "FrameCnt0", "OperateFn", "AutoMap"],
        "objgroup": ["ID0", "ID1", "ID2", "ID3", "ID4", "ID5", "ID6", "ID7"],
        "shrines": ["Code", "Arg0", "Arg1", "Duration in frames", "LevelMin"],
        "overlay": ["overlay", "Filename", "Frames", "AnimRate", "NumDirections"],
        "lvltypes": ["Id", "File 1", "File 2", "File 31", "File 32", "Act", "Expansion"],
        "lvlprest": ["Def", "LevelId", "Files", "File1", "File2", "File5", "File6"],
        "lvlwarp": ["Id", "SelectX", "ExitWalkX", "LitVersion", "Direction", "UniqueId"],
        "lvlmaze": ["Level", "Rooms", "Rooms(N)", "Rooms(H)", "SizeX", "SizeY"],
        "lvlsub": ["Type", "File", "Dt1Mask", "Prob0", "Trials0", "Max0"],
        "automap": ["LevelName", "TileName", "Style", "StartSequence", "EndSequence", "Cel1", "Cel4"],
        "levels": ["Id", "MonLvl1Ex", "MonDen(H)", "mon1", "nmon1", "umon1", "camt1", "camt4", "LevelName"],
        "leveldefs": ["QuestFlag", "Layer", "SizeX", "SizeX(H)", "LevelType", "Vis0", "Warp0", "Portal", "LOSDraw"],
    }.get(name, [field.column for field in fields[:8]])
    recovered = {}
    for column in important:
        index = header_index(header, column)
        if index is not None:
            recovered[column] = sum(bool(row[index].strip()) for row in custom_rows)

    layout_path = OUT / f"{name}.layout.json"
    layout_path.write_text(
        json.dumps(
            {
                "source": str(TABLES[name].source.relative_to(ROOT)),
                "record_size": record_size,
                "record_count": len(records),
                "fields": {column: metadata[column.lower()] for column in compiled_columns},
                "errors": errors,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    return {
        "table": name,
        "record_count": len(records),
        "record_size": record_size,
        "known_rows": len(known_rows),
        "custom_rows": len(custom_rows),
        "source_fields": len(fields),
        "decoded_columns": len(compiled_columns),
        "exact_columns": len(exact_columns),
        "changed_cells_vs_scaffold": changed_cells,
        "changed_rows_vs_scaffold": len(changed_row_ids),
        "nonblank_cells_recovered_from_blank": recovered_from_blank,
        "min_anchor_score": min(column_scores.values()) if column_scores else 0.0,
        "columns_below_95pct": {
            column: round(score, 4)
            for column, score in column_scores.items()
            if score < 0.95
        },
        "important_custom_nonblank": recovered,
        "errors": errors,
        "output": str(output_path.relative_to(ROOT)),
    }


def merge_levels_tables() -> Path:
    """Recombine levels.bin and leveldefs.bin into the original column space."""

    levels_path = OUT / "levels.txt"
    defs_path = OUT / "leveldefs.txt"

    def load(path: Path) -> tuple[list[str], list[list[str]]]:
        with path.open("r", encoding="cp1252", errors="replace", newline="") as stream:
            rows = list(csv.reader(stream, delimiter="\t"))
        return rows[0], rows[1:]

    header, level_rows = load(levels_path)
    defs_header, defs_rows = load(defs_path)
    if header != defs_header or len(level_rows) != len(defs_rows):
        raise ValueError("levels/leveldefs recovered tables do not align")

    defs_columns = {field.column.lower() for field in extract_fields("leveldefs")}
    merged_rows = []
    for level_row, defs_row in zip(level_rows, defs_rows):
        merged_rows.append(
            [
                defs_row[index] if column.lower() in defs_columns else level_row[index]
                for index, column in enumerate(header)
            ]
        )

    output = OUT / "levels_merged.txt"
    with output.open("w", encoding="cp1252", errors="replace", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\r\n")
        writer.writerow(header)
        writer.writerows(merged_rows)
    return output


def main() -> None:
    catalogs = Catalogs()
    reports = [decode_table(name, catalogs) for name in TABLES]
    reports.append(cubedec.run())
    levels_merged = merge_levels_tables()
    report_path = OUT / "report.json"
    report_path.write_text(json.dumps(reports, indent=2, ensure_ascii=False), encoding="utf-8")
    for report in reports:
        print(
            f"{report['table']}: records={report['record_count']} "
            f"size={report['record_size']} decoded={report['decoded_columns']} "
            f"exact={report['exact_columns']} custom={report['custom_rows']}"
        )
        print("  important custom nonblank:", report["important_custom_nonblank"])
        if report["columns_below_95pct"]:
            print("  below 95%:", report["columns_below_95pct"])
        if report["errors"]:
            print("  errors:", report["errors"])
    print(f"levels merged: {levels_merged}")
    print(f"report: {report_path}")


if __name__ == "__main__":
    main()
