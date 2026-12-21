"""The teaching part of every course figure, for a viewer who knows nothing yet.

A video that only reads a table ("x = 0, y = 1") explains nothing to a beginner. So
every figure carries a LESSON, said before its first step:

- why:     the problem this solves, why anyone needs it
- terms:   every word and symbol of the figure, in everyday words
- formula: the rule in words, each letter said with what it stands for
- read:    how to read the picture (its rows, columns, bars or lanes)
- because: why the method gives the right answer (said with the finished figure)
- must:    words the narration has to contain (a term that is never defined is caught)

and, for the figures whose steps were only a row of numbers, new step texts that say
what each step does with its numbers and why. The numbers all come from the figure
itself, so they are always right. teaching.apply() is run on every figure that
visual_kit builds."""
import re

# ---------------------------------------------------------------- small helpers


def _rows(visual):
    return visual.get("all_rows") or (visual.get("details") or {}).get("rows") or []


def _int(text):
    return int(str(text).strip())


def _poly_bits(poly):
    """'x^8 + x^4 + x^3 + x + 1' -> 0b100011011."""
    value = 0
    for term in str(poly).replace(" ", "").split("+"):
        if not term:
            continue
        if term == "1":
            value |= 1
        elif term == "x":
            value |= 2
        else:
            m = re.fullmatch(r"x\^(\d+)", term)
            if not m:
                raise ValueError(term)
            value |= 1 << int(m.group(1))
    return value


def _poly(bits, width=None):
    """0b10011 -> 'x^4 + x + 1'."""
    terms = []
    for p in range((width or bits.bit_length()) - 1, -1, -1):
        if bits >> p & 1:
            terms.append("1" if p == 0 else "x" if p == 1 else f"x^{p}")
    return " + ".join(terms) or "0"


def _cell(text):
    """A Dijkstra cell '4,x' -> (4, 'x'); 'inf' or '' -> (None, '')."""
    text = str(text).strip()
    if not text or text in ("inf", "infinity", "∞"):
        return None, ""
    cost, _, via = text.partition(",")
    return float(cost), via.strip()


def _num(v):
    return f"{v:g}" if isinstance(v, float) else str(v)


def gf_terms(n=8):
    """The words of GF(2^n), for a field of n-bit elements."""
    size = 2 ** n
    example = "00010011 has 1s at the places of x^4, x^1 and x^0, so it means x^4 + x + 1" if n >= 5 else \
        "0011 has 1s at the places of x^1 and x^0, so it means x + 1"
    return [
        "GF stands for Galois field, named after the French mathematician Évariste Galois: a FIELD is a set of "
        "numbers where you can add, subtract, multiply and divide, and the answer is always back inside the same "
        "set",
        f"a FINITE field has only a fixed number of elements; GF(2^{n}) has 2^{n} = {size} of them, so every "
        f"element fits in {n} bits" + (", one byte, which is why computers and AES like it" if n == 8 else ""),
        f"each bit is the coefficient of a power of x, so {n} bits are a polynomial: {example}",
        "the coefficients are only 0 or 1, and 1 + 1 = 0, so adding two elements is XOR, bit by bit: equal bits "
        "give 0 and different bits give 1; subtracting is the very same XOR",
        "m(x) is the IRREDUCIBLE polynomial of the field: it cannot be split into a product of smaller "
        "polynomials, like a prime number cannot be split into smaller factors; every result is reduced modulo "
        "m(x), so it stays inside the field",
    ]


MOD_TERM = ("mod means the remainder after dividing: 17 mod 5 = 2, because 17 = 3 x 5 + 2; arithmetic 'modulo n' "
            "keeps only remainders, so the numbers never grow past n")


# ---------------------------------------------------------------- lessons with their own steps

def _gf2n_multiply(visual):
    rows = _rows(visual)
    note = visual.get("note", "")
    m = re.search(r"m\(x\) = ([^,]+?)\s*$", note)
    mod = _poly_bits(m.group(1)) if m else 0x11B
    width = len(rows[0][1])
    low = mod & ((1 << width) - 1)
    a_bits = sum(1 << i for i, r in enumerate(rows) if r[3])
    a, b = (re.findall(r"\{(\w+)\}", note) + ["a", "b"])[:2] if note.count("{") == 2 else ("a", "b")
    steps, prev = [], None
    for i, (step, value, xor, used) in enumerate(rows):
        use = (f"{a} has a 1 at x^{i}, so this row is used" if used else
               f"{a} has a 0 at x^{i}, so this row is not used")
        if i == 0:
            steps.append(f"we start with {b} itself, {value}; {use}")
        elif xor != "-":
            shifted = format((_int_bits(prev) << 1) & ((1 << width) - 1), f"0{width}b")
            steps.append(f"multiply by x once more: shift {prev} one place to the left, which gives {shifted}; "
                         f"the bit that fell off the top was 1, which stands for x^{width}, and in this field "
                         f"x^{width} = {_poly(low, width)}, so we XOR with {format(low, f'0{width}b')} to bring the "
                         f"result back inside the field: {value}; {use}")
        else:
            steps.append(f"multiply by x once more: shift {prev} one place to the left, which gives {value}; the "
                         f"bit that fell off the top was 0, so nothing has to be reduced; {use}")
        prev = value
    used = [r[1] for r in rows if r[3]]
    total = 0
    for v in used:
        total ^= _int_bits(v)
    return {
        "why": "AES, the cipher that protects most of the internet, mixes the bytes of a message by multiplying "
               "them in GF(2^8); we need a multiplication whose answer is again an element of the same size, and "
               "that can be undone",
        "terms": gf_terms(width) + [f"a = {_poly(a_bits)} and b are the two elements we multiply"],
        "formula": "multiplying by x is a shift one place to the left; a times b is b + x·b + x^2·b and so on, keeping "
                   "only the powers of x where a has a 1 bit, and adding means XOR",
        "read": "each row is b multiplied by one more x; 'value' is that result in bits; 'top bit was 1' shows "
                f"where the shift went past {width} bits and was reduced with an XOR; 'used' marks the rows where a has "
                "a 1 bit, and those rows are XORed together at the end",
        "steps": steps,
        "because": f"XOR the used rows, {' and '.join(used)}: that gives {format(total, f'0{width}b')}, the "
                   f"polynomial {_poly(total)}; it is exactly a times b reduced modulo m(x), and it fits in "
                   f"{width} bits, so it is again an element of the field",
        "must": [r"galois|finite field", r"irreducible", r"\bxor\b|exclusive or"],
    }


def goes_into(big, small, q):
    """Euclid's division said the right way round: "550 goes into 1759 3 times" (never
    "1759 goes into 550")."""
    times = "once" if str(q).strip() == "1" else f"{q} times"
    return f"{small} goes into {big} {times}"


def _int_bits(text):
    return int(str(text), 2)


def _extended_euclid(visual):
    rows = _rows(visual)
    a, b = _int(rows[0][1]), _int(rows[1][1])
    steps = [f"we start with r = {a}, which we can write as {a} times 1 plus {b} times 0, so x = 1 and y = 0",
             f"the next r is {b} = {a} times 0 plus {b} times 1, so x = 0 and y = 1"]
    for k in range(2, len(rows)):
        i, r, q, x, y = rows[k]
        r1, r2 = rows[k - 2][1], rows[k - 1][1]
        if _int(r) == 0:
            steps.append(f"{goes_into(r1, r2, q)} exactly, remainder 0, so we stop: the last remainder "
                         f"that was not 0, {r2}, is the greatest common divisor")
            continue
        x2, x1, y2, y1 = rows[k - 2][3], rows[k - 1][3], rows[k - 2][4], rows[k - 1][4]
        steps.append(f"{goes_into(r1, r2, q)}, remainder {r}; the multipliers follow the same rule: "
                     f"x = {x2} minus {q} times {x1} = {x}, and y = {y2} minus {q} times {y1} = {y}; "
                     f"check: {a} times {x} plus {b} times {y} is {r}")
    last = rows[-2] if _int(rows[-1][1]) == 0 else rows[-1]
    g, x, y = _int(last[1]), _int(last[3]), _int(last[4])
    because = (f"every row keeps r = {a}·x + {b}·y true, so at the end {g} = {a} times {x} plus {b} times {y}")
    if g == 1:
        inv = y % a
        because += (f"; take that modulo {a}: the {a}·x part disappears, so {b} times {y} leaves remainder 1, "
                    f"which means the inverse of {b} modulo {a} is {inv}" + (f" ({y} + {a})" if y < 0 else "")
                    + f"; check: {b} times {inv} = {b * inv}, and {b * inv} mod {a} = 1")
    return {
        "why": "dividing is easy with normal numbers, but in modular arithmetic there is no fraction 1/b; we need "
               "a whole number that does the job of 1/b, the INVERSE, and RSA and many ciphers need it to build "
               "their keys; the extended Euclidean algorithm finds it quickly even for huge numbers",
        "terms": ["the greatest common divisor, gcd, of two numbers is the biggest number that divides both "
                  "of them exactly; when it is 1 they share no factor",
                  MOD_TERM,
                  f"the INVERSE of {b} modulo {a} is the number that, multiplied by {b}, leaves remainder 1 when "
                  f"divided by {a}; it exists only when the gcd is 1",
                  "the extended algorithm finds the gcd AND two whole numbers x and y with a·x + b·y = gcd"],
        "formula": "divide the two remainders above: q is how many times it fits and r is what is left; then the "
                   "new x is the x two rows up minus q times the x just above, and the same for y",
        "read": "i counts the rows; r is the remainder; q is the quotient, how many times it fitted; x and y "
                f"are the multipliers, and every row keeps r = {a} times x plus {b} times y",
        "steps": steps,
        "because": because,
        "must": [r"greatest common divisor|\bgcd\b", r"inverse|remainder"],
    }


def _gcd(visual):
    rows = _rows(visual)
    steps = []
    for a, b, q, r in rows:
        if _int(r) == 0:
            steps.append(f"{goes_into(a, b, q)} exactly, remainder 0: {b} divides {a} with nothing left, "
                         f"so {b} is the greatest common divisor")
        else:
            steps.append(f"{goes_into(a, b, q)}, remainder {r}, because {a} = {q} times {b} plus {r}; any "
                         f"number that divides {a} and {b} also divides {r}, so now we only need the gcd of "
                         f"{b} and {r}, which are smaller")
    g = rows[-1][1]
    return {
        "why": "the gcd tells us whether two numbers share a factor; in cryptography it decides whether a key "
               "works (RSA needs e and phi(n) to have gcd 1), and Euclid's method finds it in a few steps "
               "instead of trying every divisor",
        "terms": ["the greatest common divisor, gcd, of two numbers is the biggest number that divides both of "
                  "them exactly", "div is how many whole times one number fits in another, and " + MOD_TERM],
        "formula": "gcd(a, b) = gcd(b, a mod b): replace the pair by the smaller number and the remainder, "
                   "again and again, until the remainder is 0",
        "read": "each row divides a by b: q is how many times b fits, r is what is left over; the next row "
                "moves b and r to the left",
        "steps": steps,
        "because": f"the remainder became 0, so the last divisor, {g}, divides everything above it; that makes "
                   f"{g} the greatest common divisor" + (", and since it is 1 the numbers are relatively prime"
                                                         if g == "1" else ""),
        "must": [r"greatest common divisor|\bgcd\b", r"remainder"],
    }


def _modular_inverse(visual):
    rows = _rows(visual)
    m = re.search(r"Inverse of (-?\d+) mod (\d+)", visual.get("title", ""))
    a, n = (int(m.group(1)), int(m.group(2))) if m else (None, None)
    steps = [f"r2 is now 0, so we stop: there is nothing left to divide; r1 = {r1} is the greatest common "
             f"divisor, and t1 = {t1} is the inverse" + (f", or {int(t1) % n} after adding {n} to make it positive"
                                                        if n and t1.lstrip("-").isdigit() and int(t1) < 0 else "")
             if r2.strip() == "0" else
             f"{goes_into(r1, r2, q)}, remainder {r}; then t = {t1} minus {q} times {t2} = {t}; the "
             f"pairs move one place to the left for the next row" for q, r1, r2, r, t1, t2, t in rows]
    found = re.search(r"= (-?\d+)", visual.get("result", ""))
    because = "when the remainder r2 reaches 0, r1 is the gcd and t1 is the inverse"
    if found and a is not None:
        inv = int(found.group(1))
        because += (f": {a} times {inv} = {a * inv}, and {a * inv} mod {n} = {(a * inv) % n}, so {inv} really "
                    f"undoes multiplying by {a}")
    return {
        "why": "in modular arithmetic there is no fraction 1/a, so to 'divide by a' we multiply by its inverse; "
               "ciphers like affine, Hill and RSA need it to decrypt",
        "terms": [MOD_TERM, f"the INVERSE of {a} modulo {n} is the number t with {a} times t leaving remainder "
                            f"1 when divided by {n}; it exists only when {a} and {n} share no factor"],
        "formula": "divide r1 by r2 (q is the quotient, r the remainder) and compute t = t1 minus q times t2; then "
                   "shift: r1 becomes r2, r2 becomes r, t1 becomes t2 and t2 becomes t",
        "read": f"we start with r1 = {n}, r2 = {a}, t1 = 0 and t2 = 1; each row is one division",
        "steps": steps,
        "because": because,
        "must": [r"inverse", r"remainder"],
    }


def _modular_power(visual):
    rows = _rows(visual)
    m = re.search(r"(-?\d+)\^(-?\d+) mod (\d+) = (\d+)", visual.get("result", ""))
    if not m:
        return None
    a, e, n, answer = (int(g) for g in m.groups())
    if e < 0:
        return None
    steps, value = [], None
    for bit, square, multiply, now in rows:
        sq = re.match(r"(\d+)\^2 = (\d+)", square)
        part = (f"the next bit of the exponent is {bit}; first we square: {sq.group(1)} times {sq.group(1)} is "
                f"{int(sq.group(1)) ** 2}, and modulo {n} that is {sq.group(2)}") if sq else f"the next bit is {bit}"
        mul = re.match(r"(\d+) \* (\d+) = (\d+)", str(multiply))
        if bit == "1" and mul:
            part += (f"; the bit is 1, so we also multiply by {a}: {mul.group(1)} times {mul.group(2)} is "
                     f"{int(mul.group(1)) * int(mul.group(2))}, and modulo {n} that is {mul.group(3)}")
        else:
            part += "; the bit is 0, so we do not multiply"
        steps.append(part + f"; the value is now {now}")
        value = now
    return {
        "why": f"RSA encrypts by computing a power modulo n; {a}^{e} written out has about "
               f"{max(1, round(e * __import__('math').log10(max(abs(a), 2))))} digits, far too big, but "
               f"square-and-multiply keeps every number below {n} and needs only about two steps per bit",
        "terms": [MOD_TERM, f"{a}^{e} mod {n} means {a} multiplied by itself {e} times, keeping only the remainder "
                            f"after dividing by {n}",
                  f"the exponent {e} written in binary, in ones and zeros, is {bin(e)[2:]}"],
        "formula": "go through the bits of the exponent from the left: always square the value; when the bit is 1 "
                   "also multiply by the base; take the remainder after every operation",
        "read": "each row is one bit of the exponent: the square, the multiply when the bit is 1, and the value "
                "so far",
        "steps": steps,
        "because": f"squaring doubles the exponent reached so far and multiplying adds 1, which builds {e} bit by "
                   f"bit, so the last value, {value}, is {a}^{e} mod {n} = {answer}",
        "must": [r"squar", r"binary|\bbits?\b", r"remainder|modulo|\bmod\b"],
    }


def _miller_rabin(visual):
    rows = _rows(visual)
    note = visual.get("note", "")
    m = re.search(r"n - 1 = (\d+) = 2\^(\d+) \* (\d+),\s+a = (\d+)", note)
    n = re.search(r"n = (\d+)", visual.get("title", ""))
    if not (m and n):
        return None
    n1, k, q, a = (int(g) for g in m.groups())
    n = int(n.group(1))
    steps, prev = [], None
    for j, expr, value in rows:
        v = int(value)
        meaning = (" which is 1, so the test passes at once: n is probably prime" if j == "0" and v == 1 else
                   " which is n minus 1, so the test passes: n is probably prime" if v == n - 1 else
                   " which is 1, but the value before it was not n minus 1: a square root of 1 that only a "
                   "composite number can have" if v == 1 else
                   " neither 1 nor n minus 1, so we keep squaring")
        if j == "0":
            steps.append(f"first a^q: {a}^{q} mod {n} = {v},{meaning}")
        else:
            steps.append(f"square the previous value: {prev} squared mod {n} = {v},{meaning}")
        prev = v
    return {
        "why": "RSA needs huge prime numbers; checking every possible divisor of a 300-digit number would take "
               "longer than the age of the universe, so we use a fast test that catches composite numbers",
        "terms": ["a PRIME number has no divisors except 1 and itself; a COMPOSITE number has other divisors",
                  MOD_TERM,
                  f"we write n minus 1 = {n1} as 2^{k} times {q}: halve it {k} times until an odd number, q = {q}, "
                  f"is left", f"a = {a} is the base we test with"],
        "formula": "compute a^q mod n, then square it again and again; n passes if the first value is 1 or any "
                   "value is n minus 1, otherwise n is certainly composite",
        "read": "each row j is a^(q times 2^j) mod n: every row is the square of the row above",
        "steps": steps,
        "because": "if n is prime, Fermat's little theorem says a^(n minus 1) mod n = 1, and the only numbers whose "
                   "square is 1 are 1 and n minus 1; so a sequence that never shows them proves n is not prime, "
                   f"while passing means probably prime; here: {visual.get('result', '')}",
        "must": [r"prime|composite", r"squar"],
    }


def _chinese_remainder(visual):
    rows = _rows(visual)
    m = re.search(r"M = (\d+)", visual.get("note", ""))
    res = re.search(r"x = (\d+) mod (\d+) = (\d+)", visual.get("result", ""))
    if not (m and res):
        return None
    big = int(m.group(1))
    steps = [f"for x leaving remainder {a} when divided by {mi}: M_i = {big} / {mi} = {Mi}; its inverse modulo "
             f"{mi} is {inv}, because {Mi} times {inv} leaves remainder 1; the term is {a} times {Mi} times {inv} "
             f"= {term}, which leaves remainder {a} for {mi} and 0 for the other moduli"
             for a, mi, Mi, inv, term in rows]
    total, x = int(res.group(1)), int(res.group(3))
    return {
        "why": "sometimes we only know the remainders of a number, and the Chinese Remainder Theorem rebuilds the "
               "number from them; RSA uses it to decrypt about 4 times faster by working with p and q separately",
        "terms": [MOD_TERM, "x ≡ a (mod m) means: x leaves remainder a when divided by m",
                  f"when the moduli share no common factor there is exactly one answer below M = {big}, their "
                  f"product"],
        "formula": "x = the sum of a_i times M_i times the inverse of M_i modulo m_i, then the remainder modulo M; "
                   "M_i is M divided by m_i",
        "read": "each row is one remainder condition: a_i and m_i, then M_i, its inverse, and the row's term",
        "steps": steps,
        "because": f"add the terms: {total}; modulo {big} that is {x}; each term gives its own remainder and 0 "
                   f"for the others, so {x} has every remainder at once: "
                   + ", ".join(f"{x} mod {r[1]} = {x % int(r[1])}" for r in rows),
        "must": [r"remainder", r"modul|divided"],
    }


def _gf2n_inverse(visual):
    rows = _rows(visual)
    steps = [f"the remainder r2 is now 0, so we stop: r1 = {r1}, and t1 = {t1} is the inverse"
             if r2.strip() == "0" else
             f"divide {r1} by {r2}: the quotient is {q} and the remainder is {r}; then t = {t1} minus {q} times "
             f"{t2} = {t}, where minus is the same as plus, an XOR" for q, r1, r2, r, t1, t2, t in rows]
    m = re.search(r"m\(x\) = ([^.]+)\.", visual.get("note", ""))
    width = _poly_bits(m.group(1)).bit_length() - 1 if m else 8
    return {
        "why": "AES builds its S-box, the step that makes the cipher non-linear, from inverses in GF(2^8); we need "
               "a way to find the element that multiplies to 1",
        "terms": gf_terms(width) + ["the INVERSE of a(x) is the element b(x) with a(x) times b(x) = 1 modulo m(x)"],
        "formula": "the extended Euclidean algorithm with polynomials: divide r1 by r2, t = t1 minus q times t2, "
                   "then shift r1, r2, t1, t2 one place; when the remainder reaches 1, t is the inverse",
        "read": "r1 starts as m(x) and r2 as the element; t1 = 0 and t2 = 1; each row is one polynomial division",
        "steps": steps,
        "because": f"the division chain ends at remainder 1, and t keeps the rule a(x) times t ≡ r, so the last t "
                   f"is the inverse: {visual.get('result', '')}",
        "must": [r"galois|finite field", r"irreducible", r"inverse"],
    }


def _dijkstra_table(visual):
    rows = _rows(visual)
    cols = (visual.get("details") or {}).get("columns") or []
    names = [re.match(r"D\((\w+)\)", c).group(1) for c in cols[2:] if re.match(r"D\((\w+)\)", c)]
    src = rows[0][1]
    steps, prev = [], {}
    for k, row in enumerate(rows):
        now = {nm: _cell(c) for nm, c in zip(names, row[2:])}
        if k == 0:
            known = [f"{nm} costs {_num(c)}" for nm, (c, _) in now.items() if c is not None]
            far = [nm for nm, (c, _) in now.items() if c is None]
            steps.append(f"we start at {src}: only its direct links are known, " + ", ".join(known)
                         + (f"; {', '.join(far)} cannot be reached yet, so their cost is infinity" if far else ""))
        else:
            new = row[1][-1]
            changes = []
            for nm, (c, via) in now.items():
                old = prev.get(nm, (None, ""))[0]
                if c is not None and (old is None or c < old):
                    changes.append(f"{nm} becomes {_num(c)} through {via}" + ("" if old is None else
                                                                             f", cheaper than {_num(old)}"))
            steps.append(f"the cheapest router that is not final yet is {new}, so its cost is now final and it "
                         f"joins N'; we check the links out of {new}: "
                         + ("; ".join(changes) if changes else "nothing gets cheaper"))
        prev.update({nm: v for nm, v in now.items() if v[0] is not None})
    return {
        "why": "a router must send each packet along the cheapest path; Dijkstra's algorithm finds the cheapest "
               "path from one router to every other one, and link-state routing like OSPF runs it",
        "terms": [f"the source is {src}, where we start", "the COST of a link is a number such as delay; the cost "
                  "of a path is the sum of its links", "D(v) is the cheapest cost found so far to reach v, and "
                  "p(v) is the router just before v on that path", "N' is the set of routers whose cheapest cost "
                  "is final", "infinity means no path is known yet"],
        "formula": "at every step, add to N' the router with the smallest D that is not final yet; then for each "
                   "of its neighbours v: D(v) = the smaller of D(v) and D(that router) plus the link cost",
        "read": "each row is one step; N' grows by one router; an empty cell means that router is already final",
        "steps": steps,
        "because": "a router is made final only when nothing cheaper is left, and costs never go down along a "
                   "path, so no later route can beat it; " + visual.get("result", ""),
        "must": [r"cheapest|least|shortest|lowest", r"final|n'|n prime|visited"],
    }


def _distance_vector(visual):
    rows = _rows(visual)
    cols = (visual.get("details") or {}).get("columns") or []
    heads = [re.match(r"D_(\w+): to (.+)", c) for c in cols[1:]]
    steps, prev = [], None
    for row in rows:
        vec = [c.split() for c in row[1:]]
        if prev is None:
            steps.append("at first each router only knows its own direct links: "
                         + "; ".join(f"{h.group(1)} has {' '.join(v)}" for h, v in zip(heads, vec) if h))
        else:
            changes = []
            for h, old, new in zip(heads, prev, vec):
                if not h:
                    continue
                dest = h.group(2).split()
                changes += [f"{h.group(1)} to {d} drops from {o} to {n}" for d, o, n in zip(dest, old, new) if o != n]
            steps.append("every router hears its neighbours' vectors and keeps the cheapest way through them: "
                         + ("; ".join(changes) if changes else "nothing changes"))
        prev = vec
    return {
        "why": "routers can't see the whole network, but each one can ask its neighbours; distance-vector routing "
               "like RIP lets every router learn the cheapest cost to every destination that way",
        "terms": ["a DISTANCE VECTOR is a router's list of its best known cost to every destination",
                  "c(x,v) is the cost of the direct link from x to its neighbour v"],
        "formula": "Bellman-Ford: D_x(y) = the minimum, over every neighbour v, of c(x,v) plus D_v(y): go to a "
                   "neighbour, then take that neighbour's best way",
        "read": "each row is one round of exchanging vectors; each cell lists one router's costs to every "
                "destination, in the order shown in the column title",
        "steps": steps,
        "because": "when a round changes nothing, no router can find a cheaper way through any neighbour, so the "
                   "costs are the true least costs; " + visual.get("result", ""),
        "must": [r"neighbo", r"minimum|smallest|cheapest|bellman"],
    }


def _internet_checksum(visual):
    rows = _rows(visual)
    steps = []
    for k, (word, add, total, note) in enumerate(rows):
        if k == 0:
            steps.append(f"the first 16-bit word, {add}, is where the sum starts")
        elif not word:
            steps.append(f"last, flip every bit of the sum: 0 becomes 1 and 1 becomes 0, which gives the checksum, {total}")
        else:
            steps.append(f"add word {word}, {add}, in binary: the sum becomes {total}"
                         + (", and the carry that came out of the top bit was added back at the bottom"
                            if note else ""))
    return {
        "why": "bits can flip on the way because of noise; the receiver needs a cheap way to notice that the data "
               "it got is not what was sent, so UDP and IP add a checksum",
        "terms": ["the data is cut into 16-bit WORDS, numbers of 16 bits",
                  "ones' complement addition: add in binary, and a carry out of the top bit is wrapped around and "
                  "added at the bottom", "the COMPLEMENT of a number flips every bit: 0 becomes 1 and 1 becomes 0"],
        "formula": "checksum = the complement of the ones' complement sum of all the words",
        "read": "each row adds one more word; 'sum so far' is the running total",
        "steps": steps,
        "because": "the receiver adds all the words and the checksum: when nothing changed the answer is all "
                   "1s, sixteen 1 bits; any other answer means an error was detected; " + visual.get("result", ""),
        "must": [r"complement|flip", r"carry|wrap"],
    }


def _ip_fragmentation(visual):
    rows = _rows(visual)
    steps = []
    for frag, length, ident, flag, offset, data in rows:
        rng = re.search(r"bytes (\d+)-(\d+)", data)
        start = rng.group(1) if rng else "?"
        steps.append(f"fragment {frag} is {length} bytes: a 20-byte header plus {data.split()[0]} bytes of data, "
                     f"bytes {start} to {rng.group(2) if rng else '?'}; its offset is {start} divided by 8 = "
                     f"{offset}; the flag is {flag}, which means "
                     + ("more fragments follow" if flag == "1" else "this is the last fragment"))
    return {
        "why": "every link has a largest packet it can carry; when a datagram is bigger, the router must cut it "
               "into fragments, and the receiver must be able to put the pieces back in the right order",
        "terms": ["a DATAGRAM is an IP packet: a header and data", "the MTU, maximum transmission unit, is the "
                  "largest packet a link can carry", "the IP header here is 20 bytes", "the ID is the same in all "
                  "fragments of one datagram, so they can be matched", "the fragflag, 'more fragments', is 1 when "
                  "more fragments follow and 0 on the last one", "the OFFSET says where this fragment's data "
                  "starts, counted in units of 8 bytes, which keeps the field short"],
        "formula": "data per fragment = MTU minus the header, rounded down to a multiple of 8; offset = the first "
                   "data byte divided by 8",
        "read": "each row is one fragment, in order",
        "steps": steps,
        "because": "with the ID the receiver knows which fragments belong together, with the offsets where each "
                   "piece goes, and the flag 0 tells it which one is last; " + visual.get("result", ""),
        "must": [r"\bmtu\b|largest|maximum", r"offset", r"\b8\b|eight"],
    }


def _tcp_rtt(visual):
    rows = _rows(visual)
    note = visual.get("note", "")
    beta = re.search(r"DevRTT = \(1-([\d.]+)\)", note)
    alpha = re.search(r"Est = \(1-([\d.]+)\)", note)
    a, b = (alpha.group(1) if alpha else "0.125"), (beta.group(1) if beta else "0.25")
    steps = [f"sample {i} measures {s} ms: DevRTT becomes {d}, EstimatedRTT moves to {e}, so the timeout is {e} "
             f"plus 4 times {d} = {t} ms" for i, s, d, e, t in rows]
    return {
        "why": "TCP resends a segment when its ACK does not come back in time; wait too little and it resends for "
               "nothing, wait too long and a lost segment stalls everything, so the timeout must follow the "
               "real delays",
        "terms": ["RTT, round-trip time: how long a segment takes to reach the other side plus its ACK to come "
                  "back", "SampleRTT is one measured RTT", "EstimatedRTT is a smoothed average, so one slow "
                  "sample doesn't throw it off", "DevRTT is how much the samples usually vary",
                  "TimeoutInterval is how long TCP waits for an ACK before sending again"],
        "formula": f"EstimatedRTT = (1 minus alpha) times EstimatedRTT plus alpha times SampleRTT, with alpha = {a}; "
                   f"DevRTT = (1 minus beta) times DevRTT plus beta times the gap between SampleRTT and "
                   f"EstimatedRTT, with beta = {b}; TimeoutInterval = EstimatedRTT plus 4 times DevRTT",
        "read": "each row is one new sample and the values after it",
        "steps": steps,
        "because": "the 4 times DevRTT is a safety margin: when delays jump around, the timeout grows, and when "
                   "they are steady it stays close to the average; " + visual.get("result", ""),
        "must": [r"estimat", r"timeout"],
    }


# ---------------------------------------------------------------- lessons that keep their steps

STATIC = {
    "cia_triad": dict(why="every security measure protects one of three things: who can read data, whether it can "
                          "be changed, and whether it is there when needed",
                      terms=["CONFIDENTIALITY: only authorised people can read the data",
                             "INTEGRITY: data cannot be changed without it being noticed",
                             "AVAILABILITY: the system and its data work when they are needed"],
                      read="three boxes, one per objective, each with an example",
                      because="a breach of any one of the three is a security failure, so all three are needed",
                      must=[r"confidential", r"integrit", r"availab"]),
    "security_attacks": dict(why="attacks differ in what the attacker does to the message, and so in how we defend",
                             terms=["a PASSIVE attack only reads or analyses traffic: eavesdropping or traffic "
                                    "analysis; the message is not changed",
                                    "an ACTIVE attack changes the data stream: it modifies, replays, fakes or "
                                    "blocks messages"],
                             read="left: Eve reads Alice's message to Bob; right: Eve changes it on the way",
                             because="passive attacks are hard to detect, so we prevent them with encryption; "
                                     "active attacks are hard to prevent, so we detect them and recover",
                             must=[r"passive", r"active"]),
    "feistel": dict(why="a block cipher must be easy to reverse for the key owner and hard for everyone else; the "
                        "Feistel structure makes any round function F reversible",
                    terms=["the block is split into a LEFT half L and a RIGHT half R",
                           "F is the ROUND FUNCTION: it mixes R with the round's SUBKEY K",
                           "XOR, exclusive or, gives 1 when two bits differ and 0 when they are equal"],
                    formula="L(i+1) = R(i), and R(i+1) = L(i) XOR F(R(i), K(i))",
                    read="top: the two halves; F on the right; the XOR on the left; bottom: the swapped halves",
                    because="XOR undoes itself, so decryption runs the same rounds with the subkeys in reverse "
                            "order, even when F itself cannot be undone",
                    must=[r"\bxor\b|exclusive", r"swap|half"]),
    "stream_cipher": dict(why="a stream cipher encrypts data bit by bit or byte by byte, fast enough for live "
                              "voice and video",
                          terms=["the KEYSTREAM is a long run of pseudorandom bits made from the secret key",
                                 "XOR, exclusive or, gives 1 when two bits differ and 0 when they are equal"],
                          formula="ciphertext bit = plaintext bit XOR keystream bit",
                          read="key into the generator, the keystream under the plaintext, the ciphertext below",
                          because="XOR with the same keystream gives the plaintext back, so the receiver who "
                                  "has the key decrypts the same way; a keystream must never be reused",
                          must=[r"keystream|key stream", r"\bxor\b|exclusive"]),
    "caesar": dict(why="the oldest known cipher: Julius Caesar hid his messages from anyone who caught the "
                       "messenger", terms=["the PLAINTEXT is the readable message, the CIPHERTEXT the hidden one",
                                           "letters are numbered a = 0 up to z = 25", MOD_TERM],
                   formula="each letter number p becomes (p + k) mod 26, where k is the key, the shift",
                   read="the top row is the plaintext, the bottom row the ciphertext; each step shifts one letter",
                   because="shifting back by k undoes it, but there are only 25 keys, so trying them all breaks it",
                   must=[r"shift", r"\bkey\b"]),
    "vigenere": dict(why="Caesar is broken by trying 25 keys; Vigenère uses a different shift for each letter, "
                         "taken from a keyword", terms=["letters are numbered a = 0 up to z = 25",
                                                        "the KEY is a word repeated under the message", MOD_TERM],
                     formula="ciphertext letter = (plaintext letter + key letter) mod 26",
                     read="each column pairs one plaintext letter with the key letter under it",
                     because="the same plaintext letter is hidden differently each time, which defeats simple "
                             "letter counting", must=[r"\bkey", r"mod|wrap"]),
    "playfair": dict(why="encrypting pairs of letters instead of single letters hides letter frequencies better",
                     terms=["the 5 by 5 grid holds the keyword first, then the rest of the alphabet, with i and j "
                            "sharing a cell", "the message is cut into pairs of letters, with x between double "
                            "letters"],
                     formula="same row: take the letters to the right; same column: the letters below; otherwise "
                             "the two other corners of their rectangle",
                     read="the grid is on screen; each step shows one pair and where its letters are",
                     because="every pair has exactly one rule, and reversing it (left, up) decrypts",
                     must=[r"grid|square", r"pair"]),
    "rail_fence": dict(why="a transposition cipher: it keeps the letters but changes their order",
                       terms=["the RAILS are the rows the letters are written on, in a zigzag"],
                       formula="write the message down and up across the rails, then read each rail left to right",
                       read="each step places one letter on its rail", because="knowing the number of rails, the "
                       "zigzag can be drawn again and the letters put back", must=[r"rail", r"zig.?zag"]),
    "row_transposition": dict(why="a transposition cipher: the letters stay the same but their order is scrambled "
                                  "by a key", terms=["the message is written in rows under the key's columns",
                                                     "the KEY gives the order in which the columns are read"],
                              formula="write row by row, read column by column in the key's order",
                              read="the numbers on top are the key; each step reads one column",
                              because="the receiver writes the columns back in the key's order and reads the rows",
                              must=[r"column", r"\bkey\b"]),
    "vernam": dict(why="the one-time pad is the only cipher proven unbreakable, when its key is truly random, as "
                       "long as the message and never reused", terms=["data and key are written as bits",
                                                                      "XOR gives 1 when the bits differ, else 0"],
                   formula="ciphertext bit = data bit XOR key bit", read="each step XORs one pair of bits",
                   because="XOR with the same key bit again gives back the data bit, so the same key decrypts",
                   must=[r"\bxor\b|exclusive", r"\bkey\b"]),
    "crc": dict(why="CRC detects bits flipped on a link; Ethernet and Wi-Fi put one on every frame",
                terms=["D is the data bits, G the generator, agreed by sender and receiver", "the division is "
                       "modulo 2: subtracting is XOR, with no carries or borrows", "R is the remainder; it has one "
                       "bit fewer than G"],
                formula="append r zeros to D, divide by G with XOR, and the remainder R is sent after the data",
                read="each step writes G under the first 1 that is left and XORs",
                because="data plus R divides by G exactly; if bits flip on the way, the receiver's remainder is "
                        "not zero and the error is detected", must=[r"\bxor\b|exclusive", r"remainder", r"generator"]),
    "encapsulation": dict(why="each layer of the network does one job and adds the information it needs, without "
                              "knowing the other layers", terms=["M is the message from the application",
                              "each layer adds a HEADER, information for the same layer on the other side"],
                          formula="going down, each layer wraps what it got inside its own header; going up, each "
                                  "layer removes its header",
                          read="the message moves down the stack on the sender and up on the receiver",
                          because="each layer reads only its own header, so layers can change without the others "
                                  "noticing", must=[r"header", r"layer"]),
    "end_to_end_delay": dict(why="to know how long a packet takes, we add up what each link costs it",
                             terms=["L is the packet size in bits and R the link rate in bits per second",
                                    "transmission delay L/R is the time to push all bits onto the link",
                                    "propagation delay is the time one bit takes to travel the link",
                                    "store-and-forward: a router waits for the whole packet before sending it on"],
                             formula="each link adds L/R plus its propagation delay",
                             read="time goes down; each slanted band is the packet crossing one link",
                             because="the router can only start after the last bit arrived, so the delays add up",
                             must=[r"transmission", r"propagation"]),
    "stop_and_wait": dict(why="a sender that waits for each ACK wastes the link; this shows how much, and how "
                              "pipelining fixes it", terms=["L/R is the time to send one packet", "RTT is the "
                              "round-trip time", "UTILIZATION U is the fraction of time the link is busy sending"],
                          formula="U = (N times L/R) divided by (RTT plus L/R), N = packets sent per round trip",
                          read="the sender and receiver timelines, time going down",
                          because="the sender is busy only while sending, so more packets per RTT means a busier "
                                  "link", must=[r"utili[sz]", r"\brtt\b|round.trip"]),
    "go_back_n": dict(why="a reliable protocol must recover lost packets without waiting for every ACK",
                      terms=["the WINDOW is how many packets may be sent and not yet acknowledged", "an ACK n is "
                             "CUMULATIVE: it confirms every packet up to n", "the receiver keeps only packets in "
                             "order and throws out the others"],
                      formula="on a timeout the sender resends the lost packet and EVERY packet after it",
                      read="sender on the left, receiver on the right, time going down; arrows are packets and ACKs",
                      because="the receiver accepts only the next packet in order, so everything after a loss "
                              "must come again", must=[r"window", r"cumulative|resend|retransmi"]),
    "selective_repeat": dict(why="Go-Back-N resends packets that already arrived; Selective Repeat resends only "
                                 "the lost one", terms=["the WINDOW is how many packets may be in flight",
                                                        "each packet has its own ACK and its own timer",
                                                        "the receiver BUFFERS packets that arrive out of order"],
                             formula="on a timeout only that packet is resent",
                             read="sender on the left, receiver on the right, time going down",
                             because="buffered packets are delivered in order as soon as the gap is filled",
                             must=[r"window", r"buffer"]),
    "tcp_congestion": dict(why="if every sender sent as fast as it could, routers would overflow and drop packets; "
                               "TCP slows itself down when the network is congested",
                           terms=["cwnd, the congestion window, is how many segments TCP may send per round trip",
                                  "ssthresh is the threshold where fast growth stops", "slow start doubles cwnd "
                                  "every round; congestion avoidance adds 1", "a loss is noticed by a timeout or by "
                                  "3 duplicate ACKs"],
                           formula="below ssthresh double, above add 1; on 3 duplicate ACKs halve (Reno), on a "
                                   "timeout go back to 1",
                           read="rounds across, cwnd up; each point is one round",
                           because="growing gently and backing off on loss shares the link fairly",
                           must=[r"cwnd|congestion window", r"ssthresh|threshold"]),
    "aloha": dict(why="when many devices share one channel without coordination, their frames collide",
                  terms=["N is the number of nodes and p the chance a node sends in a slot", "EFFICIENCY is the "
                         "fraction of time with exactly one sender, a success"],
                  formula="slotted ALOHA: N p (1 minus p)^(N minus 1); pure ALOHA is lower",
                  read="the curve is the efficiency against p", because="a frame succeeds only when nobody else "
                  "sends at the same time", must=[r"collision|collide", r"efficien"]),
    "packet_vs_circuit": dict(why="circuit switching reserves a fixed share for each user; packet switching shares "
                                  "the link, betting that not everyone is active at once",
                              terms=["p is the chance a user is active", "the bars are the binomial chances that "
                                     "exactly k users are active"],
                              formula="P(k active) = C(N, k) p^k (1 minus p)^(N minus k)",
                              read="each bar is one number of active users; red bars overload the link",
                              because="the red bars are tiny, so packet switching serves many more users safely",
                              must=[r"circuit", r"active"]),
    "access_delay": dict(why="a busy access link adds a queueing delay that grows sharply as it fills; a local "
                             "cache takes requests off the link", terms=["D = L/R is the time to send one object on "
                             "the access link", "beta is the request rate, so D beta is the traffic intensity",
                             "the miss rate is the share of requests the cache cannot answer"],
                         formula="access delay = D / (1 minus D beta), plus the Internet delay",
                         read="each bar is one total delay: no cache, a cache miss, and the average with the cache",
                         because="the cache lowers the traffic on the link, so even a miss waits far less",
                         must=[r"cache", r"access"]),
    "file_distribution": dict(why="sending one file to many peers: a server alone gets slower with every peer, but "
                                  "peers that upload share the work", terms=["F is the file size", "us is the "
                                  "server's upload rate, u each peer's", "dmin is the slowest peer's download rate"],
                              formula="client-server: max(N F/us, F/dmin); P2P: max(F/us, F/dmin, N F/(us + N u))",
                              read="each curve is the minimum time to give every peer the file, against N",
                              because="every new peer brings its own upload capacity, so the P2P curve levels off",
                              must=[r"peer", r"client.server|server"]),
    "http_response_time": dict(why="loading a page with many objects can be slow; persistent connections and "
                                   "pipelining save round trips", terms=["RTT is a round trip", "a TCP connection "
                                   "costs 1 RTT to open, and each request-response another RTT", "PERSISTENT means "
                                   "the same connection is reused"],
                               formula="time = connections times RTT plus requests times RTT plus sending time",
                               read="each bar is one way of fetching the page", because="every saved RTT shortens "
                               "the bar", must=[r"\brtt\b|round.trip", r"persistent"]),
    "forwarding_routing": dict(why="the network layer has two jobs: move each datagram through one router, and plan "
                                   "the whole path through the network",
                               terms=["FORWARDING moves a datagram from a router's input link to the right output "
                                      "link, by looking up its destination in the FORWARDING TABLE",
                                      "ROUTING finds the whole path from the source host to the destination host, "
                                      "with routing algorithms", "the DATA PLANE is forwarding, in each router; the "
                                      "CONTROL PLANE is routing, across the network"],
                               read="the left side is one router forwarding; the right side is the whole network "
                                    "and the path routing chose",
                               because="forwarding is done in hardware in nanoseconds, routing in software in seconds; "
                                       "routing fills the forwarding tables",
                               must=[r"forward", r"rout", r"table"]),
    "hol_blocking": dict(why="when datagrams arrive faster than the switching fabric can move them, they wait in queues, "
                             "and a full queue loses datagrams",
                         terms=["a QUEUE is a waiting line of datagrams in the port's memory (its BUFFER)",
                                "HEAD-OF-THE-LINE (HOL) BLOCKING: the datagram at the front of a queue waits, so the "
                                "ones behind it wait too, even when their output port is free",
                                "BUFFER MANAGEMENT decides which datagram to drop when the buffer is full"],
                         read="the number in each queued datagram is the output port it wants; the front of each "
                              "input queue is the slot nearest the switching fabric",
                         because="the fabric can send only one datagram at a time to the same output port",
                         must=[r"\bqueue", r"head.of.(?:the.)?line|\bhol\b|block", r"drop|lost|loss|full"]),
    "switching_fabrics": dict(why="the switching fabric moves each datagram from its input port to its output port; "
                                  "how fast it does so limits how fast the whole router is",
                              terms=["SWITCHING VIA MEMORY: the datagram is copied into memory, then out again, "
                                     "crossing the bus twice (the first routers worked like a computer)",
                                     "SWITCHING VIA A BUS: one shared bus carries the datagram straight to its "
                                     "output port, but only one datagram at a time (bus contention)",
                                     "a CROSSBAR (interconnection network) has a line from each input to each "
                                     "output, so datagrams to different outputs cross at the same time"],
                              read="three panels, left to right: memory, bus, crossbar; the coloured lines are "
                                   "the datagrams' paths",
                              because="memory and a bus are shared, one datagram at a time; a crossbar is not",
                              must=[r"memory", r"\bbus\b", r"crossbar|interconnection"]),
    "packet_scheduling": dict(why="when packets wait at an output port, the scheduler decides which one is sent "
                                  "next on the link, and buffer management decides which one is dropped when the "
                                  "buffer is full",
                              terms=["FIFO (first in, first out): packets leave in the order they arrived",
                                     "PRIORITY scheduling: a higher priority class always goes first",
                                     "ROUND ROBIN: the scheduler takes one packet from each class in turn",
                                     "WEIGHTED FAIR QUEUEING (WFQ): round robin where each class gets its "
                                     "weight's share of the link",
                                     "TAIL DROP: a packet that arrives at a full buffer is dropped"],
                              read="the same 5 waiting packets (class A and class B in two colours) in "
                                   "each row; the right side is the order they leave",
                              because="each policy only changes the order: the same packets leave, in a "
                                      "different order",
                              must=[r"\bfifo\b|first in", r"priorit", r"round.robin", r"weighted fair|\bwfq\b"]),
    "ipv6_tunneling": dict(why="not every router speaks IPv6, so IPv6 datagrams must cross parts of the Internet "
                               "that only speak IPv4",
                           terms=["a TUNNEL carries a datagram of one protocol inside a datagram of another",
                                  "B puts the whole IPv6 datagram in the DATA of an IPv4 datagram, with an IPv4 "
                                  "header in front (from B to E)", "the IPv4 routers C and D never look inside"],
                           read="IPv6 routers are at both ends, IPv4 routers in the middle box; the datagrams under "
                                "the links show what travels on each part",
                           because="E takes the IPv6 datagram out again, so F gets it unchanged",
                           must=[r"tunnel", r"inside|wrap|encapsulat|carr", r"ipv4"]),
    "nat": dict(why="there are not enough IPv4 addresses for every device, so a home network shares one public address",
                terms=["a PRIVATE address (10.x.x.x, 192.168.x.x) is used only inside the home network",
                       "the NAT router has ONE public address for the whole home network",
                       "the NAT TRANSLATION TABLE pairs the public address and a new port with the private "
                       "address and port"],
                read="the home network is on the left, the NAT router in the middle, the server on the right; "
                     "S is the source and D the destination of each datagram",
                because="the port number in a reply tells the router which home host it belongs to",
                must=[r"public", r"private|home", r"table|port"]),
    "flow_table": dict(why="instead of only forwarding by destination, a box can match ANY header fields and act on "
                           "them: forward, drop, or change them",
                       terms=["a FLOW TABLE holds rules", "each rule is a MATCH on header fields (of the link, "
                              "network or transport layer) and an ACTION (forward to a port, drop, modify)",
                              "SDN (software-defined networking): a remote CONTROLLER computes the rules and "
                              "installs them in the switches"],
                       read="each row is one rule: what it matches, what it does, and which device it makes the "
                            "box act like",
                       because="the same match-plus-action idea covers routers, firewalls and switches",
                       must=[r"match", r"action|forward|drop"]),
    "router_architecture": dict(why="a router must move millions of datagrams a second from the link they "
                                    "arrive on to the link that leads toward their destination",
                                terms=["a PORT is where one link plugs into the router: an input port takes "
                                       "datagrams in, an output port sends them out",
                                       "the FORWARDING TABLE says, for each destination, which output port to use",
                                       "the SWITCHING FABRIC connects every input port to every output port",
                                       "a QUEUE is a waiting line of datagrams, kept in the port's memory"],
                                read="datagrams go left to right: input ports, then the switching fabric, then "
                                     "output ports; the routing processor above fills the forwarding tables",
                                because="forwarding is done in hardware at each port, so it takes nanoseconds, "
                                        "while routing is computed in software and only changes the table",
                                must=[r"input port", r"switching fabric|fabric", r"output port", r"queue"]),
    "ip_address": dict(why="an IP address says both which network a host is on and which host it is",
                       terms=["an IP address is 32 bits, written as 4 numbers from 0 to 255", "the /n after it is "
                              "the PREFIX length: the first n bits name the subnet", "the mask has n ones"],
                       formula="network = address AND mask; the rest of the bits number the hosts",
                       read="the network bits, the host bits, the mask, then the network address, the broadcast "
                            "address and the usable host range, each lit in turn",
                       because="routers only look at the network part, which keeps their tables small",
                       must=[r"prefix|mask", r"\bbits?\b"]),
    "longest_prefix_match": dict(why="a router has many table entries that can match one address; it must pick "
                                     "the most specific one", terms=["a PREFIX like 200.23.16.0/21 means 'every "
                                     "address whose first 21 bits are these'", "an address MATCHES an entry when "
                                     "its first bits are the same"],
                                 formula="among all entries that match, use the one with the longest prefix",
                                 read="each row is one table entry; the matches column shows yes or no",
                                 because="a longer prefix describes a smaller, more exact group of addresses",
                                 must=[r"prefix", r"match"]),
    "switch_learning": dict(why="a switch must send each frame only where its receiver is, without being told",
                            terms=["the switch TABLE maps a MAC address to an interface", "FLOODING means sending a "
                                   "frame out of every interface except the one it came in on"],
                            formula="learn the sender's interface; forward to the known interface, or flood",
                            read="each step is one frame and what the switch learns",
                            because="every frame teaches where its sender is, so the table fills by itself",
                            must=[r"learn", r"flood|table"]),
}

def _and(items):
    items = [str(i) for i in items]
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _window_example(visual, protocol):
    """Go-Back-N or Selective Repeat with this example's own numbers: the setup said
    before the steps, and what the result means."""
    m = re.search(r"window (\d+), (\d+) packets, lost \[([\d, ]*)\]: (\d+) sends, (\d+) retransmissions",
                  str(visual.get("result", "")))
    if not m:
        return None
    window, total, sends, retrans = int(m.group(1)), int(m.group(2)), int(m.group(4)), int(m.group(5))
    lost = [int(x) for x in re.findall(r"\d+", m.group(3))]
    texts = [str(t) for t in visual.get("step_texts") or []]
    resent = []
    for t in texts:
        for k in re.findall(r"the sender sends packet (\d+) again", t):
            resent.append(int(k))
    setup = (f"in this example the window is N = {window}: the sender may have {window} packets on the way before "
             f"an ACK comes back; we send packets 0 to {total - 1}, and packet{'s' if len(lost) > 1 else ''} "
             f"{_and(lost) if lost else 'none'} {'are' if len(lost) > 1 else 'is'} lost the first time")
    timer = ("a TIMER runs for the oldest packet not yet acknowledged; when it runs out, the sender decides that "
             "packet was lost" if protocol == "gbn" else
             "each packet has its own TIMER; when it runs out, the sender decides that packet was lost")
    base = dict(STATIC["go_back_n" if protocol == "gbn" else "selective_repeat"])
    base["terms"] = [setup, *base["terms"], timer]
    if protocol == "gbn":
        base["because"] = (f"{sends} sends for {total} packets, so {retrans} were sent again "
                           f"({_and(resent) if resent else 'none'}): the receiver threw away every packet that came "
                           f"after the gap, because it accepts only the next packet in order, so the sender had to go "
                           f"back and send all of them again")
    else:
        base["because"] = (f"{sends} sends for {total} packets, so only {retrans} "
                           f"{'was' if retrans == 1 else 'were'} sent again ({_and(resent) if resent else 'none'}): "
                           f"the receiver kept the packets after the gap in its buffer and delivered them in order as "
                           f"soon as the missing one arrived")
    base["must"] = [*base["must"], rf"\b0 to {total - 1}\b|\b{total} packets\b",
                    *(rf"\b{k}\b[^.]{{0,60}}\blost\b|\blost\b[^.]{{0,60}}\b{k}\b" for k in lost[:1])]
    base["must_names"] = ["the window", "cumulative ACKs and resending" if protocol == "gbn" else "the buffer",
                          f"the example's packets (0 to {total - 1})", *(f"which packet is lost ({k})" for k in lost[:1])]
    base["steps"] = texts
    return base


def _go_back_n(visual):
    return _window_example(visual, "gbn")


def _selective_repeat(visual):
    return _window_example(visual, "sr")


# What each header field is FOR, in words a beginner understands: (name pattern, meaning,
# what the narration must say about it, as a pattern, or None). Checked in this order.
def _fields(protocol):
    length = {"udp": "the number of bytes in the whole UDP segment, the 8-byte header plus the data, so the "
                     "receiver knows where the segment ends",
              "ip": "the number of bytes in the whole IP datagram, header plus data",
              "ipv6": "the number of bytes of data after the 40-byte header",
              "tcp": "the number of bytes in the segment"}[protocol]
    return [
        (r"source.*port|src.*port", "the port number of the SENDING process, so the answer can find its way back "
                                    "to the right program", r"process|program|application|socket|send"),
        (r"dest.*port|dst.*port", "the port number of the RECEIVING process: the receiving host uses it to hand the "
                                  "data to the right socket, the right program (this is demultiplexing)",
         r"process|program|application|socket|demultiplex"),
        (r"seq", "the number of the FIRST BYTE of data in this segment: TCP counts bytes, not packets",
         r"\bbytes?\b"),
        (r"ack", "the number of the NEXT byte the receiver expects: it says every byte before it has arrived "
                 "(cumulative)", r"next byte|expect"),
        (r"head(?:er)?.*len|hdr.*len|hlen|\bihl\b|data offset", "the length of the HEADER ONLY, counted in "
                                                             "32-bit words (4 bytes each), not bytes: 5 means 20 "
                                                             "bytes; it changes when there are options",
         r"32.bit|4.byte|\bwords?\b"),
        (r"flow.?label", "a number that marks datagrams of the same flow (for example one video call), so routers "
                         "can treat them alike", None),
        (r"priority|traffic.?class", "which datagrams of a flow matter most", None),
        (r"next.?header", "which protocol gets the data (TCP or UDP), like the upper-layer protocol field of IPv4",
         r"\btcp\b|\budp\b|protocol"),
        (r"hop.?limit", "decreased by 1 at every router; at 0 the datagram is thrown away, like the time to live "
                        "of IPv4", r"router|loop|hop"),
        (r"len", length, r"\bbytes?\b|size|how long"),
        (r"receive.*window|rcv.*w|window", "how many more bytes the receiver has room for: the sender never sends "
                                           "more than that (flow control)", r"room|buffer|flow control"),
        (r"check", "used to detect bits that were flipped on the way: the sender puts the ones' complement of the "
                   "sum of the 16-bit words here, the receiver adds everything up and expects all 1s",
         r"error|flip|corrupt|damag|wrong"),
        (r"ttl|time.*live", "decreased by 1 at every router; at 0 the datagram is thrown away, so it cannot loop "
                            "forever", r"router|loop|hop"),
        (r"upper|protocol", "which transport protocol gets the data: 6 means TCP, 17 means UDP",
         r"\btcp\b|\budp\b|transport"),
        (r"ident|\bid\b", "the same number in every fragment of one datagram, so they can be put back together",
         r"fragment"),
        (r"offset", "where this fragment's data belongs in the original datagram, counted in units of 8 bytes",
         r"fragment|position|where"),
        (r"flag", "single bits that switch something on or off: SYN opens a connection, FIN closes it, ACK says "
                  "the acknowledgment number is valid" if protocol == "tcp" else
                  "bits for fragmentation: one of them says whether more fragments of this datagram follow", None),
        (r"urg", "where urgent data ends (rarely used)", None),
        (r"option", "extra settings, only when they are needed; they make the header longer", None),
        (r"version", "which version of IP this is: 4 or 6", None),
        (r"type.*serv|tos|dscp", "the kind of data, so routers can treat it differently", None),
        (r"source.*(?:ip|addr)|src.*addr", "the IP address of the sending host", None),
        (r"dest.*(?:ip|addr)|dst.*addr", "the IP address of the receiving host: routers use it to forward the "
                                         "datagram", r"router|forward|deliver"),
        (r"data|payload", "the message from the layer above, carried inside", None),
    ]


def _header_protocol(names):
    names = " ".join(str(n).lower() for n in names)
    if re.search(r"flow.?label|hop.?limit|next.?header", names):
        return "ipv6"
    return "tcp" if re.search(r"seq|ack", names) else "ip" if re.search(r"ttl|time.*live|upper|version",
                                                                        names) else "udp"


def _field_name(name):
    """A field's name without its note in brackets ("Data (variable length)": data)."""
    return re.sub(r"\s*\(.*?\)", "", str(name)).strip().lower()


def field_meaning(name, fields=()):
    """What a header field is for, from the course's own table ("" when unknown).
    fields: all the header's fields (they tell TCP, UDP and IP apart)."""
    names = [str(f).rpartition(":")[0] or str(f) for f in fields] or [name]
    low = _field_name(name)
    for pattern, meaning, _ in _fields(_header_protocol(names)):
        if re.search(pattern, low):
            return meaning
    return ""


def header_lesson(fields):
    """The lesson of a header scene ("Source port:16", ...): what each field is for, and how
    to read the drawing (rows of 32 bits, as diagram_tools.header_picture packs them)."""
    parsed = []
    for f in fields or []:
        name, _, bits = str(f).rpartition(":")
        name = name.strip() or str(f).strip()
        parsed.append((name, int(bits) if bits.strip().isdigit() else 0))
    if not parsed:
        return None
    protocol = _header_protocol(n for n, _ in parsed)
    table = _fields(protocol)
    terms, must, names = [], [], []
    for name, bits in parsed:
        low = _field_name(name)
        for pattern, meaning, said in table:
            if re.search(pattern, low):
                terms.append(f"{name.upper()}{f' ({bits} bits)' if bits else ''}: {meaning}")
                if said:
                    names.append(f"what the {name} field is for")
                    must.append(rf"(?:{re.escape(low)}|{pattern}).{{0,240}}(?:{said})|(?:{said}).{{0,240}}"
                                rf"(?:{re.escape(low)}|{pattern})")
                break
    rows, row, used = [], [], 0                      # the same packing as the drawing
    for name, bits in parsed:
        if bits > 32 or bits <= 0:
            if row:
                rows.append(row)
            height = -(-bits // 32) if bits > 32 else 1
            rows.append([f"{name} ({bits} bits, {height} full rows)" if height > 1 else f"{name} (a full row)"])
            rows.extend([None] * (height - 1))      # the rows it also takes
            row, used = [], 0
            continue
        if used + bits > 32:
            rows.append(row)
            row, used = [], 0
        row.append(f"{name} ({bits} bits)")
        used += bits
        if used == 32:
            rows.append(row)
            row, used = [], 0
    if row:
        rows.append(row)
    read = ("each row of the drawing is 32 bits wide, numbered 0 to 31 along the top, and a box is as wide as "
            "its number of bits: " + "; ".join(f"row {k + 1} holds {_and(r)}" for k, r in enumerate(rows) if r))
    carried = re.compile(r"\s*(?:application\s+)?(?:data|payload|message)\b(?!\s*len)", re.I)   # not the header
    options = [n for n, _ in parsed if re.search(r"option", n, re.I)]
    total = sum(b for n, b in parsed if b > 0 and not carried.match(n) and n not in options)   # the fixed header
    name = {"udp": "UDP segment", "tcp": "TCP segment", "ip": "IP datagram", "ipv6": "IPv6 datagram"}[protocol]
    return dict(why=f"every {name} starts with this header: it is the label that tells the other side what to do "
                    f"with the data", terms=terms, formula="", read=read,
                because=(f"the header is {total} bits, {total // 8} bytes" + (" without options" if options else ""))
                if total % 8 == 0 and total else "",
                must=must[:4], must_names=names[:4], board=[])


DYNAMIC = {"go_back_n": _go_back_n, "selective_repeat": _selective_repeat, "gf2n_multiply": _gf2n_multiply, "extended_euclid": _extended_euclid, "gcd": _gcd,
           "modular_inverse": _modular_inverse, "modular_power": _modular_power, "miller_rabin": _miller_rabin,
           "chinese_remainder": _chinese_remainder, "gf2n_inverse": _gf2n_inverse,
           "dijkstra_table": _dijkstra_table, "distance_vector": _distance_vector,
           "internet_checksum": _internet_checksum, "ip_fragmentation": _ip_fragmentation, "tcp_rtt": _tcp_rtt}

# scenes that are not course figures
TYPE_LESSONS = {
    "anim_message_exchange": dict(why="", terms=[], formula="", read="each arrow is one message, in the order "
                                  "they are sent; say what each message DOES (asks for, offers, confirms) and why it "
                                  "is needed", because="", must=[]),
    "sequence": dict(why="", terms=[], formula="", read="each arrow is one message, in the order they are sent; say "
                     "what each message DOES (asks for, offers, confirms) and why it is needed", because="", must=[]),
    "topology": dict(why="", terms=[], formula="", read="boxes and circles are devices, lines are links, a number "
                     "on a line is its cost or speed; say what each device does and what connects to what before "
                     "talking about paths", because="", must=[]),
    "flowchart": dict(why="", terms=["a box is something that is done; a diamond is a question with a yes branch and "
                                     "a no branch"], formula="", read="start at the top and follow the arrows; at "
                      "each diamond say what decides the way", because="", must=[]),
    "anim_sliding_window": dict(why="waiting for every ACK wastes the link, so the sender keeps several packets "
                                    "in flight", terms=["the WINDOW is the packets that may be sent but are not "
                                    "acknowledged yet", "an ACK tells the sender a packet arrived"],
                                formula="when the oldest packet is acknowledged the window slides one place right",
                                read="the boxes are packets; the frame is the window; green means acknowledged",
                                because="the link stays busy while ACKs travel back", must=[r"window"]),
    "anim_packet_flow": dict(why="packets cross several routers; each router must receive a whole packet before "
                                 "sending it on", terms=["STORE-AND-FORWARD: a router waits for the whole packet, "
                                 "then forwards it"], formula="", read="packets move from left to right, one link "
                                 "at a time", because="while one packet crosses the second link the next can cross "
                                 "the first: that is pipelining", must=[r"store.and.forward|whole packet"]),
    "anim_dijkstra": dict(why="routers need the cheapest path to every destination", terms=["the number on a link "
                          "is its cost", "a router becomes final when its cheapest cost is certain"],
                          formula="always finalize the cheapest router not final yet, then update its neighbours",
                          read="final routers and the tree edges light up step by step",
                          because="nothing cheaper can appear later", must=[r"cheapest|least|shortest"]),
}


# What a teacher writes on the board while the lesson is taught, before the figure:
# short, exact lines, in the course's notation (matched to the sentences that say them).
BOARD = {
    "gf2n_multiply": ["GF = Galois field", "Field: + − × ÷ always stay inside", "GF(2^n): 2^n elements, n bits each",
                      "Bits = coefficients of a polynomial", "Add = subtract = XOR (1 + 1 = 0)",
                      "m(x): irreducible, like a prime", "Multiply by x = shift left",
                      "Bit falls off the top: XOR with m(x)"],
    "gf2n_inverse": ["GF = Galois field", "Field: + − × ÷ always stay inside", "GF(2^n): 2^n elements, n bits each",
                     "Add = subtract = XOR (1 + 1 = 0)", "m(x): irreducible, like a prime",
                     "Inverse: a(x) × b(x) = 1 mod m(x)", "t = t1 − q × t2 (minus is XOR)"],
    "extended_euclid": ["gcd = greatest common divisor", "a mod n = remainder of a ÷ n",
                        "Inverse: a × a⁻¹ = 1 (mod n)", "Only exists when gcd = 1", "a = q × b + r",
                        "t = t1 − q × t2"],
    "gcd": ["gcd = greatest common divisor", "a = q × b + r", "gcd(a, b) = gcd(b, r)", "Stop at r = 0"],
    "modular_inverse": ["a mod n = remainder of a ÷ n", "No fractions: divide = multiply by inverse",
                        "Inverse: a × t = 1 (mod n)", "Only exists when gcd(a, n) = 1", "t = t1 − q × t2"],
    "modular_power": ["a^e mod n: e multiplications, kept small", "a mod n = remainder of a ÷ n",
                      "Write e in binary", "Each bit: square", "Bit is 1: also multiply by a",
                      "Reduce mod n after every step"],
    "miller_rabin": ["Prime: divisors only 1 and itself", "n − 1 = 2^k × q, q odd", "Start: a^q mod n",
                     "Then square, up to k times", "1 or n − 1 at the right place: maybe prime",
                     "Otherwise: composite for sure"],
    "chinese_remainder": ["x ≡ a (mod m): x leaves remainder a", "Moduli share no factor", "M = m1 × m2 × …",
                          "Mi = M / mi", "x = Σ ai × Mi × (Mi⁻¹ mod mi) mod M"],
    "dijkstra_table": ["Goal: cheapest path from u to all", "Cost of a link: delay, distance…",
                       "D(v): cheapest cost found so far", "N': routers whose cost is final",
                       "∞: no path known yet", "Add the cheapest router not in N'",
                       "D(v) = min(D(v), D(w) + c(w, v))"],
    "distance_vector": ["Each router knows only its neighbours", "c(x, v): cost of the link to v",
                        "Dx(y): best known cost from x to y", "Dx(y) = min over v of c(x, v) + Dv(y)",
                        "Bellman-Ford equation"],
    "internet_checksum": ["Bits can flip on the way", "Cut the data into 16-bit words",
                          "Add them; carry out wraps around", "Checksum = flip every bit of the sum",
                          "Receiver: all words + checksum = all 1s"],
    "ip_fragmentation": ["MTU: largest packet a link carries", "Header: 20 bytes",
                         "Data per fragment = MTU − 20", "Same ID in every fragment",
                         "Offset = position ÷ 8", "Flag 1: more fragments follow"],
    "tcp_rtt": ["SampleRTT: one measured round trip", "EstimatedRTT = (1 − α) × Est + α × Sample",
                "DevRTT = (1 − β) × Dev + β × |Sample − Est|", "Timeout = EstimatedRTT + 4 × DevRTT"],
    "caesar": ["Plaintext: the readable message", "Key k: the shift", "Letters a = 0 … z = 25",
               "c = (p + k) mod 26", "p = (c − k) mod 26"],
    "vigenere": ["Letters a = 0 … z = 25", "Key word repeated under the message",
                 "c = (p + key letter) mod 26", "A different shift for each letter"],
    "playfair": ["5 × 5 grid: keyword first, then the alphabet", "Message in pairs of letters",
                 "Same row: take the letter to the right", "Same column: take the letter below",
                 "Otherwise: corners of the rectangle"],
    "rail_fence": ["Rails: the rows we write on", "Write down and up across the rails", "Read rail by rail"],
    "row_transposition": ["Letters move, they are not changed", "Write the message in rows under the key",
                          "Key = order of the columns", "Read the columns in that order"],
    "vernam": ["Data and key as bits", "XOR: 1 when the bits differ", "c = data XOR key", "data = c XOR key",
               "Key as long as the data, used once"],
    "crc": ["CRC detects flipped bits", "D: data bits", "G: generator, r + 1 bits", "Append r zeros to D",
            "Divide modulo 2 (XOR, no carries)", "R = remainder, sent after D"],
    "encapsulation": ["M: the application's message", "Each layer adds its header", "Segment → datagram → frame",
                      "Receiver removes them in reverse"],
    "end_to_end_delay": ["Transmission delay: L / R", "Propagation delay: d / s", "Store-and-forward at each router",
                         "Total = sum over the links"],
    "stop_and_wait": ["L / R: time to send one packet", "RTT: round-trip time",
                      "U = (L / R) / (RTT + L / R)", "Pipelining N packets: N × L / R on top"],
    "go_back_n": ["Window N: packets in flight", "ACK n is cumulative: all up to n", "One timer, oldest packet",
                  "Timeout: resend the whole window"],
    "selective_repeat": ["Window N: packets in flight", "Each packet: its own ACK and timer",
                         "Receiver buffers out-of-order packets", "Timeout: resend only that packet"],
    "tcp_congestion": ["cwnd: congestion window", "ssthresh: slow start threshold",
                       "Slow start: cwnd doubles each RTT", "Above ssthresh: + 1 MSS each RTT",
                       "3 duplicate ACKs: cwnd halves", "Timeout: cwnd = 1 MSS"],
    "cia_triad": ["Confidentiality: only the right readers", "Integrity: no unnoticed change",
                  "Availability: works when needed"],
    "security_attacks": ["Passive: Eve only reads", "Active: Eve changes the message",
                         "Passive: prevent it (encrypt)", "Active: detect it and recover"],
    "feistel": ["Split the block: L and R", "F mixes R with subkey K", "New R = L XOR F(R, K)", "New L = old R"],
    "stream_cipher": ["Key makes the keystream", "Ciphertext = plaintext XOR keystream",
                      "Same XOR decrypts", "Never reuse a keystream"],
    "aloha": ["Many senders share one channel", "Collision: two send at once",
              "Efficiency: only one sender in a slot", "Slotted ALOHA: at most 1/e ≈ 0.37"],
    "packet_vs_circuit": ["Circuit: a fixed share for each user", "Packet: share the link on demand",
                          "p: chance a user is active", "P(k active) = C(N, k) p^k (1 − p)^(N − k)"],
    "access_delay": ["D = L/R: one object on the link", "Traffic intensity: D beta",
                     "Delay = D / (1 − D beta)", "A cache lowers the load"],
    "file_distribution": ["Client-server: N F/us grows with N", "P2P: peers also upload",
                          "P2P: max(F/us, F/dmin, N F/(us + N u))", "P2P levels off as N grows"],
    "http_response_time": ["RTT: one round trip", "TCP connection: 1 RTT to open",
                           "Each request: 1 RTT + transfer time", "Persistent: reuse one connection"],
    "forwarding_routing": ["Forwarding: one router, table lookup", "Routing: the whole path",
                           "Data plane: hardware, nanoseconds", "Control plane: software, seconds"],
    "hol_blocking": ["Queue: datagrams waiting in memory", "HOL blocking: the front one blocks the rest",
                     "One datagram at a time per output port", "Full buffer: datagrams dropped"],
    "switching_fabrics": ["Memory: copied in and out", "Bus: one datagram at a time",
                          "Crossbar: several at once"],
    "packet_scheduling": ["FIFO: first in, first out", "Priority: class A first", "Round robin: classes in turn",
                          "WFQ: share by weight"],
    "ipv6_tunneling": ["Tunnel: IPv6 inside IPv4", "B adds an IPv4 header (B to E)",
                       "C, D see only IPv4", "E takes the IPv6 datagram out"],
    "nat": ["Private address: inside the home", "One public address for all",
            "Table: public address, port = private address, port", "Replies found by port number"],
    "flow_table": ["Rule = match + action", "Match: any header fields", "Action: forward, drop, modify",
                   "SDN: a controller installs rules"],
    "router_architecture": ["Input port: takes datagrams in", "Forwarding table: destination → output port",
                            "Switching fabric: input → output", "Queue: waiting line when too busy"],
    "ip_address": ["IP address: 32 bits, 4 numbers", "/n: the first n bits are the network",
                   "Mask: n ones, then zeros", "Network = address AND mask"],
    "longest_prefix_match": ["Prefix: the first bits of an address", "Match: the first bits are the same",
                             "Several match: take the longest prefix"],
    "switch_learning": ["Table: MAC address → interface", "Learn: where the sender came from",
                        "Known address: send on that interface", "Unknown address: flood to all others"],
    "anim_message_exchange": ["Each arrow: one message", "Time goes down"],
    "sequence": ["Each arrow: one message", "Time goes down"],
    "topology": ["Box or circle: a device", "Line: a link", "Number on a line: cost or speed"],
    "flowchart": ["Box: something done", "Diamond: a yes / no question"],
    "anim_sliding_window": ["Window: sent but not yet acknowledged", "ACK: the packet arrived",
                            "Oldest ACKed: window slides right"],
    "anim_packet_flow": ["Store-and-forward: whole packet first", "Pipelining: links busy at once"],
    "anim_dijkstra": ["Number on a link: its cost", "Final: cheapest cost is certain",
                      "Finalize the cheapest, update neighbours"],
}
for _kind, _found in TYPE_LESSONS.items():
    _found["board"] = BOARD.get(_kind, [])


def lesson(kind, visual):
    """The lesson of a figure (see the top of this file), or None."""
    key = str(kind).strip().lower()
    make = DYNAMIC.get(key)
    if make:
        try:
            got = make(visual)
            if got and len(got.get("steps") or []) == visual["steps"]:
                return dict(got, board=BOARD.get(key, []))
        except (ValueError, IndexError, KeyError, AttributeError, TypeError, OverflowError):
            pass
    if key in STATIC:
        return dict(STATIC[key], steps=None, board=BOARD.get(key, []))
    return None


def apply(kind, visual):
    """Add the lesson to a figure built by visual_kit (and its explained steps)."""
    got = lesson(kind, visual)
    if got:
        visual["lesson"] = {k: v for k, v in got.items() if k != "steps"}
        if got.get("steps"):
            visual["step_texts"] = got["steps"]
    return visual


def lesson_text(found, known=None):
    """A lesson as lines for the narration prompt. known: terms an earlier scene of the
    video already taught (recalled in a few words, not taught again)."""
    if not found:
        return ""
    known = known or set()
    parts = []
    if found.get("why"):
        parts.append(f"    WHY (the problem it solves): {found['why']}")
    for t in found.get("terms") or []:
        parts.append(f"    ALREADY TAUGHT in an earlier scene (recall it in a few words, do not teach it again): {t}"
                     if t in known else f"    TERM: {t}")
    if found.get("formula"):
        parts.append(f"    FORMULA (say each letter's meaning): {found['formula']}")
    if found.get("read"):        # for Gemini to understand the figure: never said ("each row is one fragment")
        parts.append(f"    THE PICTURE (for you only: never tell the student how to read it): {found['read']}")
    if found.get("because"):
        parts.append(f"    WHY IT WORKS (say it with the result): {found['because']}")
    return "\n".join(parts)
