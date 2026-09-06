# -*- coding: utf-8 -*-
"""Decompiler for D2 1.10 compiled calc bytecode (*code.bin blobs).

Grammar (from Fog's 1.10f FOGASTType and evaluator):
  00              end of expression
  01 n            call builtin #n (pops its args, pushes result)
  02              parenthesis/group boundary (no value of its own)
  04/05/06 value  linked parameter id as u8/u16/u32
  07/08/09 value  raw constant as i8/i16/i32
  0A..16          operators
Cells in records store i32 byte offsets into the blob; -1 = empty.
"""
import struct

ARITY = {
    0x01: 1,
    0x04: 1,
    0x05: 2,
    0x06: 4,
    0x07: 1,
    0x08: 2,
    0x09: 4,
}

# operator opcodes: op -> (symbol, nargs, precedence)
# 0x0A='<' 0x11='-' 0x12='*' 0x13='/' 0x10='+' 0x15=unary minus 0x16=ternary:
# all verified against vanilla expression pairs; the other comparisons follow
# the same opcode block (provisional until observed).
OPS = {
    0x10: ('+', 2, 4),
    0x11: ('-', 2, 4),
    0x12: ('*', 2, 5),
    0x13: ('/', 2, 5),
    0x14: ('^', 2, 6),
    0x0A: ('<', 2, 3),
    0x0B: ('>', 2, 3),    # provisional
    0x0C: ('<=', 2, 3),   # provisional
    0x0D: ('>=', 2, 3),   # provisional
    0x0E: ('==', 2, 3),   # provisional
    0x0F: ('!=', 2, 3),   # provisional
    0x15: ('neg', 1, 6),  # unary minus (verified: push 1, 0x15 -> -1)
    0x16: ('?:', 3, 1),   # ternary (verified)
}

# builtin functions: id -> (name, nargs, style)
# fn0=min fn1=max fn2=rand (verified); fn3/fn5 = skill accessors (verified via
# skill-id/field anchors; both render as skill('name'.field)).
FUNCS = {
    0: ('min', 2, 'plain'),
    1: ('max', 2, 'plain'),
    2: ('rand', 2, 'plain'),
    3: ('skill', 2, 'skill'),
    4: ('miss', 2, 'miss'),
    5: ('stat', 2, 'stat'),
    6: ('sklvl', 3, 'sklvl'),
}

# linked variable ids per context (verified by vanilla anchor votes)
SKILL_VAR_CODES = (
    'ln12 dm12 ln34 dm34 ln56 dm56 ln78 dm78 '
    'par1 par2 par3 par4 par5 par6 par7 par8 '
    'lvl edmn edmx edln toht mana mps math madm macr '
    'm1en m1ex m1el m2en m2ex m2el m3en m3ex m3el '
    'm1rn m2rn m3rn edns edxs ulvl blvl usmc '
    'm1eo m1ey m2eo m2ey me3o me3y enma exma edma enms exms '
    'len clc1 clc2 clc3 clc4 rng ast1 ast2 ast3 ast4 ast5 ast6 '
    'pst1 pst2 pst3 pst4 pst5 pets skpt'
).split()
MISSILE_VAR_CODES = (
    'par1 par2 par3 par4 par5 cpa1 cpa2 cpa3 cpa4 cpa5 '
    'hpa1 hpa2 hpa3 chp1 chp2 chp3 dpa1 dpa2 lvl edmn edmx edln '
    'edns edxs damn damx dmns dmxs rang sl12 sd12 sl34 sd34 '
    'cl12 cd12 cl34 cd34 shl1 shd1 chl1 chd1 dl12 dd12'
).split()
SKILL_VARS = dict(enumerate(SKILL_VAR_CODES))
MISSILE_VARS = dict(enumerate(MISSILE_VAR_CODES))

# active variable table (assign per file before decompiling)
VARS = {}

# skill()-style field ids share the skill variable table
FIELDS = SKILL_VARS
STAT_FIELDS = {0: 'accr', 1: 'base', 2: 'mod'}

class Expr:
    __slots__ = ('text', 'prec')
    def __init__(self, text, prec=9):
        self.text = text
        self.prec = prec
    def wrap(self, minprec):
        return '(%s)' % self.text if self.prec < minprec else self.text

def segment_starts(blob):
    starts = []
    i = 0
    cur = 0
    while i < len(blob):
        op = blob[i]
        if op == 0x00:
            starts.append(cur)
            i += 1
            cur = i
        else:
            i += 1 + ARITY.get(op, 0)
    return starts

def decompile(blob, off, names=None, context='skill'):
    """Decode one expression.

    ``context`` selects the callback table used by the source TXT compiler.
    Item formulas use callback 3 for ``stat`` while skill/missile formulas use
    callback 3 for ``skill``.
    """
    st = []
    i = off
    try:
        while i < len(blob):
            op = blob[i]
            i += 1
            if op == 0x00:
                break
            elif op == 0x02:
                # AST_Parenthesis_Open can survive in the compiled stream when
                # Fog flushes an outer/grouping marker.  It does not consume or
                # produce a value; retaining the stack reconstructs the source
                # expression around that group.
                continue
            elif op in (0x07, 0x08, 0x09):
                fmt = {0x07: '<b', 0x08: '<h', 0x09: '<i'}[op]
                size = {0x07: 1, 0x08: 2, 0x09: 4}[op]
                st.append(Expr(str(struct.unpack_from(fmt, blob, i)[0])))
                i += size
            elif op in (0x04, 0x05, 0x06):
                fmt = {0x04: '<B', 0x05: '<H', 0x06: '<I'}[op]
                size = {0x04: 1, 0x05: 2, 0x06: 4}[op]
                v = struct.unpack_from(fmt, blob, i)[0]
                i += size
                st.append(Expr(VARS.get(v, 'var%d' % v)))
            elif op == 0x01:
                f = blob[i]; i += 1
                funcs = FUNCS
                if context == 'item':
                    funcs = dict(FUNCS)
                    funcs[3] = ('stat', 2, 'stat')
                name, nargs, style = funcs.get(f, ('func%d' % f, 2, 'plain'))
                args = [st.pop() for _ in range(nargs)][::-1]
                if style in ('skill', 'miss', 'stat'):
                    ent = args[0].text
                    fld = args[1].text
                    try:
                        idx = int(ent)
                        tab = (names or {}).get(style)
                        if tab is not None and 0 <= idx < len(tab):
                            ent = "'%s'" % tab[idx]
                    except ValueError:
                        pass
                    field_table = {
                        'skill': FIELDS,
                        'miss': MISSILE_VARS,
                        'stat': STAT_FIELDS,
                    }[style]
                    try:
                        fldname = field_table.get(int(fld), fld)
                    except ValueError:
                        fldname = fld
                    st.append(Expr("%s(%s.%s)" % (name, ent, fldname)))
                elif style == 'sklvl':
                    ent = args[0].text
                    try:
                        idx = int(ent)
                        tab = (names or {}).get('skill')
                        if tab is not None and 0 <= idx < len(tab):
                            ent = "'%s'" % tab[idx]
                    except ValueError:
                        pass
                    st.append(Expr('sklvl(%s,%s,%s)' %
                                   (ent, args[1].text, args[2].text)))
                else:
                    st.append(Expr('%s(%s)' % (name, ','.join(a.text for a in args))))
            elif op in OPS:
                sym, nargs, prec = OPS[op]
                if nargs == 1:
                    a = st.pop()
                    st.append(Expr('-%s' % a.wrap(prec), prec))
                elif nargs == 3:
                    c = st.pop(); b = st.pop(); a = st.pop()
                    st.append(Expr('%s ? %s : %s' % (a.wrap(2), b.text, c.text), 1))
                else:
                    b = st.pop(); a = st.pop()
                    st.append(Expr('%s%s%s' % (a.wrap(prec), sym, b.wrap(prec + 1)), prec))
            else:
                return None, 'unknown op 0x%02X @%d' % (op, i - 1)
    except IndexError:
        return None, 'stack underflow @%d' % i
    if len(st) != 1:
        return None, 'stack depth %d' % len(st)
    return st[0].text, None
