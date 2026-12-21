"""Cryptography chapters 6 to 9 worked out step by step (Stallings, the course's slides
Ch06-AES, Ch07-Modes of Operation, Ch08-Stream Ciphers and PRNGs, Ch09-Public-Key
Cryptography and RSA, and the RC4 example).

Every function computes exactly and returns its steps; the same steps are the table
figures videos show (registered at the end as explainer kinds). The defaults are the
course's own examples:

    AES      ShiftRows of the slide's state, MixColumns of the column 87 6E 46 A6,
             the S-box (built from the GF(2^8) inverse and the affine map, so it
             matches the slide's table), key expansion of a 128-bit key
    modes    ECB, CBC, CFB, OFB, CTR on 8-bit blocks with a small toy cipher (said
             in the figure: the course's block cipher is too big to follow by hand)
    PRNGs    LFSR b4 = b1 xor b0 from seed 0001 (period 15), LCG, Blum Blum Shub
    RC4      the 8 x 3-bit example: K = [1 2 3 6], P = [1 2 2 2] -> C = [4 3 2 3]
    RSA      key generation from p, q, e (course_facts.rsa has the video's numbers)
"""
from math import gcd


MAX_ROWS = 64


# ---------- GF(2^8) and the AES S-box ----------
AES_MODULUS = 0x11B                       # x^8 + x^4 + x^3 + x + 1


def gf_mul(a, b, modulus=AES_MODULUS):
    """a times b in GF(2^8): shift and XOR, reduced by the AES polynomial."""
    out = 0
    while b:
        if b & 1:
            out ^= a
        a <<= 1
        if a & 0x100:
            a ^= modulus
        b >>= 1
    return out


def gf_inverse(a):
    """The multiplicative inverse of a in GF(2^8) ({00} maps to itself)."""
    if a == 0:
        return 0
    return next(b for b in range(1, 256) if gf_mul(a, b) == 1)


def _affine(b):
    """b'_i = b_i ^ b_(i+4) ^ b_(i+5) ^ b_(i+6) ^ b_(i+7) ^ c_i, c = {63}."""
    out = 0
    for i in range(8):
        bit = (b >> i) ^ (b >> ((i + 4) % 8)) ^ (b >> ((i + 5) % 8)) ^ (b >> ((i + 6) % 8)) ^ (b >> ((i + 7) % 8))
        bit = (bit ^ (0x63 >> i)) & 1
        out |= bit << i
    return out


SBOX = [_affine(gf_inverse(x)) for x in range(256)]
INV_SBOX = [SBOX.index(y) for y in range(256)]
RCON = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36]
MIX = [[2, 3, 1, 1], [1, 2, 3, 1], [1, 1, 2, 3], [3, 1, 1, 2]]


def _byte(text):
    t = str(text).strip().lower().replace("{", "").replace("}", "")
    t = t[2:] if t.startswith("0x") else t
    v = int(t, 16)
    if not 0 <= v <= 255:
        raise ValueError(f"{text} is not one byte (00 to FF)")
    return v


def _bytes(text, count=None):
    parts = str(text).replace(",", " ").split()
    if len(parts) == 1 and len(parts[0]) > 2:                 # "876e46a6"
        s = parts[0][2:] if parts[0].lower().startswith("0x") else parts[0]
        parts = [s[k:k + 2] for k in range(0, len(s), 2)]
    out = [_byte(p) for p in parts]
    if count and len(out) != count:
        raise ValueError(f"give {count} bytes in hex, got {len(out)}")
    return out


def h(v):
    return f"{v:02X}"


def aes_subbytes(byte: str) -> dict:
    """AES SubBytes of one byte: the left 4 bits pick the S-box row, the right 4 bits
    the column. Also how the S-box value is made: the inverse in GF(2^8), then the
    affine transformation with the constant {63}. Example: {95} -> {2A}."""
    b = _byte(byte)
    inv = gf_inverse(b)
    return {"byte": h(b), "row": h(b >> 4)[1], "column": h(b & 15)[1], "inverse_in_GF(2^8)": h(inv),
            "after_affine_with_63": h(SBOX[b]), "result": h(SBOX[b]), "inverse_sbox_check": h(INV_SBOX[SBOX[b]])}


def aes_affine(byte: str = "8A") -> list:
    """The affine transformation bit by bit: [(i, the 5 bits of the byte that are XORed, the bit
    of 63, the new bit)] for i = 0 to 7 (Stallings: b'i = bi xor b(i+4) xor b(i+5) xor b(i+6) xor b(i+7) xor ci)."""
    b = _byte(byte)
    rows = []
    for i in range(8):
        bits = [b >> ((i + k) % 8) & 1 for k in (0, 4, 5, 6, 7)]
        rows.append((i, bits, 0x63 >> i & 1, (sum(bits) + (0x63 >> i & 1)) % 2))
    return rows


def _state(text):
    """16 bytes, column by column (the slides' state)."""
    b = _bytes(text, 16)
    return [[b[c * 4 + r] for c in range(4)] for r in range(4)]


def _rows_text(state):
    return [" ".join(h(v) for v in row) for row in state]


SLIDE_STATE = "32 43 f6 a8 88 5a 30 8d 31 31 98 2a e0 37 07 39"     # slide 20, column by column


def aes_shiftrows(state: str = SLIDE_STATE, inverse: bool = False) -> dict:
    """AES ShiftRows: row r of the 4x4 state is shifted r bytes circularly to the left
    (InvShiftRows: to the right). state: 16 bytes in hex, column by column."""
    s = _state(state)
    out = [row[r:] + row[:r] if not inverse else row[-r:] + row[:-r] if r else row for r, row in enumerate(s)]
    return {"before": _rows_text(s), "after": _rows_text(out),
            "steps": [f"row {r}: {'no change' if r == 0 else f'shift by {r}'}: {a} -> {b}"
                      for r, (a, b) in enumerate(zip(_rows_text(s), _rows_text(out)))]}


def aes_mixcolumn(column: str = "87 6e 46 a6") -> dict:
    """AES MixColumns of one state column: each new byte is a row of the matrix
    [02 03 01 01; 01 02 03 01; 01 01 02 03; 03 01 01 02] times the column, in GF(2^8)
    (multiply by 02 = shift left, XOR 1B on overflow; 03 = 02 XOR 01). The slides'
    example: 87 6E 46 A6 -> 47 37 94 ED."""
    col = _bytes(column, 4)
    out, steps = [], []
    for r in range(4):
        terms = [gf_mul(MIX[r][c], col[c]) for c in range(4)]
        v = terms[0] ^ terms[1] ^ terms[2] ^ terms[3]
        out.append(v)
        steps.append(" xor ".join(f"({h(MIX[r][c])}*{h(col[c])})" for c in range(4)) + " = " +
                     " xor ".join(h(t) for t in terms) + f" = {h(v)}")
    return {"column": [h(v) for v in col], "result": [h(v) for v in out], "steps": steps}


def aes_addroundkey(state: str, round_key: str) -> dict:
    """AES AddRoundKey: the 128-bit state XOR the 128-bit round key, byte by byte."""
    s, k = _bytes(state, 16), _bytes(round_key, 16)
    out = [a ^ b for a, b in zip(s, k)]
    return {"result": " ".join(h(v) for v in out),
            "steps": [f"{h(a)} xor {h(b)} = {h(c)}" for a, b, c in zip(s, k, out)]}


def _g(word, j):
    rot = word[1:] + word[:1]
    sub = [SBOX[b] for b in rot]
    return [sub[0] ^ RCON[j]] + sub[1:], rot, sub


def aes_key_expansion(key: str = "0f 15 71 c9 47 d9 e8 59 0c b7 ad d6 af 7f 67 98", words: int = 12) -> dict:
    """AES-128 key expansion: w[0..3] are the key; w[i] = w[i-4] XOR w[i-1], and for i
    a multiple of 4, w[i] = w[i-4] XOR g(w[i-1]), g = RotWord, SubWord, XOR Rcon[i/4].
    words: how many words to list (at most 44). The default key is Stallings' example."""
    k = _bytes(key, 16)
    w = [k[i * 4:i * 4 + 4] for i in range(4)]
    steps = [f"w[{i}] = {''.join(h(b) for b in w[i])} (the key)" for i in range(4)]
    for i in range(4, min(44, max(4, int(words)))):
        prev = w[i - 1]
        if i % 4 == 0:
            g, rot, sub = _g(prev, i // 4 - 1)
            w.append([a ^ b for a, b in zip(w[i - 4], g)])
            steps.append(f"w[{i}] = w[{i - 4}] xor g(w[{i - 1}]): RotWord {''.join(h(b) for b in rot)}, SubWord "
                         f"{''.join(h(b) for b in sub)}, xor Rcon {h(RCON[i // 4 - 1])}000000 = "
                         f"{''.join(h(b) for b in g)}; w[{i}] = {''.join(h(b) for b in w[i])}")
        else:
            w.append([a ^ b for a, b in zip(w[i - 4], prev)])
            steps.append(f"w[{i}] = w[{i - 4}] xor w[{i - 1}] = {''.join(h(b) for b in w[i])}")
    return {"words": [''.join(h(b) for b in x) for x in w], "steps": steps}


# ---------- block cipher modes (Ch07) on 8-bit blocks ----------
def toy_encrypt(key, block):
    """The toy 8-bit block cipher of the mode figures: E(K, X) = (X xor K) rotated left 3."""
    x = (block ^ key) & 0xFF
    return ((x << 3) | (x >> 5)) & 0xFF


def toy_decrypt(key, block):
    x = ((block >> 3) | (block << 5)) & 0xFF
    return x ^ key


def _bits(text, width=8):
    t = str(text).strip().lower()
    if t.startswith("0x"):
        return int(t, 16)
    if set(t) <= {"0", "1"} and len(t) == width:
        return int(t, 2)
    return int(t)


def _blocks(text):
    return [_bits(x) & 0xFF for x in str(text).replace(",", " ").split()]


def b8(v):
    return f"{v & 0xFF:08b}"


def block_mode(mode: str = "CBC", plaintext: str = "00000001 00000010 00000011", key: str = "10110101",
               iv: str = "01010101", decrypt: bool = False) -> dict:
    """A block cipher mode of operation (ECB, CBC, CFB, OFB or CTR) on 8-bit blocks,
    block by block, with the toy cipher E(K, X) = (X xor K) rotated left by 3 bits, so
    every step can be followed by hand. plaintext (or ciphertext with decrypt): 8-bit
    blocks, as bits, 0x hex or numbers. iv: the IV (CBC, CFB, OFB) or the first counter
    (CTR). ECB: C = E(K, P). CBC: C = E(K, P xor C_prev), C_0 = IV. CFB (full block):
    C = P xor E(K, C_prev). OFB: O = E(K, O_prev), C = P xor O. CTR: C = P xor E(K, T),
    T = IV, IV+1, ..."""
    m = str(mode).strip().upper()
    if m not in ("ECB", "CBC", "CFB", "OFB", "CTR"):
        raise ValueError("mode must be ECB, CBC, CFB, OFB or CTR")
    k, prev, data = _bits(key) & 0xFF, _bits(iv) & 0xFF, _blocks(plaintext)
    out, rows = [], []
    for n, x in enumerate(data, start=1):
        if m == "ECB":
            y = toy_decrypt(k, x) if decrypt else toy_encrypt(k, x)
            rows.append([str(n), b8(x), "-", f"{'D' if decrypt else 'E'}(K, {b8(x)})", b8(y)])
        elif m == "CBC":
            if decrypt:
                y = toy_decrypt(k, x) ^ prev
                rows.append([str(n), b8(x), b8(prev), f"D(K, C) xor {b8(prev)}", b8(y)])
                prev = x
            else:
                y = toy_encrypt(k, x ^ prev)
                rows.append([str(n), b8(x), b8(prev), f"E(K, {b8(x ^ prev)})", b8(y)])
                prev = y
        elif m == "CFB":
            o = toy_encrypt(k, prev)
            y = x ^ o
            rows.append([str(n), b8(x), b8(prev), f"E(K, {b8(prev)}) = {b8(o)}", b8(y)])
            prev = x if decrypt else y
        elif m == "OFB":
            o = toy_encrypt(k, prev)
            y = x ^ o
            rows.append([str(n), b8(x), b8(prev), f"E(K, {b8(prev)}) = {b8(o)}", b8(y)])
            prev = o
        else:
            t = (prev + n - 1) & 0xFF
            o = toy_encrypt(k, t)
            y = x ^ o
            rows.append([str(n), b8(x), b8(t), f"E(K, {b8(t)}) = {b8(o)}", b8(y)])
        out.append(y)
    feed = {"ECB": "-", "CBC": "C_prev (IV first)", "CFB": "C_prev (IV first)", "OFB": "O_prev (IV first)",
            "CTR": "counter T"}[m]
    return {"mode": m, "key": b8(k), "iv": b8(_bits(iv)), "decrypt": bool(decrypt),
            "columns": ["block", "ciphertext in" if decrypt else "plaintext", feed, "cipher step", "output"],
            "rows": rows, "result": " ".join(b8(v) for v in out),
            "toy_cipher": "E(K, X) = (X xor K) rotated left by 3 bits (a toy 8-bit cipher)"}


# ---------- PRNGs and stream ciphers (Ch08) ----------
def lfsr(taps: str = "b1 b0", seed: str = "0001", shifts: int = 20) -> dict:
    """A linear feedback shift register (the slides: 4 cells, b4 = b1 xor b0, seed 0001,
    20 shifts). taps: the cells XORed into the new bit, like "b1 b0" (or the
    characteristic polynomial "x^4 + x + 1"). Each shift outputs b0, moves every bit
    right and puts the new bit in b(m-1). Returns the key stream and its period."""
    if not str(seed).strip() or set(str(seed).strip()) - {"0", "1"}:
        raise ValueError("the seed must be bits, like 0001")
    cells = [int(c) for c in str(seed).strip()]          # written b(m-1) ... b0
    m = len(cells)
    t = str(taps).lower()
    if "x" in t:                                          # x^4 + x + 1: b4 = b1 xor b0
        import re
        powers = [int(p) if p else 1 for p in re.findall(r"x\^?(\d*)", t)] + ([0] if "+ 1" in t or t.endswith("1")
                                                                              else [])
        idx = sorted({p for p in powers if p < m})
    else:
        idx = sorted({int(x) for x in t.replace("b", " ").replace(",", " ").split()})
    if not idx or max(idx) >= m or min(idx) < 0:
        raise ValueError(f"the taps must be cells b0 to b{m - 1}")
    state = {m - 1 - k: v for k, v in enumerate(cells)}   # state[i] = b_i
    rows, stream, seen, period = [], [], {}, None
    for n in range(int(shifts)):
        key = tuple(state[i] for i in range(m))
        if key in seen and period is None:
            period = n - seen[key]
        seen.setdefault(key, n)
        new = 0
        for i in idx:
            new ^= state[i]
        out = state[0]
        stream.append(out)
        rows.append([str(n + 1), "".join(str(state[i]) for i in range(m - 1, -1, -1)), str(new), str(out)])
        state = {i: state[i + 1] for i in range(m - 1)} | {m - 1: new}
    feedback = " xor ".join(f"b{i}" for i in sorted(idx, reverse=True))
    return {"feedback": f"b{m} = {feedback}", "rows": rows, "key_stream": "".join(map(str, stream)),
            "period": period or f"more than {shifts}", "max_period": 2 ** m - 1,
            "columns": ["shift", f"cells b{m - 1}..b0", f"new b{m - 1}", "output b0"]}


def lcg(a: int = 7, c: int = 0, m: int = 32, seed: int = 1, count: int = 10) -> dict:
    """Linear congruential generator: X_(n+1) = (a X_n + c) mod m, from the seed X_0."""
    a, c, m, x = int(a), int(c), int(m), int(seed)
    rows, seen, period = [], {}, None
    for n in range(int(count)):
        nxt = (a * x + c) % m
        rows.append([str(n), str(x), f"({a} x {x} + {c}) mod {m}", str(nxt)])
        if x in seen and period is None:
            period = n - seen[x]
        seen.setdefault(x, n)
        x = nxt
    return {"rows": rows, "sequence": [r[1] for r in rows], "period": period or f"more than {count}",
            "columns": ["n", "X_n", "a X_n + c mod m", "X_(n+1)"]}


def bbs(p: int = 383, q: int = 503, seed: int = 101355, bits: int = 10) -> dict:
    """Blum Blum Shub: n = p q (p, q primes, both 3 mod 4), X_0 = s^2 mod n,
    X_i = X_(i-1)^2 mod n, bit B_i = X_i mod 2. The default is Stallings' example."""
    p, q, s = int(p), int(q), int(seed)
    if p % 4 != 3 or q % 4 != 3:
        raise ValueError("p and q must both leave a remainder of 3 when divided by 4")
    n = p * q
    if gcd(s, n) != 1:
        raise ValueError("the seed must be relatively prime to n")
    x = s * s % n
    rows = [["0", str(x), "-"]]
    out = []
    for i in range(1, int(bits) + 1):
        x = x * x % n
        out.append(x & 1)
        rows.append([str(i), str(x), str(x & 1)])
    return {"n": n, "rows": rows, "bits": "".join(map(str, out)), "columns": ["i", "X_i", "B_i"]}


def rc4(key: str = "1 2 3 6", plaintext: str = "1 2 2 2", size: int = 8) -> dict:
    """RC4, step by step: S = [0..size-1], T = the key repeated; the initial permutation
    (j = (j + S[i] + T[i]) mod size, swap); then each keystream value (i = i + 1,
    j = j + S[i], swap, t = S[i] + S[j], k = S[t]) XOR the plaintext. size 8 is the
    course's 8 x 3-bit example: K = [1 2 3 6], P = [1 2 2 2] -> C = [4 3 2 3]; real RC4
    uses 256."""
    n = int(size)
    k = [int(x) for x in str(key).replace(",", " ").split()]
    p = [int(x) for x in str(plaintext).replace(",", " ").split()]
    if not k or any(not 0 <= v < n for v in k + p):
        raise ValueError(f"the key and plaintext values must be 0 to {n - 1}")
    S, T = list(range(n)), [k[i % len(k)] for i in range(n)]
    init, j = [], 0
    for i in range(n):
        j = (j + S[i] + T[i]) % n
        S[i], S[j] = S[j], S[i]
        init.append([str(i), str(j), f"swap S[{i}], S[{j}]", " ".join(map(str, S))])
    stream, i, j = [], 0, 0
    width = max(1, (n - 1).bit_length())
    for x in p:
        i = (i + 1) % n
        j = (j + S[i]) % n
        S[i], S[j] = S[j], S[i]
        t = (S[i] + S[j]) % n
        kk = S[t]
        stream.append([str(i), str(j), str(t), str(kk), f"{kk:0{width}b} xor {x:0{width}b} = {kk ^ x:0{width}b}",
                       str(kk ^ x)])
    return {"T": T, "initial_permutation": init, "S_after_init": [int(v) for v in init[-1][3].split()],
            "keystream": stream, "ciphertext": [int(r[5]) for r in stream],
            "columns_init": ["i", "j", "swap", "S"], "columns_stream": ["i", "j", "t", "k = S[t]", "k xor P", "C"]}


# ---------- RSA (Ch09) ----------
def _prime(v):
    return v > 1 and all(v % d for d in range(2, int(v ** 0.5) + 1))


def rsa_check(p, q, e, m=None):
    """"" when the numbers make an RSA key, else what is wrong (said to the student)."""
    p, q, e = int(p), int(q), int(e)
    if not _prime(p):
        return f"p = {p} is not a prime number"
    if not _prime(q):
        return f"q = {q} is not a prime number"
    if p == q:
        return "p and q must be two different primes"
    phi = (p - 1) * (q - 1)
    if not 1 < e < phi:
        return f"e = {e} must be between 1 and phi(n) = {phi}"
    if gcd(e, phi) != 1:
        return f"e = {e} shares the factor {gcd(e, phi)} with phi(n) = {phi}, so it has no inverse d"
    if m is not None and not 0 <= int(m) < p * q:
        return f"the message m = {m} must be smaller than n = {p * q}"
    return ""


def rsa_keygen(p: int = 17, q: int = 11, e: int = 7, m: int = 88) -> dict:
    """RSA key generation, encryption and decryption (Stallings' example: p = 17,
    q = 11, e = 7, M = 88 -> n = 187, phi = 160, d = 23, C = 11). Says what is wrong
    when p or q is not prime, or e shares a factor with phi(n)."""
    wrong = rsa_check(p, q, e, m)
    if wrong:
        raise ValueError(wrong)
    p, q, e, m = int(p), int(q), int(e), int(m)
    n, phi = p * q, (p - 1) * (q - 1)
    d = pow(e, -1, phi)
    c = pow(m, e, n)
    rows = [["1", "choose primes", f"p = {p}, q = {q}"], ["2", "n = p x q", f"{p} x {q} = {n}"],
            ["3", "phi(n) = (p-1)(q-1)", f"{p - 1} x {q - 1} = {phi}"],
            ["4", "choose e, gcd(e, phi(n)) = 1", f"e = {e}, gcd({e}, {phi}) = 1"],
            ["5", "d = e^-1 mod phi(n)", f"d = {d}: {e} x {d} = {e * d} = {(e * d) // phi} x {phi} + 1"],
            ["6", "keys", f"PU = {{{e}, {n}}}, PR = {{{d}, {n}}}"],
            ["7", "encrypt C = M^e mod n", f"{m}^{e} mod {n} = {c}"],
            ["8", "decrypt M = C^d mod n", f"{c}^{d} mod {n} = {pow(c, d, n)}"]]
    return {"n": n, "phi": phi, "d": d, "ciphertext": c, "decrypted": pow(c, d, n), "rows": rows,
            "columns": ["step", "rule", "value"]}


CIPHER_STEP_TOOLS = [aes_subbytes, aes_shiftrows, aes_mixcolumn, aes_addroundkey, aes_key_expansion, block_mode,
                     lfsr, lcg, bbs, rc4, rsa_keygen]
for _tool in CIPHER_STEP_TOOLS:
    _tool.__doc__ += " Give every number as text, exactly as the student wrote it."


# ---------- the figures (explainer kinds) ----------
def _register():
    import visual_kit as vk

    def table(title, columns, rows, result, note=""):
        return vk.table_visual(title, columns, rows[:MAX_ROWS], result, note)

    def said(kind, make):
        def build(inputs):
            visual = make(inputs)
            texts = _say_steps(kind, visual)
            if len(texts) == visual.get("steps"):
                visual["step_texts"] = texts
            return visual
        return build

    def shift(inputs):
        r = aes_shiftrows(*(inputs[:1] or [SLIDE_STATE]))
        rows = [[f"row {k}", "no change" if k == 0 else f"left by {k}", a, b]
                for k, (a, b) in enumerate(zip(r["before"], r["after"]))]
        return table("AES ShiftRows", ["row", "shift", "before", "after"], rows, "each row shifts circularly left")

    def mix(inputs):
        r = aes_mixcolumn(*(inputs[:1] or ["87 6e 46 a6"]))
        rows = [[f"S'{k},0", " ".join(h(x) for x in MIX[k]), s.rsplit(" = ", 1)[0].split(" = ")[-1],
                 r["result"][k]] for k, s in enumerate(r["steps"])]
        return table("AES MixColumns: one column", ["byte", "matrix row", "terms (xor)", "result"], rows,
                     f"{' '.join(r['column'])} -> {' '.join(r['result'])}",
                     "multiply by 02: shift left, xor 1B on overflow; 03 = 02 xor 01")

    def sub(inputs):
        rows = []
        for b in (inputs or ["95"]):
            r = aes_subbytes(b)
            rows.append([r["byte"], r["row"], r["column"], r["inverse_in_GF(2^8)"], r["result"]])
        return table("AES SubBytes", ["byte", "row", "column", "inverse in GF(2^8)", "S-box"], rows,
                     ", ".join(f"{x[0]} -> {x[4]}" for x in rows), "left 4 bits: row, right 4 bits: column")

    def affine(inputs):
        b = h(_byte(inputs[0] if inputs else "8A"))
        rows = [[f"{i}", ", ".join(str((i + k) % 8) for k in (0, 4, 5, 6, 7)), " ".join(map(str, bits)), str(c), str(new)]
                for i, bits, c, new in aes_affine(b)]
        out = _affine(_byte(b))
        return table("The affine transformation", ["new bit", f"bits of {b} used", "their values", "bit of 63", "XOR"],
                     rows, f"bits 7 to 0: {out:08b} = {h(out)}", f"{b} = {_byte(b):08b}, 63 = 01100011 (bit 0 is on the right)")

    def keyexp(inputs):
        r = aes_key_expansion(*(inputs[:1] or []), words=int(inputs[1]) if len(inputs) > 1 else 8)
        rows = [[f"w[{k}]", s.split(": ", 1)[0] if k >= 4 else "the key", r["words"][k]]
                for k, s in enumerate(r["steps"])]
        return table("AES key expansion", ["word", "how", "value"], rows,
                     "w[i] = w[i-4] xor w[i-1]; every 4th: xor g(w[i-1])", "g = RotWord, SubWord, xor Rcon")

    def modes(inputs):
        r = block_mode(*(inputs[:4] or ["CBC"]))
        return table(f"{r['mode']} mode, block by block", r["columns"], r["rows"], r["result"],
                     f"K = {r['key']}, IV = {r['iv']}; {r['toy_cipher']}")

    def shiftreg(inputs):
        r = lfsr(*(inputs[:2] or []), shifts=int(inputs[2]) if len(inputs) > 2 else 20)
        return table(f"LFSR: {r['feedback']}", r["columns"], r["rows"],
                     f"key stream {r['key_stream']}, period {r['period']} (max {r['max_period']})")

    def congruential(inputs):
        nums = [int(x) for x in inputs[:5]] if inputs else []
        r = lcg(*nums)
        return table("Linear congruential generator", r["columns"], r["rows"], f"period {r['period']}",
                     "X(n+1) = (a X(n) + c) mod m")

    def blum(inputs):
        nums = [int(x) for x in inputs[:4]] if inputs else []
        r = bbs(*nums)
        return table("Blum Blum Shub", r["columns"], r["rows"], f"bits {r['bits']}",
                     f"n = {r['n']}, X(i) = X(i-1)^2 mod n, B(i) = X(i) mod 2")

    def rc4_init(inputs):
        r = rc4(*(inputs[:3] or []))
        return table("RC4: initial permutation of S", r["columns_init"], r["initial_permutation"],
                     "S = [" + " ".join(map(str, r["S_after_init"])) + "]", f"T = [{' '.join(map(str, r['T']))}], "
                     "j = (j + S[i] + T[i]) mod size")

    def rc4_stream(inputs):
        r = rc4(*(inputs[:3] or []))
        return table("RC4: keystream and encryption", r["columns_stream"], r["keystream"],
                     "C = [" + " ".join(map(str, r["ciphertext"])) + "]", "i = i+1, j = j+S[i], swap, t = S[i]+S[j]")

    def rsa_table(inputs):
        nums = [int(x) for x in inputs[:4]] if inputs else []
        r = rsa_keygen(*nums)
        return table("RSA: keys, encryption, decryption", r["columns"], r["rows"],
                     f"C = {r['ciphertext']}, decrypted M = {r['decrypted']}")

    C = "crypto"
    vk.register("aes_subbytes", C, "AES SubBytes: each byte's S-box row, column, GF(2^8) inverse and result.",
                '[bytes in hex], e.g. ["95", "53"]', said("aes_subbytes", sub), icon="lock")
    vk.register("aes_affine", C, "AES S-box, second step: the affine transformation, bit by bit.",
                '[the inverse, in hex], e.g. ["8A"]', said("aes_affine", affine), icon="lock")
    vk.register("aes_shiftrows", C, "AES ShiftRows: the state's rows before and after the circular shifts.",
                '[] or [16 state bytes, column by column]', said("aes_shiftrows", shift), icon="lock")
    vk.register("aes_mixcolumns", C, "AES MixColumns on one column: matrix rows, GF(2^8) terms and result.",
                '[4 column bytes], e.g. ["87 6e 46 a6"]', said("aes_mixcolumns", mix), icon="lock")
    vk.register("aes_key_expansion", C, "AES key expansion: w[0..3] from the key, then w[i] with g every 4th.",
                '[] or [16 key bytes, words]', said("aes_key_expansion", keyexp), icon="key")
    vk.register("block_modes", C, "A block cipher mode (ECB, CBC, CFB, OFB, CTR) block by block, toy 8-bit cipher.",
                '[mode, plaintext blocks, key, IV], e.g. ["CBC", "00000001 00000010", "10110101", "01010101"]',
                said("block_modes", modes), icon="lock")
    vk.register("lfsr", C, "LFSR shifts: cells, feedback bit and output bit, the key stream and its period.",
                '[taps, seed, shifts], e.g. ["b1 b0", "0001", "20"]', said("lfsr", shiftreg), icon="gear")
    vk.register("lcg", C, "Linear congruential generator X(n+1) = (aX(n) + c) mod m, row by row.",
                '[a, c, m, seed, count], e.g. ["7", "0", "32", "1", "10"]', said("lcg", congruential), icon="gear")
    vk.register("bbs", C, "Blum Blum Shub: X(i) = X(i-1)^2 mod n and the bits.",
                '[p, q, seed, bits], e.g. ["383", "503", "101355", "10"]', said("bbs", blum), icon="gear")
    vk.register("rc4_init", C, "RC4 initial permutation of S, swap by swap.",
                '[key, plaintext, size], e.g. ["1 2 3 6", "1 2 2 2", "8"]', said("rc4_init", rc4_init), icon="key")
    vk.register("rc4_stream", C, "RC4 keystream values XOR the plaintext.",
                '[key, plaintext, size], e.g. ["1 2 3 6", "1 2 2 2", "8"]', said("rc4_stream", rc4_stream), icon="key")
    vk.register("rsa_keygen", C, "RSA from p, q, e: n, phi(n), d, the keys, encryption and decryption.",
                '[p, q, e, m], e.g. ["17", "11", "7", "88"]', said("rsa_keygen", rsa_table), icon="key")


_register()


# ---------- what a beginner hears with each figure (teaching.py) ----------
def _say_steps(kind, visual):
    """Each step of a figure said with what it does (never a row of column values)."""
    rows = visual.get("all_rows") or (visual.get("details") or {}).get("rows") or []
    out = []
    for r in rows:
        if kind == "aes_subbytes":
            out.append(f"Byte {r[0]} is looked up in row {r[1]} and column {r[2]} of the S-box; it comes from the "
                       f"inverse {r[3]} in GF(2^8), changed by the affine step, and becomes {r[4]}.")
        elif kind == "aes_affine":
            ones = r[2].split().count("1") + int(r[3])
            out.append(f"For new bit {r[0]}, take bits {r[1].rsplit(', ', 1)[0]} and {r[1].rsplit(', ', 1)[1]}: they are "
                       f"{', '.join(r[2].split()[:-1])} and {r[2].split()[-1]}; bit {r[0]} of 63 is {r[3]}; that makes "
                       f"{ones} one{'' if ones == 1 else 's'}, and an {'odd' if ones % 2 else 'even'} number of ones XORs to {r[4]}")
        elif kind == "aes_shiftrows":
            out.append(f"In {r[0]} the bytes {r[2]} " + ("stay where they are." if r[1] == "no change" else
                       f"move {r[1].replace('left by ', '')} place{'' if r[1].endswith(' 1') else 's'} to the left, wrapping around, and become {r[3]}."))
        elif kind == "aes_mixcolumns":
            out.append(f"New byte {r[0][2]} of the column multiplies the matrix row {r[1]} with the column in GF(2^8); the "
                       f"products {r[2]} are XORed together, which gives {r[3]}.")
        elif kind == "aes_key_expansion":
            out.append(f"Word {r[0]} " + ("is copied straight from the key, and holds " + r[2] + "." if r[1] == "the key"
                                          else f"is built as {r[1].split(' = ')[1]}, which gives {r[2]}."))
        elif kind == "block_modes":
            out.append(f"Block {r[0]} takes the input {r[1]}" + ("" if r[2] == "-" else f" together with {r[2]}")
                       + f"; the cipher step {r[3]} gives the output {r[4]}.")
        elif kind == "lfsr":
            out.append(f"Shift {r[0]} starts from the cells {r[1]}; the feedback XOR makes the new bit {r[2]}, and the "
                       f"bit that leaves, {r[3]}, goes into the key stream.")
        elif kind == "lcg":
            out.append(f"From X{r[0]}, which holds {r[1]}, the generator computes {r[2]} and gets {r[3]} as the "
                       "next number.")
        elif kind == "bbs":
            out.append(f"Squaring the previous value modulo n gives {r[1]}" +
                       ("; this first value is the seed squared." if r[2] == "-" else
                        f", and its last bit, {r[2]}, is the next output bit."))
        elif kind == "rc4_init":
            out.append(f"With i at {r[0]}, j moves to {r[1]}; we {r[2]}, so S becomes {r[3]}.")
        elif kind == "rc4_stream":
            out.append(f"i moves to {r[0]} and j to {r[1]}; after the swap the index t points at {r[2]}, so the "
                       f"keystream value is {r[3]}; then {r[4]}, which is the ciphertext {r[5]}.")
        elif kind == "rsa_keygen":
            out.append(f"Step {r[0]} uses the rule {r[1]}, and gives {r[2]}.")
    return out


LESSONS = {
    "aes_subbytes": dict(why="AES needs a step that is not linear, so that the output cannot be found by solving "
                             "equations; SubBytes swaps every byte for another through a fixed table, the S-box",
                         terms=["the S-BOX is a 16 by 16 table of bytes", "the left 4 bits of a byte pick the ROW, "
                                "the right 4 bits the COLUMN", "the INVERSE in GF(2^8) is the byte that multiplies "
                                "with it to give 1"],
                         formula="S(b) = the affine map of b's inverse in GF(2^8), with the constant 63 in hex",
                         read="each row of the table is one byte: its row, its column, its inverse and its S-box value",
                         because="the inverse makes the step non-linear, and the constant 63 makes sure no byte "
                                 "maps to itself", must=[r"s.box|table", r"row", r"column"]),
    "aes_affine": dict(why="the inverse alone would keep 0 as 0 and 1 as 1, so AES mixes the bits of the inverse",
                       terms=["the AFFINE transformation makes each new bit from 5 bits of the byte and 1 bit of a constant",
                              "the CONSTANT is 63 in hex, 01100011"],
                       formula="new bit i = bits i, i+4, i+5, i+6 and i+7 (wrapping around after 7) and bit i of 63, XORed",
                       read="each row makes one new bit", because="after both steps no byte maps to itself",
                       must=[r"\bbits?\b", r"\bxor"]),
    "aes_shiftrows": dict(why="AES works on columns, so ShiftRows moves bytes between the columns; after a few "
                              "rounds every output byte depends on every input byte",
                          terms=["the STATE is the 4 by 4 square of bytes AES works on, filled column by column",
                                 "a CIRCULAR shift moves bytes left, and the ones that fall off come back on the right"],
                          formula="row r moves r bytes to the left: row 0 stays, row 3 moves 3",
                          read="each line is one row of the state, before and after its shift",
                          because="the shifts spread the 4 bytes of each column over 4 different columns",
                          must=[r"row", r"shift|move"]),
    "aes_mixcolumns": dict(why="MixColumns mixes the 4 bytes of each column, so changing one input byte changes "
                               "all 4 output bytes",
                           terms=["each new byte is a ROW of a fixed matrix times the column",
                                  "multiplying by 02 in GF(2^8) is a shift left, XORed with 1B when a bit falls off",
                                  "multiplying by 03 is multiplying by 02, then XOR with the byte itself"],
                           formula="s'(0) = 02·s0 XOR 03·s1 XOR s2 XOR s3, and the same with the next matrix rows",
                           read="each row of the table is one new byte: its matrix row, the four products and the XOR",
                           because="additions in GF(2^8) are XORs, so the result is always one byte again",
                           must=[r"matrix|column", r"\bxor\b|exclusive"]),
    "aes_key_expansion": dict(why="AES needs a different round key for every round; key expansion makes them all "
                                  "from the one key",
                              terms=["a WORD is 4 bytes", "w[0] to w[3] are the key itself",
                                     "g is RotWord (rotate the bytes), SubWord (the S-box) and XOR with Rcon, the "
                                     "round constant"],
                              formula="w[i] = w[i-4] XOR w[i-1], and every fourth word: w[i] = w[i-4] XOR g(w[i-1])",
                              read="each row is one word: how it is made and its value in hex",
                              because="g breaks the symmetry between rounds, so the round keys are not simple "
                                      "copies of each other", must=[r"word", r"\bxor\b|exclusive"]),
    "block_modes": dict(why="a block cipher encrypts one block; a mode of operation says how to encrypt a long "
                            "message made of many blocks",
                        terms=["ECB encrypts each block alone", "CBC XORs each block with the previous ciphertext "
                               "first, starting with the IV", "the IV is a random first block both sides know",
                               "CFB, OFB and CTR turn the block cipher into a stream: they encrypt a register or a "
                               "counter and XOR the result with the plaintext"],
                        formula="CBC: C(i) = E(K, P(i) XOR C(i-1)); CTR: C(i) = P(i) XOR E(K, counter + i)",
                        read="each row is one block: what goes in, what it is chained with, the cipher step, "
                             "and the output; the toy cipher is small enough to follow by hand",
                        because="chaining or a counter makes equal plaintext blocks give different ciphertext "
                                "blocks, which ECB cannot do", must=[r"block", r"\bxor\b|exclusive|chain|counter"]),
    "lfsr": dict(why="a stream cipher needs a long stream of bits that looks random; an LFSR makes one with only "
                     "shifts and XORs",
                 terms=["the CELLS hold one bit each", "at each SHIFT the bits move one cell right and the last bit "
                        "leaves as output", "the FEEDBACK bit is the XOR of some cells, the taps"],
                 formula="b(m) = the XOR of the tapped cells; the period is at most 2^m - 1",
                 read="each row is one shift: the cells, the new feedback bit and the output bit",
                 because="the cells can only be in 2^m - 1 non-zero states, so the stream repeats after at "
                         "most that many bits", must=[r"shift", r"\bxor\b|exclusive|feedback"]),
    "lcg": dict(why="a linear congruential generator is the classic simple way to make pseudorandom numbers",
                terms=["the SEED X0 is the first number", "a is the multiplier, c the increment, m the modulus"],
                formula="X(n+1) = (a times X(n) + c) mod m",
                read="each row computes the next number from the one before",
                because="there are only m possible values, so the sequence must repeat; a good a, c and m make "
                        "the period as long as possible", must=[r"mod", r"seed|previous|next"]),
    "bbs": dict(why="Blum Blum Shub is a pseudorandom bit generator that is as hard to predict as factoring n",
                terms=["n is p times q, two primes that leave a remainder of 3 when divided by 4",
                       "the SEED s shares no factor with n"],
                formula="X(i) = X(i-1) squared mod n, and the output bit B(i) is X(i) mod 2",
                read="each row squares the previous value modulo n and keeps its last bit",
                because="predicting the next bit is as hard as factoring n", must=[r"squar", r"mod"]),
    "rc4_init": dict(why="RC4 first mixes a table S with the key, so that the keystream depends on the key",
                     terms=["S starts as 0, 1, 2 and so on, in order", "T is the key repeated to the length of S",
                            "a SWAP exchanges two entries of S"],
                     formula="j = (j + S[i] + T[i]) mod size, then swap S[i] and S[j]",
                     read="each row is one value of i: the new j, the swap and S after it",
                     because="every step only swaps, so S always holds each number exactly once",
                     must=[r"swap", r"\bj\b"]),
    "rc4_stream": dict(why="after the mixing, RC4 makes one keystream value per step and XORs it with the "
                           "plaintext", terms=["i counts up by one each step", "t is the position of the "
                                               "keystream value k in S"],
                       formula="i = i + 1; j = j + S[i]; swap; t = S[i] + S[j]; k = S[t]; C = P XOR k",
                       read="each row is one keystream value and the ciphertext it makes",
                       because="the same steps on the receiver's side give the same k, and XOR with k undoes "
                               "itself", must=[r"\bxor\b|exclusive", r"keystream|key stream"]),
    "rsa_keygen": dict(why="RSA lets anyone encrypt with a public key while only the owner of the private key "
                           "can decrypt", terms=["n = p times q is the MODULUS", "phi(n) = (p - 1)(q - 1)",
                                                 "d is the INVERSE of e modulo phi(n)"],
                       formula="C = M^e mod n, and M = C^d mod n",
                       read="each row is one step of making the keys, then encryption and decryption",
                       because="e times d leaves 1 modulo phi(n), so raising to e and then to d gives back M",
                       must=[r"phi|totient", r"invers"]),
}
BOARD_NOTES = {
    "aes_subbytes": ["Left 4 bits: row, right 4 bits: column", "S-box: inverse in GF(2^8), then affine",
                     "Constant 63: no byte maps to itself"],
    "aes_affine": ["New bit = XOR of 5 bits and a bit of 63", "Positions i, i+4, i+5, i+6, i+7", "Wrap around after bit 7"],
    "aes_shiftrows": ["Row r: circular shift left by r", "Row 0 stays, row 3 moves 3",
                      "Spreads each column over 4 columns"],
    "aes_mixcolumns": ["New byte = matrix row × column", "×02: shift left, XOR 1B on overflow", "×03 = ×02 XOR itself",
                       "Adding in GF(2^8) is XOR"],
    "aes_key_expansion": ["w[0..3] = the key", "w[i] = w[i-4] XOR w[i-1]", "Every 4th: w[i-4] XOR g(w[i-1])",
                          "g = RotWord, SubWord, XOR Rcon"],
    "block_modes": ["ECB: each block alone", "CBC: XOR previous C, then encrypt", "CFB/OFB/CTR: XOR a keystream",
                    "IV: a known first block"],
    "lfsr": ["New bit = XOR of the taps", "Shift right, b0 is the output", "Period at most 2^m − 1"],
    "lcg": ["X(n+1) = (a·X(n) + c) mod m", "Seed X0 starts it", "Repeats after at most m numbers"],
    "bbs": ["n = p·q, p ≡ q ≡ 3 (mod 4)", "X(i) = X(i−1)² mod n", "Output bit = X(i) mod 2"],
    "rc4_init": ["S = 0, 1, 2, …; T = key repeated", "j = (j + S[i] + T[i]) mod size", "Swap S[i], S[j]"],
    "rc4_stream": ["i = i + 1, j = j + S[i], swap", "t = S[i] + S[j], k = S[t]", "C = P XOR k"],
    "rsa_keygen": ["n = p·q, φ(n) = (p−1)(q−1)", "gcd(e, φ(n)) = 1", "d = e⁻¹ mod φ(n)", "C = M^e mod n, M = C^d mod n"],
}


def _teach():
    import teaching
    for kind, found in LESSONS.items():
        teaching.STATIC.setdefault(kind, found)
        teaching.BOARD.setdefault(kind, BOARD_NOTES[kind])


_teach()
