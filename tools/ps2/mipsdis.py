"""Minimal MIPS (EE) disassembler for reading code around a patch site (common opcodes only).

  python -X utf8 -I tools/ps2/mipsdis.py ELF START END      (addresses in hex; ELF loaded at 0x100000, file 0x1000)
"""
import struct
import sys

R = "zero at v0 v1 a0 a1 a2 a3 t0 t1 t2 t3 t4 t5 t6 t7 s0 s1 s2 s3 s4 s5 s6 s7 t8 t9 k0 k1 gp sp fp ra".split()
SPECIAL = {0x00: "sll", 0x02: "srl", 0x03: "sra", 0x04: "sllv", 0x06: "srlv", 0x07: "srav", 0x08: "jr",
           0x09: "jalr", 0x0A: "movz", 0x0B: "movn", 0x10: "mfhi", 0x12: "mflo", 0x14: "dsllv", 0x18: "mult",
           0x19: "multu", 0x1A: "div", 0x1B: "divu", 0x20: "add", 0x21: "addu", 0x22: "sub", 0x23: "subu",
           0x24: "and", 0x25: "or", 0x26: "xor", 0x27: "nor", 0x2A: "slt", 0x2B: "sltu", 0x2D: "daddu",
           0x2F: "dsubu", 0x38: "dsll", 0x3A: "dsrl", 0x3B: "dsra", 0x3C: "dsll32", 0x3E: "dsrl32", 0x3F: "dsra32"}
IMM = {0x08: "addi", 0x09: "addiu", 0x0A: "slti", 0x0B: "sltiu", 0x0C: "andi", 0x0D: "ori", 0x0E: "xori",
       0x19: "daddiu"}
MEM = {0x20: "lb", 0x21: "lh", 0x23: "lw", 0x24: "lbu", 0x25: "lhu", 0x28: "sb", 0x29: "sh", 0x2B: "sw",
       0x37: "ld", 0x3F: "sd", 0x1E: "lq", 0x1F: "sq", 0x31: "lwc1", 0x39: "swc1"}


def dis(w, a):
    op, rs, rt, rd, sa, fn = w >> 26, (w >> 21) & 31, (w >> 16) & 31, (w >> 11) & 31, (w >> 6) & 31, w & 63
    imm = w & 0xFFFF
    simm = imm - 0x10000 if imm & 0x8000 else imm
    if w == 0:
        return "nop"
    if op == 0:
        n = SPECIAL.get(fn, "special.%x" % fn)
        if fn in (0, 2, 3, 0x38, 0x3A, 0x3B, 0x3C, 0x3E, 0x3F):
            return "%s %s, %s, %d" % (n, R[rd], R[rt], sa)
        if fn == 8:
            return "jr %s" % R[rs]
        if fn == 9:
            return "jalr %s, %s" % (R[rd], R[rs])
        if fn in (0x10, 0x12):
            return "%s %s" % (n, R[rd])
        if fn in (0x18, 0x19, 0x1A, 0x1B):
            return "%s %s, %s" % (n, R[rs], R[rt])
        return "%s %s, %s, %s" % (n, R[rd], R[rs], R[rt])
    if op == 0x1C and fn in (0x18, 0x1A, 0x1B, 0x10, 0x12):
        return {0x18: "mult1", 0x1A: "div1", 0x1B: "divu1", 0x10: "mfhi1", 0x12: "mflo1"}[fn] + " %s, %s, %s" % (
            R[rd], R[rs], R[rt])
    if op == 2 or op == 3:
        return "%s 0x%x" % ("j" if op == 2 else "jal", (a & 0xF0000000) | ((w & 0x3FFFFFF) << 2))
    if op in (4, 5, 6, 7, 0x14, 0x15):
        n = {4: "beq", 5: "bne", 6: "blez", 7: "bgtz", 0x14: "beql", 0x15: "bnel"}[op]
        return "%s %s, %s, 0x%x" % (n, R[rs], R[rt], a + 4 + simm * 4)
    if op == 1:
        n = {0: "bltz", 1: "bgez", 2: "bltzl", 3: "bgezl"}.get(rt, "regimm.%x" % rt)
        return "%s %s, 0x%x" % (n, R[rs], a + 4 + simm * 4)
    if op == 0x0F:
        return "lui %s, 0x%x" % (R[rt], imm)
    if op in IMM:
        return "%s %s, %s, %s" % (IMM[op], R[rt], R[rs], hex(imm) if op in (0xC, 0xD, 0xE) else simm)
    if op in MEM:
        reg = ("f%d" % rt) if op in (0x31, 0x39) else R[rt]
        return "%s %s, %d(%s)" % (MEM[op], reg, simm, R[rs])
    if op == 0x11:
        return "cop1 %08x" % w
    return ".word 0x%08x" % w


def main(argv):
    b = open(argv[0], "rb").read()
    s, e = int(argv[1], 16), int(argv[2], 16)
    for a in range(s, e, 4):
        w = struct.unpack_from("<I", b, a - 0x100000 + 0x1000)[0]
        print("%08x  %08x  %s" % (a, w, dis(w, a)))


if __name__ == "__main__":
    main(sys.argv[1:])
