"""Number questions for Cryptography (practice.py). Every wrong answer is one typical mistake."""
import math

from cipher_steps import INV_SBOX, SBOX, gf_mul
from practice import Again, ask, makes, number as n

A = ord("a")
WORDS = ["hello", "attack", "secret", "network", "packet", "router", "message", "crypto", "lesson", "garden", "window", "planet"]
KEYS = ["lemon", "crypto", "monarchy", "keyword", "deceptive", "falcon", "bridge"]


def _shift(text, k):
    return "".join(chr((ord(c) - A + k) % 26 + A) for c in text)


# ---------- Chapter 2: numbers ----------

@makes("divisibility_gcd", "extended_euclid_inverse")
def gcd_steps(rng, hard):
    g = rng.choice([2, 3, 4, 6, 7, 8, 12, 15])
    a, b = g * rng.randint(20, 90 if hard else 40), g * rng.randint(8, 19)
    if math.gcd(a, b) != g or a % b == 0:
        raise Again
    x, y, rows, rests = a, b, [], []
    while y:
        rows.append(f"{x} = {x // y} × {y} + {x % y}")
        rests.append(x % y)
        x, y = y, x % y
    if len(rows) < 3:
        raise Again
    before = rests[-3] if len(rests) > 2 else b
    return ask("gcd", f"What is **gcd({a}, {b})**? Use the Euclidean algorithm.", (g, "The last remainder that is not 0."),
               [(before, "One step too early: go on until the remainder is 0. The one before it is the answer."), (1, f"They are not relatively prime: {g} divides both."), (a * b // g, "That is the smallest common multiple, not the greatest common divisor."), (a - b, "Subtracting once is not enough: go on with the remainders.")],
               "Divide, take the remainder, and go on with the smaller two numbers until the remainder is 0.", rows + [f"The last remainder that is not 0 is {g}"], digits=0)


@makes("modular_arithmetic")
def mod_rules(rng, hard):
    m, a, b = rng.choice([7, 9, 11, 13, 17]), rng.randint(15, 60), rng.randint(15, 60)
    if rng.random() < .4:
        r = -a % m
        if r in (0, a % m):
            raise Again
        return ask("negative mod", f"What is **−{a} mod {m}**?", (r, f"The result is always from 0 to {m - 1}."), [(a % m, f"That is {a} mod {m}, without the minus."), (-(a % m), "A remainder is never negative: add the modulus once more."), (m, f"The result must be smaller than {m}."), (r + 1 if r + 1 < m else r - 1, "Check it: add the modulus until you are at 0 or just above.")],
                   f"Add {m} again and again until you are between 0 and {m - 1}.", [f"−{a} + {-(-a // m)} × {m} = {r}"], digits=0)
    right = a * b % m
    return ask("mod product", f"What is **({a} × {b}) mod {m}**? (Quick way: reduce first.)", (right, "You may reduce each number first."), [((a % m) * (b % m) if (a % m) * (b % m) != right else right + m, "Reduce once more at the end."), ((a + b) % m, "That is the sum, not the product."), ((a % m + b % m) if (a % m + b % m) != right else right + 1, "Multiply the two remainders, don't add them."), ((right + 1) % m, "Check the last step again.")],
               f"Replace each number by its remainder mod {m} first.", [f"{a} mod {m} = {a % m}, {b} mod {m} = {b % m}", f"{a % m} × {b % m} = {(a % m) * (b % m)}", f"{(a % m) * (b % m)} mod {m} = {right}"], digits=0)


@makes("extended_euclid_inverse", "modular_arithmetic")
def inverse(rng, hard):
    m = rng.choice([26, 26, 19, 23, 31] + ([43, 60, 77] if hard else []))
    a = rng.randint(3, m - 2)
    if math.gcd(a, m) != 1:
        k = math.gcd(a, m)
        if rng.random() < .5:
            raise Again
        return ask("no inverse", f"What is the inverse of **{a} modulo {m}**?", ("there is none", f"gcd({a}, {m}) = {k}, not 1. So no multiple of {a} can be 1 mod {m}."), [(str(m // k), f"{a} × {m // k} is 0 mod {m}, not 1."), (str(pow(a // k, -1, m) if math.gcd(a // k, m) == 1 else k), f"Check it: multiply by {a}. It is never 1."), (str(m - a), f"{a} + {m - a} = {m}: that is the additive inverse.")],
                   "When does a number have an inverse? Look at the gcd.", [f"gcd({a}, {m}) = {k}", "An inverse exists only when the gcd is 1"], typed=False)
    inv = pow(a, -1, m)
    if inv == a or inv == m - a:
        raise Again
    k = (a * inv - 1) // m
    return ask("modular inverse", f"What is the inverse of **{a} modulo {m}**: which x gives {a} · x mod {m} = 1?", (inv, f"{a} × {inv} = {a * inv} = {k} × {m} + 1."), [(m - inv, f"Almost: {a} × {m - inv} mod {m} = {m - 1}, which is −1."), (m - a, f"That is the additive inverse: {a} + {m - a} = {m}."), (a, f"{a} × {a} mod {m} = {a * a % m}, not 1."), ((inv + 1) % m, f"{a} × {(inv + 1) % m} mod {m} = {a * (inv + 1) % m}, not 1.")],
               "Check every answer: multiply, then take the remainder. It must be 1.", [f"Extended Euclid: {a} × {inv} − {m} × {k} = 1", f"So {a}⁻¹ mod {m} = {inv}"], digits=0)


@makes("fermat_euler")
def totient(rng, hard):
    p, q = rng.sample([3, 5, 7, 11, 13, 17], 2)
    if rng.random() < .55:
        return ask("Euler's totient", f"What is **φ({p * q})**? ({p * q} = {p} × {q})", ((p - 1) * (q - 1), "For two different primes: (p − 1)(q − 1)."), [(p * q - 1, "That would be right if the number itself were a prime."), ((p - 1) + (q - 1), "Multiply the two parts, don't add them."), (p * q - p - q, "Very close: the multiples of both primes include 0 only once, so add 1."), (p * q, "That counts all numbers, also the ones with a common factor.")],
                   "How many numbers below it have no common factor with it?", [f"φ({p}) = {p - 1}, φ({q}) = {q - 1}", f"φ({p * q}) = {p - 1} × {q - 1} = {(p - 1) * (q - 1)}"], digits=0)
    a, k = rng.choice([2, 3, 4, 5]), rng.randint(2, 4)
    p = rng.choice([7, 11, 13, 17])
    e, right = (p - 1) * rng.choice([2, 5, 10]) + k, pow(a, k, p)
    if right == 1:
        raise Again
    return ask("Fermat's theorem", f"What is **{a}^{e} mod {p}**? ({p} is a prime.)", (right, f"{a}^{p - 1} mod {p} = 1, so only the rest of the exponent counts."), [(1, f"That is {a}^{p - 1} mod {p}. The exponent {e} has a rest of {k}."), (pow(a, e % p, p), f"The exponent is reduced modulo {p - 1}, not modulo {p}."), (a ** k if a ** k != right else right + 1, f"Right idea, but reduce {a}^{k} modulo {p} at the end."), (p - right, "The sign is wrong.")],
               f"Fermat: {a} to the power of {p - 1} is 1. How often does {p - 1} fit into {e}?", [f"{e} = {e // (p - 1)} × {p - 1} + {k}", f"So it is {a}^{k} = {a ** k}", f"{a ** k} mod {p} = {right}"], digits=0)


@makes("prime_numbers")
def coprime(rng, hard):
    a = rng.choice([12, 15, 18, 20, 21, 28])
    good = rng.choice([x for x in range(20, 60) if math.gcd(a, x) == 1 and any(x % d == 0 for d in range(2, x))])
    bad = rng.sample([x for x in range(20, 60) if 1 < math.gcd(a, x) < x], 3)
    return ask("relatively prime", f"Which number is **relatively prime to {a}**?", (good, f"gcd({a}, {good}) = 1. It does not have to be a prime itself."), [(x, f"Both can be divided by {math.gcd(a, x)}.") for x in bad], "Relatively prime means: no common factor except 1.", [f"Factors of {a}: " + ", ".join(str(d) for d in range(2, a + 1) if a % d == 0), f"{good} has none of them"], typed=False, digits=0)


@makes("miller_rabin")
def split_n(rng, hard):
    v = rng.choice([29, 41, 49, 53, 57, 61, 73, 89, 97, 105, 113] + ([221, 241, 337] if hard else []))
    k, q = 0, v - 1
    while q % 2 == 0:
        k, q = k + 1, q // 2
    if k < 2:
        raise Again

    def show(a, b):
        return f"k = {a}, q = {b}"
    return ask("Miller-Rabin set-up", f"The Miller-Rabin test of n = {v} begins by writing **n − 1 = 2^k · q** with q odd. What are k and q?", (show(k, q), f"2^{k} × {q} = {v - 1}, and {q} is odd."), [(show(k - 1, q * 2), f"{q * 2} is still even: take out one more 2."), (show(k, q + 2), f"2^{k} × {q + 2} = {2 ** k * (q + 2)}, not {v - 1}."), (show(1, v - 1), f"{v - 1} is not odd."), (show(k + 1, q), f"2^{k + 1} × {q} = {2 ** (k + 1) * q}, that is too much.")],
               "Divide n − 1 by 2 until the result is odd. Count the steps.", [" → ".join(str((v - 1) >> i) for i in range(k + 1)), f"{k} times divided by 2, and {q} is left"], typed=False)


@makes("chinese_remainder")
def crt(rng, hard):
    ms = rng.choice([(3, 5), (4, 7), (5, 7), (3, 8)] if not hard else [(3, 5, 7), (2, 3, 5), (3, 4, 5)])
    big = math.prod(ms)
    x = rng.randint(2, big - 1)
    rs = [x % m for m in ms]
    if len(set(rs)) == 1:
        raise Again
    near = [y for y in range(big) if y != x and sum(y % m == r for m, r in zip(ms, rs)) == len(ms) - 1]
    if len(near) < 3:
        raise Again
    wrong = [(y, "Check it: " + ", ".join(f"{y} mod {m} = {y % m}" for m in ms) + ". One of them does not fit.") for y in rng.sample(near, 3)]
    return ask("Chinese remainder", "Which x from 0 to " + f"{big - 1} gives " + " and ".join(f"**x mod {m} = {r}**" for m, r in zip(ms, rs)) + "?", (x, ", ".join(f"{x} mod {m} = {x % m}" for m in ms) + "."), wrong,
               "List the numbers that fit the largest modulus, then test the others.", [f"x mod {ms[-1]} = {rs[-1]}: " + ", ".join(str(y) for y in range(rs[-1], big, ms[-1])), f"Of these, only {x} fits the rest too"], digits=0)


@makes("discrete_logarithms")
def small_dlog(rng, hard):
    p, g = rng.choice([(7, 3), (11, 2), (13, 2), (17, 3), (19, 2)])
    e = rng.randint(3, p - 2)
    y = pow(g, e, p)
    return ask("discrete logarithm", f"Which x gives **{g}^x mod {p} = {y}**? (x from 1 to {p - 1})", (e, f"{g}^{e} mod {p} = {y}."), [(e + 1, f"{g}^{e + 1} mod {p} = {pow(g, e + 1, p)}."), (e - 1, f"{g}^{e - 1} mod {p} = {pow(g, e - 1, p)}."), (y, f"{g}^{y} mod {p} = {pow(g, y, p)}.") if y != e else (e + 2, "One of the powers before it fits."), (p - 1, f"{g}^{p - 1} mod {p} = 1, by Fermat's theorem.")],
               f"Write down the powers of {g} mod {p}, one by one.", [", ".join(f"{g}^{i} = {pow(g, i, p)}" for i in range(1, e + 1))], digits=0)


# ---------- Chapter 3: classical ciphers ----------

@makes("caesar_cipher")
def caesar(rng, hard):
    w, k = rng.choice(WORDS), rng.choice([2, 3, 4, 5, 7])
    c = _shift(w, k)
    if hard or rng.random() < .4:
        return ask("Caesar, decrypt", f"The Caesar cipher with key {k} made **{c.upper()}**. What was the plaintext?", (w, f"Every letter goes {k} places back."), [(_shift(c, k), "You encrypted it once more: decrypting goes backwards."), (_shift(w, 1), "One place too few."), (_shift(w, -1), "One place too many.")],
                   "Which direction undoes the shift?", [", ".join(f"{a.upper()} → {b}" for a, b in zip(c, w))])
    return ask("Caesar, encrypt", f"Encrypt **{w}** with the Caesar cipher, key {k}.", (c.upper(), f"Every letter goes {k} places forward."), [(_shift(w, -k).upper(), "Wrong direction: encrypting goes forward in the alphabet."), (_shift(w, k + 1).upper(), "One place too many: count from the next letter on."), (_shift(w, k - 1).upper(), "One place too few.")],
               "After z it starts again at a.", [", ".join(f"{a} → {b.upper()}" for a, b in zip(w, c))])


def _grid(key):
    out = []
    for ch in key.replace("j", "i") + "abcdefghiklmnopqrstuvwxyz":
        if ch not in out:
            out.append(ch)
    return out


@makes("playfair_cipher")
def playfair_pair(rng, hard):
    key = rng.choice(KEYS)
    g = _grid(key)
    a, b = rng.sample(range(25), 2)
    (ra, ca), (rb, cb) = divmod(a, 5), divmod(b, 5)

    def at(r, c):
        return g[r % 5 * 5 + c % 5].upper()
    box, row, col = at(ra, cb) + at(rb, ca), at(ra, ca + 1) + at(rb, cb + 1), at(ra + 1, ca) + at(rb + 1, cb)
    kind = "row" if ra == rb else "column" if ca == cb else "box"
    right = {"row": row, "column": col, "box": box}[kind]
    say = {"row": "They are in the same row: each letter becomes the one to its right.", "column": "They are in the same column: each letter becomes the one below it.", "box": "Not the same row or column: each letter stays in its row and takes the other one's column."}
    wrong = [({"row": row, "column": col, "box": box}[k], {"row": "That is the rule for two letters in the same row.", "column": "That is the rule for two letters in the same column.", "box": "That is the rule for two letters in different rows and columns."}[k]) for k in ("row", "column", "box") if k != kind]
    wrong = [w for w in wrong if w[0] != (g[a] + g[b]).upper()] + [(right[::-1], "Right letters, wrong order: the first cipher letter belongs to the first plain letter."), ((at(ra, ca - 1) + at(rb, cb - 1)) if kind == "row" else at(ra - 1, ca) + at(rb - 1, cb), "Wrong direction: that is how you decrypt.")]
    return ask("Playfair pair", f"Playfair with the key **{key.upper()}** uses this square (I and J share a place). What does the pair **{g[a]}{g[b]}** become?", (right, say[kind]), wrong, "Find both letters. Same row, same column, or neither?", [f"{g[a]}: row {ra + 1}, column {ca + 1}", f"{g[b]}: row {rb + 1}, column {cb + 1}", say[kind]],
               table=[["", "1", "2", "3", "4", "5"], [[str(r + 1)] + [g[r * 5 + c].upper() for c in range(5)] for r in range(5)]])


@makes("hill_cipher")
def hill_pair(rng, hard):
    k = [[rng.randint(1, 9) for _ in range(2)] for _ in range(2)]
    det = (k[0][0] * k[1][1] - k[0][1] * k[1][0]) % 26
    if math.gcd(det, 26) != 1:
        raise Again
    w = rng.choice(["hi", "go", "ok", "me", "at", "no", "we", "it"])
    p = [ord(c) - A for c in w]

    def text(v):
        return "".join(chr(x % 26 + A) for x in v).upper()
    row = [p[0] * k[0][0] + p[1] * k[1][0], p[0] * k[0][1] + p[1] * k[1][1]]
    col = [k[0][0] * p[0] + k[0][1] * p[1], k[1][0] * p[0] + k[1][1] * p[1]]
    return ask("Hill cipher", f"Hill cipher, C = P K mod 26, with a = 0, b = 1, … The key has the rows **{k[0][0]} {k[0][1]}** and **{k[1][0]} {k[1][1]}**. What does **{w}** become?", (text(row), f"The row ({p[0]}, {p[1]}) times the matrix."), [(text(col), "That is K · P. Here the plaintext is a row in front of the key: C = P K. So use the columns of K."), (text([x + 1 for x in row]), "The letters start with a = 0, not with a = 1."), (text([p[0] * k[0][0], p[1] * k[1][1]]), "Each new number is a sum: both old letters count.")],
               "First number: the plaintext row times the first column of the key.", [f"{w[0]} = {p[0]}, {w[1]} = {p[1]}", f"{p[0]} × {k[0][0]} + {p[1]} × {k[1][0]} = {row[0]}, mod 26 = {row[0] % 26} → {text([row[0]])}", f"{p[0]} × {k[0][1]} + {p[1]} × {k[1][1]} = {row[1]}, mod 26 = {row[1] % 26} → {text([row[1]])}"])


@makes("vigenere_cipher")
def vigenere(rng, hard):
    w, key = rng.choice([x for x in WORDS if len(x) >= 6]), rng.choice(["key", "lemon", "abc", "dog", "cat"])
    ks = [ord(key[i % len(key)]) - A for i in range(len(w))]
    c = "".join(_shift(a, s) for a, s in zip(w, ks)).upper()
    return ask("Vigenère", f"Encrypt **{w}** with the Vigenère cipher, key **{key}**.", (c, "Every letter is shifted by its own key letter (a = 0)."), [("".join(_shift(a, -s) for a, s in zip(w, ks)).upper(), "That is decrypting: you went backwards."), (_shift(w, ks[0]).upper(), "You used only the first key letter: that is a Caesar cipher. Repeat the whole key."), ("".join(_shift(a, s + 1) for a, s in zip(w, ks)).upper(), "The key letter a means a shift of 0, not 1.")],
               "Write the key under the word, again and again.", ["Key: " + " ".join((key * 5)[:len(w)]), ", ".join(f"{a} + {s} → {b}" for a, s, b in zip(w, ks, c))])


def _bits(v, k=8):
    t = format(v, f"0{k}b")
    return t[:4] + " " + t[4:] if k == 8 else t


@makes("one_time_pad", "stream_ciphers", "block_vs_stream")
def xor_bits(rng, hard):
    p, k = rng.randrange(1, 255), rng.randrange(1, 255)
    back = hard and rng.random() < .6
    c = p ^ k
    if len({p ^ k, p | k, p & k, (~(p ^ k)) & 255}) < 4:
        raise Again
    if back:
        return ask("XOR, decrypt", f"The ciphertext is `{_bits(c)}` and the key stream is `{_bits(k)}`. What was the **plaintext**?", (_bits(p), "XOR with the same key again gives the plaintext back."), [(_bits(c | k), "That is OR. XOR gives 0 when both bits are 1."), (_bits(~p & 255), "Every bit is flipped: XOR gives 1 when the bits are different."), (_bits(c & k), "That is AND.")], "What happens when you XOR twice with the same key?", ["Same bits give 0, different bits give 1", f"{_bits(c)} ⊕ {_bits(k)} = {_bits(p)}"])
    return ask("XOR, encrypt", f"The plaintext is `{_bits(p)}` and the key is `{_bits(k)}`. What is the **ciphertext** with XOR?", (_bits(c), "Same bits give 0, different bits give 1."), [(_bits(p | k), "That is OR. XOR gives 0 when both bits are 1."), (_bits(p & k), "That is AND."), (_bits(~c & 255), "The other way round: XOR gives 1 when the bits are different.")], "Compare bit by bit: same or different?", ["Same bits give 0, different bits give 1", f"{_bits(p)} ⊕ {_bits(k)} = {_bits(c)}"])


@makes("transposition_ciphers")
def transpose(rng, hard):
    w = rng.choice(["meetmelater", "helloworld", "sendhelpnow", "comehomesoon", "packetislost"])
    if rng.random() < .5:
        c = w[::2] + w[1::2]
        return ask("rail fence", f"Encrypt **{w}** with a rail fence of depth 2.", (c, "Write it down in a zigzag over two lines. Read the first line, then the second."), [(w[1::2] + w[::2], "The upper line is read first."), (w[::-1], "That is just backwards."), ("".join(w[i::3] for i in range(3)), "Those are three columns, not two rails.")],
                   "Every second letter goes to the lower line.", [f"Upper line: {w[::2]}", f"Lower line: {w[1::2]}", c])
    key = rng.choice([(3, 1, 4, 2), (2, 4, 1, 3), (4, 2, 1, 3)])
    t = (w + "xyzw")[: math.ceil(len(w) / 4) * 4]
    cols = {k: t[i::4] for i, k in enumerate(key)}
    right = "".join(cols[k] for k in (1, 2, 3, 4))
    return ask("row transposition", f"Row transposition with the key **{' '.join(map(str, key))}**. The text is written in rows of 4. What is the ciphertext?", (right, "Read the columns in the order of the key: first the column with number 1."), [("".join(cols[k] for k in key), "You read the columns from left to right. The key says which one comes first."), ("".join(t[(k - 1)::4] for k in key), "The key numbers the columns: column number 1 is where the 1 stands, not the first column."), ("".join("".join(t[r * 4 + key.index(k)] for k in (1, 2, 3, 4)) for r in range(len(t) // 4)), "You read row by row. Read whole columns, from top to bottom.")],
               "Which column has the number 1 above it?", [f"Column {k}: {cols[k]}" for k in (1, 2, 3, 4)] + [right], table=[[str(k) for k in key], [list(t[i:i + 4]) for i in range(0, len(t), 4)]])


@makes("symmetric_cipher_model")
def brute_force(rng, hard):
    k, speed = rng.choice([32, 40, 56]), rng.choice([10 ** 6, 10 ** 9])
    if k == 56 and speed == 10 ** 6:
        raise Again
    t = 2 ** k / speed / 2
    unit, div = ("hours", 3600) if 3600 <= t < 1e6 else ("days", 86400) if t >= 1e6 else ("minutes", 60) if t >= 120 else ("seconds", 1)
    return ask("brute force", f"A key has {k} bits. A computer tries {n(speed)} keys per second. How long does it take **on average** to find the key?", (t / div, "On average, half of all keys must be tried."), [(2 * t / div, "That is the longest time. On average, the key is found after half of them."), (t / div / 2, "Half of the keys, not a quarter."), (t / div * 10, "Check the number of zeros.")],
               "How many keys are there, and how many must be tried on average?", [f"2^{k} = {n(2 ** k)} keys", f"On average half: {n(2 ** (k - 1))}", f"Divided by {n(speed)} per second: about {n(t / div)} {unit}"], unit)


# ---------- Chapters 4 to 6: blocks, fields, AES ----------

@makes("feistel_structure", "des")
def feistel_round(rng, hard):
    left, r, f = rng.randrange(1, 15), rng.randrange(1, 15), rng.randrange(1, 15)
    if len({left, r, f, left ^ f, r ^ f}) < 5:
        raise Again

    def show(a, b):
        return f"L = {_bits(a, 4)}, R = {_bits(b, 4)}"
    return ask("one Feistel round", f"One round of a Feistel cipher: L = `{_bits(left, 4)}`, R = `{_bits(r, 4)}`, and F(R, K) = `{_bits(f, 4)}`. What are the **new L and R**?", (show(r, left ^ f), "The old R moves to the left. The old L is XORed with F and moves to the right."), [(show(left ^ f, r), "Almost: at the end of the round, the halves change places."), (show(r, r ^ f), "F is made from R, but it is XORed with L."), (show(left, r ^ f), "L is the half that gets changed, not R."), (show(r, f), "F alone is not enough: it is XORed with the old L. Otherwise you could not decrypt.")],
               "New L = old R. New R = old L XOR F(R, K).", [f"New L = {_bits(r, 4)}", f"New R = {_bits(left, 4)} ⊕ {_bits(f, 4)} = {_bits(left ^ f, 4)}"], typed=False)


def _poly(v):
    if not v:
        return "0"
    return " + ".join("1" if i == 0 else "x" if i == 1 else f"x^{i}" for i in range(v.bit_length() - 1, -1, -1) if v >> i & 1)


@makes("polynomial_arithmetic", "finite_fields_gf_2n")
def poly_add(rng, hard):
    a, b = rng.randrange(9, 64), rng.randrange(9, 64)
    if a == b or not a & b:
        raise Again
    if hard:
        p = 0
        for i in range(4):
            if (b & 7) >> i & 1:
                p ^= a << i
        b &= 7
        if b < 3:
            raise Again
        plain = a * b
        return ask("polynomials mod 2, times", f"With coefficients mod 2, what is **({_poly(a)}) · ({_poly(b)})**?", (_poly(p), "Multiply every term with every term. Terms that appear twice cancel."), [(_poly(plain), "You carried like with normal numbers. Here 1 + 1 = 0, without a carry."), (_poly(a ^ b), "That is the sum."), (_poly(p ^ 1), "Check the terms with 1.")], "Terms that appear an even number of times disappear.",
                   [f"({_poly(a)}) · {_poly(1 << i)} = {_poly(a << i)}" for i in range(3) if b >> i & 1] + [f"Added mod 2: {_poly(p)}"], typed=False)
    return ask("polynomials mod 2, plus", f"With coefficients mod 2, what is **({_poly(a)}) + ({_poly(b)})**?", (_poly(a ^ b), "1 + 1 = 0: terms that are in both disappear."), [(_poly(a | b), "Terms that are in both must disappear: 1 + 1 = 0."), (_poly(a & b), "Those are just the terms that both have. They are the ones that disappear."), (_poly((a ^ b) ^ (1 << (max(a, b).bit_length() - 1))), "Check the highest term.")], "What is 1 + 1 modulo 2?",
               [f"In both: {_poly(a & b)} → they cancel", f"Left: {_poly(a ^ b)}"], typed=False)


@makes("finite_fields_gf_p", "groups_rings_fields")
def field_p(rng, hard):
    p, a = rng.choice([5, 7, 11, 13]), rng.randint(2, 4)
    b = rng.randint(2, p - 1)
    if a == b:
        raise Again
    r = a * pow(b, -1, p) % p
    return ask("division in GF(p)", f"What is **{a} / {b} in GF({p})**?", (r, f"Dividing means multiplying by the inverse: {b}⁻¹ = {pow(b, -1, p)}."), [(a * b % p, f"That is {a} × {b}. Multiply by the inverse of {b}, not by {b} itself."), ((a - b) % p, "That is the difference."), (pow(b, -1, p), f"That is only the inverse of {b}. Now multiply by {a}."), ("it does not exist", "In a field you can divide by everything except 0.")],
               f"Find the number that gives 1 when you multiply it by {b}, modulo {p}.", [f"{b} × {pow(b, -1, p)} mod {p} = 1", f"{a} × {pow(b, -1, p)} = {a * pow(b, -1, p)}", f"mod {p} = {r}"], digits=0)


def _hex(v):
    return f"{{{v:02x}}}"


@makes("finite_fields_gf_2n", "aes_mixcolumns")
def times_two(rng, hard):
    v = rng.randrange(0x80, 0x100) if rng.random() < .75 else rng.randrange(0x20, 0x80)
    big = v >= 0x80
    if hard:
        r = gf_mul(v, 3)
        return ask("times {03} in GF(2^8)", f"What is **{{03}} · {_hex(v)}** in the field of AES?", (_hex(r), "{03} · x = {02} · x ⊕ x."), [(_hex(gf_mul(v, 2)), "That is {02} times it. For {03}, XOR the byte itself once more."), (_hex(v * 3 & 255), "That is a normal product. Here every plus is an XOR."), (_hex(((v << 1) & 255) ^ v), "The highest bit fell off on the left: then {1b} must be XORed." if big else "Check the shift.")] + [(_hex(r ^ 1), "Check the last bit.")],
                   "{03} = {02} + {01}. Do {02} first.", [f"{{02}} · {_hex(v)} = {_hex(gf_mul(v, 2))}", f"⊕ {_hex(v)} = {_hex(r)}"])
    r = gf_mul(v, 2)
    wrong = [(_hex((v << 1) & 255), "A 1 fell off on the left. Then you must XOR with {1b}.")] if big else [(_hex((v << 1) ^ 0x1b), "The highest bit was 0, so no {1b} is needed.")]
    return ask("times {02} in GF(2^8)", f"What is **{{02}} · {_hex(v)}** in the field of AES?", (_hex(r), "Shift left by one bit" + (", and XOR with {1b}, because a 1 fell off." if big else ". The highest bit was 0, so that is all.")), wrong + [(_hex(v >> 1), "That is a shift to the right."), (_hex(v ^ 2), "That is a sum (XOR), not a product."), (_hex(r ^ 0x10), "Check the XOR of the left half.")],
               "Shift left by one. Did a 1 fall off?", [f"{_hex(v)} = {_bits(v)}", f"Shifted left: {_bits((v << 1) & 255)}"] + (["A 1 fell off: ⊕ 0001 1011"] if big else []) + [f"= {_bits(r)} = {_hex(r)}"])


@makes("aes_structure")
def aes_rounds(rng, hard):
    k = rng.choice([128, 192, 256])
    rounds = {128: 10, 192: 12, 256: 14}
    if rng.random() < .5:
        return ask("AES rounds", f"How many **rounds** does AES have with a {k}-bit key?", (rounds[k], "10, 12 or 14, for 128, 192 or 256 bits."), [(v, f"That is for {b} bits.") for b, v in rounds.items() if b != k] + [(16, "16 rounds: that is DES.")], "The longer the key, the more rounds.", ["128 bits: 10", "192 bits: 12", "256 bits: 14"], "rounds")
    r = rounds[k]
    return ask("round keys", f"AES with a {k}-bit key has {r} rounds. How many **round keys** does it need?", (r + 1, "One for each round, and one more before the first round."), [(r, "AddRoundKey also runs once before the first round."), (r - 1, "Every round needs its own key, and one comes before the first round."), (4 * (r + 1), "That is the number of words: each round key has 4.")], "AddRoundKey runs at the end of every round. And where else?", [f"{r} rounds + 1 at the start = {r + 1}"], "round keys")


@makes("aes_subbytes")
def sbox(rng, hard):
    v = rng.randrange(16, 256)
    hi, lo = v >> 4, v & 15
    if hi == lo:
        raise Again
    return ask("S-box", f"SubBytes replaces the byte **{_hex(v)}**. In which **row and column** of the S-box does AES look?", (f"row {hi:x}, column {lo:x}", f"The left digit is the row, the right one the column. There it finds {_hex(SBOX[v])}."), [(f"row {lo:x}, column {hi:x}", f"Swapped: the left digit is the row. You would find {_hex(SBOX[lo << 4 | hi])}."), (f"row {SBOX[v] >> 4:x}, column {SBOX[v] & 15:x}", f"That is where the inverse S-box looks, to find {_hex(v)} again."), (f"row {hi:x}, column {hi:x}", "The second digit gives the column.")],
               "A byte is two hex digits: one for the row, one for the column.", [f"Left digit {hi:x}: row {hi:x}", f"Right digit {lo:x}: column {lo:x}", f"S-box value: {_hex(SBOX[v])}, and the inverse S-box turns it back into {_hex(INV_SBOX[SBOX[v]])}"], typed=False)


@makes("aes_shiftrows")
def shift_rows(rng, hard):
    row = [rng.randrange(16, 256) for _ in range(4)]
    k = rng.randint(1, 3)

    def show(r):
        return " ".join(f"{x:02x}" for x in r)
    return ask("ShiftRows", f"This is **row {k}** of the AES state (the first row is row 0): `{show(row)}`. How does it look after **ShiftRows**?", (show(row[k:] + row[:k]), f"Row {k} moves {k} byte{'s' if k > 1 else ''} to the left, in a circle."), [(show(row[-k:] + row[:-k]), "That is to the right: InvShiftRows does that."), (show(row), "Only row 0 stays as it is."), (show(row[k + 1:] + row[:k + 1]) if k < 3 else show(row[k - 1:] + row[:k - 1]), f"Row {k} moves by {k}, count from row 0."), (show(row[::-1]), "Nothing is turned around, only shifted.")],
               "Row 0 stays, row 1 moves by 1, and so on. In which direction?", [f"Row {k}: {k} to the left", f"{show(row)} → {show(row[k:] + row[:k])}"])


@makes("aes_addroundkey_key_expansion")
def add_round_key(rng, hard):
    a, b = rng.randrange(16, 256), rng.randrange(16, 256)
    if rng.random() < .35:
        k = rng.choice([128, 192, 256])
        words = {128: 44, 192: 52, 256: 60}
        return ask("key expansion", f"The AES key expansion makes 32-bit **words** from a {k}-bit key. How many words are there in the end?", (words[k], f"{words[k] // 4} round keys with 4 words each."), [(v, f"That is for {b_} bits.") for b_, v in words.items() if b_ != k] + [(words[k] - 4, "One round key is missing: the one before the first round.")], "Each round key has 4 words. How many round keys are there?", [f"{words[k] // 4 - 1} rounds + 1 = {words[k] // 4} round keys", f"{words[k] // 4} × 4 = {words[k]} words"], "words")
    return ask("AddRoundKey", f"AddRoundKey: the state byte is **{_hex(a)}**, the key byte is **{_hex(b)}**. What is the result?", (_hex(a ^ b), "AddRoundKey is just XOR."), [(_hex((a + b) & 255), "Not a normal sum: XOR, bit by bit, without carries."), (_hex(a | b), "That is OR."), (_hex(a & b), "That is AND.")], "“Add” means XOR here.", [f"{_bits(a)} ⊕ {_bits(b)}", f"= {_bits(a ^ b)} = {_hex(a ^ b)}"])


# ---------- Chapters 7 to 9: modes, random bits, RSA ----------

@makes("ecb_cbc", "cfb_ofb", "ctr_mode")
def error_spread(rng, hard):
    i = rng.randint(2, 6)
    mode = rng.choice(["ECB", "CBC", "OFB", "CTR"])
    both, block, bit = f"block {i} completely, and one bit of block {i + 1}", f"only block {i}, completely", f"only one bit of block {i}"
    right = {"ECB": block, "CBC": both, "OFB": bit, "CTR": bit}[mode]
    why = {block: "That is ECB: every block stands alone.", both: f"That is CBC: C{i} is decrypted, and it is also XORed into the next block.", bit: "That is what happens in OFB and CTR: the ciphertext is only XORed with the key stream."}
    return ask("error propagation", f"A message is sent in **{mode} mode**. One bit of ciphertext block **{i}** flips on the way. What is wrong after decrypting?", (right, {"ECB": "Every block is decrypted alone.", "CBC": f"C{i} goes through the decryption, and it is also XORed into the next block.", "OFB": "The key stream does not depend on the ciphertext.", "CTR": "The key stream comes from the counter, not from the ciphertext."}[mode]),
               [(o, why[o]) for o in (block, both, bit) if o != right] + [(f"block {i} and all blocks after it", f"In {mode}, the error does not go on forever.")], f"Where is ciphertext block {i} used when {mode} decrypts?", [{"ECB": "P = D(K, C): only its own block", "CBC": f"P{i} = D(K, C{i}) ⊕ C{i - 1}, and P{i + 1} = D(K, C{i + 1}) ⊕ C{i}", "OFB": "P = C ⊕ key stream: only this bit", "CTR": "P = C ⊕ E(K, counter): only this bit"}[mode]], typed=False)


@makes("prng_algorithms", "random_numbers")
def lcg_next(rng, hard):
    if rng.random() < .4:
        p, q = rng.choice([(7, 11), (7, 19), (11, 19), (11, 23), (7, 23)])
        m, x = p * q, rng.randint(5, p * q - 5)
        x1 = x * x % m
        return ask("Blum Blum Shub", f"Blum Blum Shub with n = {p} × {q} = {m}. Now X = {x}. What are the **next X and the next bit**?", (f"X = {x1}, bit {x1 % 2}", "Square X mod n. The bit is the last bit of the new X."), [(f"X = {x1}, bit {1 - x1 % 2}", f"The bit is X mod 2: {x1} is {'odd, so 1' if x1 % 2 else 'even, so 0'}."), (f"X = {2 * x % m}, bit {2 * x % m % 2}", "X is squared, not doubled."), (f"X = {x * x}, bit {x * x % 2}", f"Reduce it modulo {m} first.")], "X is squared, modulo n. Then look at its last bit.", [f"{x}² = {x * x}", f"{x * x} mod {m} = {x1}", f"{x1} mod 2 = {x1 % 2}"], typed=False)
    a, c, m, x = rng.choice([5, 7, 13, 17]), rng.choice([0, 1, 3, 5]), rng.choice([16, 31, 32, 64]), rng.randint(3, 15)
    r = (a * x + c) % m
    if c == 0 and hard:
        raise Again
    return ask("LCG", f"A linear congruential generator has a = {a}, c = {c}, m = {m}. Now X = {x}. What is the **next X**?", (r, "(a · X + c) mod m."), [((a * x) % m, "You forgot to add c.") if c else (a + x, "Multiply by a, don't add it."), (a * x + c if a * x + c != r else r + m, "Take it modulo m."), ((a + x * (c or 1)) % m, "a is multiplied by X, and c is added."), ((a * (x + c)) % m if c else (r + 1) % m, "First times a, then plus c.")],
               "Multiply, add, then take the remainder.", [f"{a} × {x} + {c} = {a * x + c}", f"{a * x + c} mod {m} = {r}"], digits=0)


@makes("lfsr", "stream_ciphers")
def lfsr_step(rng, hard):
    bits = [rng.randint(0, 1) for _ in range(4)]                 # b3 b2 b1 b0
    taps = rng.choice([(1, 0), (3, 0), (2, 0)])
    if len(set(bits)) == 1:
        raise Again
    new = bits[3 - taps[0]] ^ bits[3 - taps[1]]
    after, s = [new] + bits[:3], "".join(map(str, bits))

    def show(b):
        return "".join(map(str, b))
    return ask("LFSR step", f"An LFSR has the cells b3 b2 b1 b0 = `{s}`. The new bit is **b{taps[0]} ⊕ b{taps[1]}**. It comes in on the left, and everything moves one place to the right. What is in the cells **after one step**?", (show(after), f"New bit {new}, and b0 = {bits[3]} goes out."), [(show([1 - new] + bits[:3]), f"Check the new bit: {bits[3 - taps[0]]} ⊕ {bits[3 - taps[1]]} = {new}."), (show(bits[1:] + [new]), "It moves to the right, not to the left."), (show([bits[3]] + bits[:3]), "The bit that goes out does not come back on the left. The new bit does."), (show([new] + bits[1:]), "All bits move one place, not only the first one.")],
               "First the new bit, then the shift.", [f"b{taps[0]} = {bits[3 - taps[0]]}, b{taps[1]} = {bits[3 - taps[1]]}: new bit {new}", f"Shift to the right: {new} {' '.join(map(str, bits[:3]))}", f"Output: {bits[3]}"])


@makes("rc4")
def rc4_step(rng, hard):
    key = [rng.randint(1, 7) for _ in range(3)]
    s, j, t = list(range(8)), 0, [key[i % 3] for i in range(8)]
    i = rng.randint(1, 3 if hard else 2)
    for k in range(i):
        j = (j + s[k] + t[k]) % 8
        s[k], s[j] = s[j], s[k]
    new = (j + s[i] + t[i]) % 8
    return ask("RC4 set-up", f"A small RC4 with 8 entries. S = `{' '.join(map(str, s))}`, T = `{' '.join(map(str, t))}`, and j = {j}. Now **i = {i}**. What is the **new j**?", (new, "j = (j + S[i] + T[i]) mod 8."), [((s[i] + t[i]) % 8, "You forgot the old j."), ((j + s[i]) % 8, "The key must take part: + T[i]."), ((j + i + t[i]) % 8, "Take S[i], the entry, not i itself."), (j + s[i] + t[i], "Take it modulo 8.")],
               "Three numbers are added: the old j, one from S and one from T.", [f"S[{i}] = {s[i]}, T[{i}] = {t[i]}", f"{j} + {s[i]} + {t[i]} = {j + s[i] + t[i]}", f"mod 8 = {new}, then S[{i}] and S[{new}] swap"])


@makes("rsa", "rsa_computation", "public_key_principles")
def rsa_numbers(rng, hard):
    p, q = rng.choice([(3, 11), (5, 11), (3, 17), (7, 11), (5, 17), (7, 17), (11, 13)])
    m, phi = p * q, (p - 1) * (q - 1)
    e = rng.choice([x for x in range(3, phi) if math.gcd(x, phi) == 1 and x < 24 and pow(x, -1, phi) != x])
    d = pow(e, -1, phi)
    what = rng.choice(["d", "d", "encrypt"])
    if what == "encrypt":
        text = rng.randint(2, min(m - 2, 12))
        c = pow(text, e, m)
        if c in (text, 1):
            raise Again
        return ask("RSA, encrypt", f"Bob's public key is **e = {e}, n = {m}**. Alice sends M = {text}. What is the ciphertext?", (c, "C = M^e mod n."), [(pow(text, e, phi), f"The modulus is n = {m}, not φ(n) = {phi}."), (text * e % m, "M to the power of e, not M times e."), (pow(text, d, m), "That uses d, the private key. Alice doesn't have it."), (pow(e, text, m), "The other way round: the message is the base, e is the exponent.")],
                   "Which key does Alice use, and is it a product or a power?", [f"C = {text}^{e} mod {m}", f"= {c}"], digits=0)
    return ask("RSA, private key", f"RSA with p = {p}, q = {q} and **e = {e}**. What is the private exponent **d**?", (d, f"e · d mod φ(n) = 1: {e} × {d} = {e * d} = {(e * d - 1) // phi} × {phi} + 1."), [(pow(e, -1, m) if math.gcd(e, m) == 1 else phi - e, f"d is the inverse modulo φ(n) = {phi}, not modulo n = {m}." if math.gcd(e, m) == 1 else f"That is the additive inverse. You need {e} · d mod {phi} = 1."), (phi - d, f"{e} × {phi - d} mod {phi} = {phi - 1}, that is −1."), (phi - e, f"That is the additive inverse. You need {e} · d mod {phi} = 1."), (phi, "That is φ(n) itself.")],
               "First φ(n). Then the inverse of e modulo that number.", [f"n = {p} × {q} = {m}", f"φ(n) = {p - 1} × {q - 1} = {phi}", f"{e} × {d} = {e * d}, and {e * d} mod {phi} = 1"], digits=0)


@makes("rsa_security", "rsa")
def break_small_rsa(rng, hard):
    p, q = rng.choice([(5, 11), (7, 11), (5, 13), (7, 13), (11, 17), (13, 17)])
    m, phi = p * q, (p - 1) * (q - 1)
    e = rng.choice([x for x in range(3, phi) if math.gcd(x, phi) == 1 and x < 20 and pow(x, -1, phi) != x])
    d = pow(e, -1, phi)
    return ask("breaking small RSA", f"You see the public key **e = {e}, n = {m}**. The numbers are far too small, so you can break it. What is **d**?", (d, f"Factor n = {p} × {q}, then find the inverse of e modulo {phi}."), [(phi - d, "Check it: e · d mod φ(n) must be 1, not −1."), (pow(e, -1, m) if math.gcd(e, m) == 1 else m - e, "The inverse is taken modulo φ(n), not modulo n."), (e, "e and d are different numbers here."), (phi, "That is φ(n). One more step.")],
               "What can you do with n when it is small?", [f"{m} = {p} × {q}", f"φ(n) = {p - 1} × {q - 1} = {phi}", f"d = {e}⁻¹ mod {phi} = {d}", "With 2048 bits, nobody can do the first step"], digits=0)


# ---------- Chapter 11: hash functions ----------

@makes("sha512_blocks")
def sha_padding(rng, hard):
    size, field, name = (1024, 128, "SHA-512") if not hard or rng.random() < .6 else (512, 64, "SHA-256")
    bits = rng.choice([rng.randint(40, 380) * 8, rng.randint(300, 3200), size - field, 2 * size - field])
    pad = (-bits - field) % size or size
    blocks = (bits + pad + field) // size
    if rng.random() < .3:
        return ask("number of blocks", f"A message has **{bits} bits**. {name} adds padding and a length field of {field} bits. How many **blocks of {size} bits** are there?", (blocks, f"{bits} + {pad} + {field} = {blocks * size} = {blocks} × {size}."), [(-(-bits // size) if -(-bits // size) != blocks else blocks + 1, "Padding and length need room, too."), (blocks + 2, "Count again: message, padding and length together."), (max(0, blocks - 1) if blocks > 1 else 4, f"{size} bits each. The last block must have room for the length.")],
                   "Message + padding + length must be a multiple of the block.", [f"{bits} + {field} = {bits + field}", f"The next multiple of {size} is {blocks * size}", f"{blocks * size} / {size} = {blocks} blocks"], digits=0)
    wrong = [(pad + field, f"The {field} bits for the length don't count as padding."), ((-bits) % size or size, f"You forgot the {field} bits for the length."), ((bits + field) % size, "That's how far the message goes into the last block. You need the rest."), (pad - 1, "The 1 at the start belongs to the padding, too.")]
    if (-bits - field) % size == 0:
        wrong[0] = (0, "It already fits, but there is always padding. So go on to the next multiple.")
    return ask(f"{name} padding", f"A message has **{bits} bits**. How many **bits of padding** does {name} add? (The length field has {field} bits.)", (pad, f"A 1 and {pad - 1} zeros."), wrong,
               f"Message + padding + {field} must be a multiple of {size}.", [f"{bits} + {field} = {bits + field}", f"The next multiple of {size} is {bits + pad + field}", f"{bits + pad + field} − {bits + field} = {pad}"], digits=0)


@makes("sha512_round")
def sha_functions(rng, hard):
    x, y, z = rng.sample(range(1, 16), 3)
    maj, cond = (x & y) ^ (y & z) ^ (z & x), ((x & y) ^ (~x & z)) & 15
    h = "0123456789ABCDEF"
    bits = [_bits(v, 4) for v in (x, y, z)]
    if rng.random() < .5:
        if maj in (x ^ y ^ z, x & y & z):
            raise Again
        return ask("majority", f"SHA-512: the first hex digits of A, B and C are **{h[x]}, {h[y]} and {h[z]}**. What does the **majority function** give? (One hex digit)", (h[maj], f"In each column, the bit that at least two of them have: {_bits(maj, 4)}."), [(h[x ^ y ^ z], "That is the XOR of the three. Majority is a vote."), (h[cond], "That is the conditional function, where the first one decides."), (h[x | y | z], "That is OR: one 1 is not enough, you need two."), (h[x & y & z], "That is AND: two of three are enough.")],
                   "Write the three digits in bits, one below the other, and let each column vote.", [f"{h[a]} = {b}" for a, b in zip((x, y, z), bits)] + [f"The majority of each column: {_bits(maj, 4)} = {h[maj]}"])
    if cond in (x ^ y ^ z, maj):
        raise Again
    other = ((x & z) ^ (~x & y)) & 15
    return ask("conditional", f"SHA-512: the first hex digits of E, F and G are **{h[x]}, {h[y]} and {h[z]}**. What does the **conditional function** give? (One hex digit)", (h[cond], f"Where E has a 1, take F. Where it has a 0, take G: {_bits(cond, 4)}."), [(h[other], "The other way round: a 1 in E takes the bit of F."), (h[maj], "That is the majority function."), (h[x ^ y ^ z], "That is the XOR of the three."), (h[x & y], "Don't forget the bits of G, where E has a 0.")],
               "E is a switch: 1 takes the bit of F, 0 takes the bit of G.", [f"E = {bits[0]}", f"F = {bits[1]}", f"G = {bits[2]}", f"Result: {_bits(cond, 4)} = {h[cond]}"])


@makes("sha512_round")
def word_schedule(rng, hard):
    t = rng.randint(18, 79)
    right = [t - 16, t - 15, t - 7, t - 2]

    def show(ws):
        return ", ".join(f"W{w}" for w in ws)
    return ask("message schedule", f"SHA-512: which four words are used to make **W{t}**?", (show(right), "16, 15, 7 and 2 places back."), [(show([t - 4, t - 3, t - 2, t - 1]), "It's not the last four words."), (show([t - 16, t - 14, t - 7, t - 1]), "16, 15, 7 and 2 places back: check the second one and the last one."), (show([t - 15, t - 14, t - 6, t - 1]), "Everything is one place too far. Count back from the new word."), (show([t - 8, t - 7, t - 4, t - 2]), "The oldest one is 16 places back.")],
               "Remember the four steps back: 16, 15, 7 and 2.", [f"{t} − {k} = {t - k}" for k in (16, 15, 7, 2)], typed=False)


@makes("simple_hashes")
def xor_hash(rng, hard):
    if rng.random() < .5:
        word = rng.choice(["CODE", "NODE", "LAMP", "DATA", "HOST", "LINK", "PORT", "JOB", "SUN", "TEA", "MAP"])
        vals = [ord(c) for c in word]
        right = 0
        for v in vals:
            right ^= v
        total = sum(vals)
        return ask("XOR hash", f"A simple hash is the XOR of all bytes. The word **{word}** has the bytes {' '.join(f'{v:02X}' for v in vals)} (hex). What is its hash? (hex)", (f"{right:02X}", "XOR column by column, bit after bit."), [(f"{total & 255:02X}" if total & 255 != right else f"{total & 255 ^ 1:02X}", "That is the sum. XOR has no carry."), (f"{right ^ vals[-1]:02X}", "You forgot the last letter."), (f"{right ^ vals[0]:02X}", "You forgot the first letter."), (f"{right ^ 255:02X}", "All bits are the wrong way round.")],
                   "Equal digits cancel out. Work with the first hex digits, and then with the second ones.", [f"{' ⊕ '.join(f'{v:02X}' for v in vals)} = {right:02X}"])
    good, bad = rng.sample(range(16, 256), 2)
    return ask("repair block", f"A hash is the XOR of all bytes. The real message has the hash **{good:02X}**, and the fake one has **{bad:02X}** (hex). Which byte must the attacker add, so that nobody notices it? (hex)", (f"{good ^ bad:02X}", f"{bad:02X} ⊕ {good ^ bad:02X} = {good:02X}."), [(f"{abs(good - bad):02X}" if abs(good - bad) != good ^ bad else f"{(good + bad) & 255:02X}", "Not the difference: with XOR, there is no minus and no carry."), (f"{good:02X}", f"{bad:02X} ⊕ {good:02X} is not {good:02X}."), (f"{bad:02X}", "Then the hash would be 00."), (f"{good & bad:02X}", "That is AND.")],
               "Which value turns the wrong hash into the right one?", [f"{good:02X} ⊕ {bad:02X} = {good ^ bad:02X}", f"Check: {bad:02X} ⊕ {good ^ bad:02X} = {good:02X}"])


@makes("hash_attacks", "hash_requirements")
def hash_effort(rng, hard):
    if rng.random() < .35:
        n_, b = rng.choice([(8, 20), (16, 24), (64, 100), (128, 200), (160, 512), (256, 1024)])
        return ask("preimages", f"Messages have **{b} bits**, and the hash has **{n_} bits**. How many messages share one hash, on average?", (f"2^{b - n_}", f"2^{b} messages / 2^{n_} hashes."), [(f"2^{b // n_}" if b // n_ != b - n_ else f"2^{b + n_}", "Subtract the exponents, don't divide them."), (f"2^{n_}", "That is the number of hashes."), (f"2^{b}", "That is the number of messages."), (f"{b - n_}", "It's 2 to the power of that.")],
                   "Number of messages divided by number of hashes.", [f"2^{b} / 2^{n_} = 2^({b} − {n_}) = 2^{b - n_}"], typed=False)
    m = rng.choice([64, 80, 96, 128, 160, 192, 224, 256, 384, 512])
    if rng.random() < .6:
        return ask("collision effort", f"A hash has **{m} bits**. About how many tries does it take to find **any two** messages with the same hash?", (f"2^{m // 2}", "Any two may match: the birthday attack."), [(f"2^{m}", "That's for one given hash. Here, any two may match."), (f"2^{m - 1}", "Half of the tries is one bit less. But the birthday attack halves the exponent."), (f"2^{m // 4}", "Halve the number of bits once, not twice."), (f"{m // 2}", "It's 2 to the power of that.")],
                   "Any two may match. What did the 23 people have to do with it?", [f"√(2^{m}) = 2^({m}/2) = 2^{m // 2}"], typed=False)
    return ask("preimage effort", f"A hash has **{m} bits**. You look for a message for **one given hash**, by brute force. How many tries do you need **on average** (as on the slides)?", (f"2^{m - 1}", "On average, half of all possibilities."), [(f"2^{m // 2}", "That's for any two messages. Here, the hash is given."), (f"2^{m}", "These are all possibilities. On average, half of them are enough."), (f"2^{m} / {m}", "Half of 2^m is 2^(m−1)."), (f"2^{m // 2 - 1}", "The birthday attack doesn't help with a given hash.")],
               "Half of 2^m is one bit less.", [f"2^{m} / 2 = 2^{m - 1}"], typed=False)


# ---------- Chapter 13: passwords and biometrics ----------

@makes("password_cracking", "password_choice")
def cracking_work(rng, hard):
    if rng.random() < .4:
        kinds, k = rng.choice([(128, 7), (64, 6), (256, 8), (32, 5)])
        length = rng.choice([6, 7, 8, 9, 10, 12])
        bits = k * length
        return ask("number of passwords", f"A password has **{length} characters**, and there are **{kinds} choices** for each. How many passwords are there?", (f"2^{bits}", f"{kinds} = 2^{k}, so ({kinds})^{length} = 2^({k} · {length})."), [(f"2^{k + length}", "Multiply the exponents, don't add them."), (f"2^{8 * length}" if k != 8 else f"2^{7 * length}", f"Each character has {k} bits here: {kinds} = 2^{k}."), (f"{kinds * length}", "Not times: every character multiplies the number of passwords."), (f"2^{bits - 1}", "That's the average number of tries, not the number of passwords.")],
                   f"Write {kinds} as a power of 2 first.", [f"{kinds} = 2^{k}", f"(2^{k})^{length} = 2^{bits}"], typed=False)
    p, u, d = rng.choice([(56, 10, 20), (56, 10, 20), (48, 8, 16), (60, 12, 22), (52, 9, 18)])
    case = rng.choice(["one", "any", "salted", "dict"])
    start = f"There are 2^{p} possible passwords. A stolen file has 2^{u} different hashed passwords. "
    if case == "one":
        return ask("one password", start + "The attacker wants **one certain** password, and has **no dictionary**. How many hashes on average?", (f"2^{p - 1}", "Half of all passwords. A salt changes nothing here."), [(f"2^{p}", "On average, half of them are enough."), (f"2^{p - 1 - u}", "The other users don't help: she wants one certain password."), (f"2^{p // 2}", "That's the birthday attack. Here, one hash is given."), (f"2^{u}", "That's the number of users.")],
                   "Half of all possibilities.", [f"2^{p} / 2 = 2^{p - 1}"], typed=False)
    if case == "dict":
        return ask("dictionary and salt", start + f"The passwords are **salted**. The attacker has a dictionary with 2^{d} words, and a password is in it with a chance of **1/4**. About how many hashes does she need until she has **any one** password?", (f"2^{d + 2}", "Size of the dictionary / chance."), [(f"2^{d}", "In three of four cases, the password isn't in it. So she needs more than one round."), (f"2^{d - 2}", "Divide by 1/4, that means: times 4."), (f"2^{d - u}", "With a salt, she can't compare one hash with all users."), (f"2^{p - 1}", "That's without a dictionary.")],
                   "Work ≈ size of the dictionary / chance that a password is in it.", [f"2^{d} / (1/4) = 2^{d} · 2^2 = 2^{d + 2}"], typed=False)
    salted = case == "salted"
    return ask("any password, " + ("with" if salted else "without") + " salt", start + f"They are stored **{'with' if salted else 'without'} salt**. The attacker has no dictionary, and wants **any one** of them. How many hashes on average?", (f"2^{p - 1 if salted else p - 1 - u}", "With a salt, each hash can be compared with only one user." if salted else f"Each hash can be compared with all 2^{u} users."), [(f"2^{p - 1 - u if salted else p - 1}", "That would be without a salt." if salted else "That would be with a salt."), (f"2^{p - u}", "Don't forget the average: half of it."), (f"2^{p}", "These are all passwords."), (f"2^{(p - 1) // 2}", "That's the birthday attack. Here, the hashes are given.")],
               "How many lines of the file can one hash be compared with?", [f"Half of all passwords: 2^{p - 1}"] + ([] if salted else [f"One hash is good for 2^{u} comparisons: 2^{p - 1} / 2^{u} = 2^{p - 1 - u}"]), typed=False)


@makes("biometric_examples")
def iris_distance(rng, hard):
    size = rng.choice([8, 10, 12] if hard else [8, 10])
    a = [rng.randint(0, 1) for _ in range(size)]
    diff = rng.randint(1, size // 2 + 1)
    places = set(rng.sample(range(size), diff))
    b = [v ^ (k in places) for k, v in enumerate(a)]
    g = math.gcd(diff, size)
    if diff in (size - diff, size // 2) or size - diff == diff + 1:
        raise Again

    def show(k):
        return f"{k}/{size}"
    return ask("Hamming distance", f"Two iris codes: `{''.join(map(str, a))}` and `{''.join(map(str, b))}`. What is their **distance d**?", (show(diff), f"{diff} of {size} bits are different{f', that is {diff // g}/{size // g}' if g > 1 else ''}. The door {'opens' if diff / size < .32 else 'stays closed'} (line at 0.32)."), [(show(size - diff), "These are the equal bits. Count the different ones."), (show(diff + 1), "Count again, place by place."), (f"{diff}/{size * 2}", f"{size} bits are compared, not {size * 2}."), (f"{diff}", "Divide by the number of bits.")],
               "Count the places where the two codes are different, and divide by the length.", [f"Different places: {diff}", f"d = {diff}/{size} = {diff / size:.2f}"], typed=False)


@makes("password_cracking")
def bits_and_time(rng, hard):
    days, extra = rng.choice([2, 5, 10, 39, 100]), rng.choice([1, 2, 3, 4, 5])
    return ask("extra bits", f"A computer needs **{days} days** to crack a random password. Now the password gets **{extra} more random bit{'s' if extra > 1 else ''}**. How many days does it take now?", (days * 2 ** extra, f"Every bit doubles the time: {days} × 2^{extra}."), [(days + extra, "Every bit doubles the time. It doesn't add a day."), (days * extra * 2 if days * extra * 2 != days * 2 ** extra else days * extra * 3, "Double it for every bit: 2 × 2 × ..."), (days * 2 ** (extra + 1), "One doubling too many."), (days * 10 ** extra, "In binary, one more digit means times 2, not times 10.")],
               "What does one more bit do to the number of passwords?", [f"2^{extra} = {2 ** extra}", f"{days} × {2 ** extra} = {days * 2 ** extra} days"], digits=0)
