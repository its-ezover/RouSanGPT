# Cryptography Chapter 2: Number Theory (study notes)

RouSanGPT's own study notes for Chapter 2 of the Cryptography and Network Security
course (Stallings; Forouzan). Written in our own words; follow the lecture slides for
the professor's exact notation. Every worked example here was checked by computer.

## Why number theory

- Number theory is pervasive in cryptographic algorithms: modular arithmetic, prime
  numbers, Euclid's algorithm, Fermat's and Euler's theorems, the Chinese remainder
  theorem and discrete logarithms underlie RSA, Diffie-Hellman, ElGamal, elliptic curves,
  AES's field arithmetic and more.

## Divisibility

- We say that a nonzero b **divides** a if a = m·b for some integer m (a, b, m integers):
  b divides a if there is no remainder on division. Notation **b | a**; b is a
  **divisor** of a.
- Examples: the positive divisors of 24 are 1, 2, 3, 4, 6, 8, 12 and 24. 13 | 182;
  −5 | 30; 17 | 289; −3 | 33; 17 | 0.
- **Properties of divisibility:**
  - If a | 1, then a = ±1.
  - If a | b and b | a, then a = ±b.
  - Any b ≠ 0 divides 0.
  - If a | b and b | c, then a | c. Example: 11 | 66 and 66 | 198, so 11 | 198.
  - If b | g and b | h, then **b | (m·g + n·h)** for arbitrary integers m and n. Example:
    b = 7, g = 14, h = 63, m = 3, n = 2: 7 | 14 and 7 | 63, so 7 | (3·14 + 2·63) = 168
    = 7·24.

## The division algorithm

- Given any positive integer n and any nonnegative integer a, if we divide a by n we get
  an integer **quotient q** and an integer **remainder r** that obey:
  **a = q·n + r, with 0 ≤ r < n, and q = ⌊a/n⌋**.
- Examples: a = 11, n = 7: 11 = 1·7 + 4, r = 4. a = −11, n = 7: −11 = (−2)·7 + 3, r = 3
  (the remainder is always nonnegative).

## Greatest common divisor (GCD)

- The **greatest common divisor** of a and b, gcd(a, b), is the largest integer that
  divides both a and b. We define gcd(0, 0) = 0.
- Because we require that the greatest common divisor be positive, gcd(a, b) =
  gcd(a, −b) = gcd(−a, b) = gcd(−a, −b); in general **gcd(a, b) = gcd(|a|, |b|)**.
  Also, because all nonzero integers divide 0, **gcd(a, 0) = |a|**.
- Example: gcd(60, 24) = 12 (divisors of 24: 1, 2, 3, 4, 6, 8, 12, 24; the largest that
  also divides 60 is 12).
- **Relatively prime:** a and b are relatively prime (coprime) if gcd(a, b) = 1. Example:
  8 and 15 are relatively prime because the positive divisors of 8 are 1, 2, 4, 8 and
  those of 15 are 1, 3, 5, 15: **1 is the only integer on both lists**.

## The Euclidean algorithm

- Based on the theorem: **gcd(a, b) = gcd(b, a mod b)** (for a > b > 0).
- Repeatedly divide: r1 = a, r2 = b; while r2 > 0: q = ⌊r1/r2⌋, r = r1 − q·r2, then
  r1 ← r2, r2 ← r. When r2 = 0, **gcd = r1**.
- Example: gcd(55, 22) = gcd(22, 55 mod 22) = gcd(22, 11) = gcd(11, 0) = **11**.
- **Worked example: gcd(1970, 1066):**

| q | r1 | r2 | r |
|---|---|---|---|
| 1 | 1970 | 1066 | 904 |
| 1 | 1066 | 904 | 162 |
| 5 | 904 | 162 | 94 |
| 1 | 162 | 94 | 68 |
| 1 | 94 | 68 | 26 |
| 2 | 68 | 26 | 16 |
| 1 | 26 | 16 | 10 |
| 1 | 16 | 10 | 6 |
| 1 | 10 | 6 | 4 |
| 1 | 6 | 4 | 2 |
| 2 | 4 | 2 | 0 |
| | 2 | 0 | |

- So **gcd(1970, 1066) = 2**.
- **gcd(82716048697, 661728395070) = 67:** both numbers are 67 times numbers with no
  common factor (1234567891 and 9876543210).

## Modular arithmetic

- **The modulus:** if a is an integer and n is a positive integer, we define **a mod n**
  to be the remainder when a is divided by n; the integer n is called the **modulus**.
  Thus, for any integer a: a = q·n + r, 0 ≤ r < n, q = ⌊a/n⌋; **a = ⌊a/n⌋·n + (a mod n)**.
- Examples: 11 mod 7 = 4; −11 mod 7 = 3.

## Congruence modulo n

- Two integers a and b are said to be **congruent modulo n** if (a mod n) = (b mod n).
  This is written **a ≡ b (mod n)**.
- Equivalently, **n | (a − b)**.
- Examples: 73 ≡ 4 (mod 23); 21 ≡ −9 (mod 10).
- **Note: two related notions of "mod":** **mod as a binary operator** (a mod n = the
  remainder, a single value in [0, n−1]) and **mod in a congruence relation** (a ≡ b
  (mod n): an equivalence relation between two numbers).

## Properties of congruences

1. a ≡ b (mod n) if n | (a − b).
2. a ≡ b (mod n) implies b ≡ a (mod n) (symmetry).
3. a ≡ b (mod n) and b ≡ c (mod n) imply a ≡ c (mod n) (transitivity).
- Examples: 23 ≡ 8 (mod 5) because 23 − 8 = 15 = 5·3; −11 ≡ 5 (mod 8) because
  −11 − 5 = −16 = 8·(−2); 81 ≡ 0 (mod 27) because 81 − 0 = 81 = 27·3.

## Modular arithmetic operations

- Modular arithmetic exhibits the following properties:
  1. **[(a mod n) + (b mod n)] mod n = (a + b) mod n**
  2. **[(a mod n) − (b mod n)] mod n = (a − b) mod n**
  3. **[(a mod n) × (b mod n)] mod n = (a × b) mod n**
- Examples: 11 mod 8 = 3; 15 mod 8 = 7: [(11 mod 8) + (15 mod 8)] mod 8 = 10 mod 8 = 2
  and (11 + 15) mod 8 = 26 mod 8 = 2. [(11 mod 8) − (15 mod 8)] mod 8 = −4 mod 8 = 4 and
  (11 − 15) mod 8 = −4 mod 8 = 4. [(11 mod 8) × (15 mod 8)] mod 8 = 21 mod 8 = 5 and
  (11 × 15) mod 8 = 165 mod 8 = 5.
- **Exponentiation** is performed by repeated multiplication, reducing at each step:
  to find 11^7 mod 13: 11^2 = 121 ≡ 4; 11^4 = (11^2)^2 ≡ 4^2 = 16 ≡ 3; 11^7 = 11 × 4 × 3
  = 132 ≡ **2 (mod 13)**.
- Exercise result (checked): **7^(2^64 + 3) mod 1000000007 = 508918737** (use
  square-and-multiply and Fermat's theorem; never compute the huge power directly).

## Residue classes and Zn

- Define **Zn = {0, 1, ..., (n − 1)}**: the set of nonnegative integers less than n (the
  set of **residues**, or residue classes (mod n)). Each integer in Zn represents a
  residue class: [r] = {a : a ≡ r (mod n)}.
- Example, the residue classes (mod 4): [0] = {..., −8, −4, 0, 4, 8, ...};
  [1] = {..., −7, −3, 1, 5, 9, ...}; [2] = {..., −6, −2, 2, 6, 10, ...};
  [3] = {..., −5, −1, 3, 7, 11, ...}.
- **Reducing k modulo n:** finding the smallest nonnegative integer to which k is
  congruent modulo n.

## Properties of modular arithmetic for integers in Zn

| Property | Expression |
|---|---|
| Commutative laws | (w + x) mod n = (x + w) mod n; (w × x) mod n = (x × w) mod n |
| Associative laws | [(w + x) + y] mod n = [w + (x + y)] mod n; same for × |
| Distributive law | [w × (x + y)] mod n = [(w × x) + (w × y)] mod n |
| Identities | (0 + w) mod n = w mod n; (1 × w) mod n = w mod n |
| Additive inverse (−w) | for each w ∈ Zn there exists z such that w + z ≡ 0 mod n |

- **Addition modulo 8:** commutative; every element has an additive inverse (for
  example the additive inverse of 3 mod 8 is 5, since 3 + 5 = 8 ≡ 0).
- **Multiplication modulo 8:** commutative; **only the elements relatively prime to 8
  (1, 3, 5, 7) have a multiplicative inverse** (1·1 = 1, 3·3 = 9 ≡ 1, 5·5 = 25 ≡ 1,
  7·7 = 49 ≡ 1 mod 8). 2, 4 and 6 have none.
- **Remaining properties:**
  - if (a + b) ≡ (a + c) (mod n), then b ≡ c (mod n) (we can always add the additive
    inverse of a). Example: (5 + 23) ≡ (5 + 7) (mod 8), so 23 ≡ 7 (mod 8).
  - **if (a × b) ≡ (a × c) (mod n), then b ≡ c (mod n) only if a is relatively prime to
    n.** Example of failure: 6 × 3 = 18 ≡ 2 (mod 8) and 6 × 7 = 42 ≡ 2 (mod 8), yet
    3 ≢ 7 (mod 8). Multiplying by 6 (mod 8) does not give a unique result, because 6 and
    8 are not coprime.
- In general, **an integer has a multiplicative inverse in Zn if and only if that integer
  is relatively prime to n**. If n is prime, every nonzero element of Zn has an inverse.

## The extended Euclidean algorithm

- For given integers a and b, the extended Euclidean algorithm not only calculates the
  greatest common divisor d but also two additional integers x and y that satisfy
  **a·x + b·y = d = gcd(a, b)** (Bézout's identity). x and y have opposite signs.
- **Finding a multiplicative inverse:** to find b^−1 mod n with gcd(n, b) = 1, run the
  algorithm on (n, b), keeping only the **t** column: r1 = n, r2 = b, t1 = 0, t2 = 1;
  at each step q = ⌊r1/r2⌋, r = r1 − q·r2, **t = t1 − q·t2**; then shift (r1, r2 ← r2, r;
  t1, t2 ← t2, t). When r2 = 0: if r1 = 1, **b^−1 = t1 mod n** (add n if t1 is negative);
  if r1 ≠ 1, there is no inverse.
- **Summary of the extended Euclidean algorithm** (the full s, t version): r_i = r_(i−2)
  − q_i·r_(i−1); x_i = x_(i−2) − q_i·x_(i−1); y_i = y_(i−2) − q_i·y_(i−1); stop when
  r_(n+1) = 0; then d = gcd(a, b) = r_n, x = x_n, y = y_n.

## Extended Euclid: worked examples

- **The multiplicative inverse of 11 in Z26** (used by the affine and Hill ciphers):

| q | r1 | r2 | r | t1 | t2 | t |
|---|---|---|---|---|---|---|
| 2 | 26 | 11 | 4 | 0 | 1 | −2 |
| 2 | 11 | 4 | 3 | 1 | −2 | 5 |
| 1 | 4 | 3 | 1 | −2 | 5 | −7 |
| 3 | 3 | 1 | 0 | 5 | −7 | 26 |
| | 1 | 0 | | −7 | 26 | |

- gcd = r1 = 1, so the inverse exists: t1 = −7 → **11^−1 mod 26 = −7 + 26 = 19**.
  Check: 11 × 19 = 209 = 8 × 26 + 1 ≡ 1 (mod 26). ✓
- **The multiplicative inverse of 23 in Z100:**

| q | r1 | r2 | r | t1 | t2 | t |
|---|---|---|---|---|---|---|
| 4 | 100 | 23 | 8 | 0 | 1 | −4 |
| 2 | 23 | 8 | 7 | 1 | −4 | 9 |
| 1 | 8 | 7 | 1 | −4 | 9 | −13 |
| 7 | 7 | 1 | 0 | 9 | −13 | 100 |
| | 1 | 0 | | −13 | 100 | |

- **23^−1 mod 100 = −13 + 100 = 87.** Check: 23 × 87 = 2001 ≡ 1 (mod 100). ✓
- **Another example: the multiplicative inverse of 550 in GF(1759)** (Stallings' example):

| q | r1 | r2 | r | t1 | t2 | t |
|---|---|---|---|---|---|---|
| 3 | 1759 | 550 | 109 | 0 | 1 | −3 |
| 5 | 550 | 109 | 5 | 1 | −3 | 16 |
| 21 | 109 | 5 | 4 | −3 | 16 | −339 |
| 1 | 5 | 4 | 1 | 16 | −339 | 355 |
| 4 | 4 | 1 | 0 | −339 | 355 | −1759 |
| | 1 | 0 | | 355 | −1759 | |

- **550^−1 mod 1759 = 355.** Check: 550 × 355 = 195250 = 111 × 1759 + 1. ✓
- Exercise result (checked): **1234567891^−1 mod 9876543211 = 3926818385**.

## Prime numbers

- An integer p > 1 is a **prime number** if and only if its only divisors are **±1 and
  ±p**. Primes play a critical role in number theory.
- **Primes under 2000:** 2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59,
  61, 67, 71, 73, 79, 83, 89, 97, 101, ... (there are 303 primes below 2000).
- **Fundamental theorem of arithmetic:** any integer a > 1 can be factored in a **unique**
  way as **a = p1^a1 × p2^a2 × ... × pt^at**, where p1 < p2 < ... < pt are prime numbers
  and each ai is a positive integer. Examples: 91 = 7 × 13; 3600 = 2^4 × 3^2 × 5^2;
  11011 = 7 × 11^2 × 13.
- Using factorizations: **gcd** takes the minimum exponent of each prime, and the **lcm**
  the maximum. Example: 300 = 2^2 × 3 × 5^2 and 18 = 2 × 3^2: gcd(18, 300) = 2^1 × 3^1 ×
  5^0 = 6.

## Fermat's theorem (Fermat's little theorem)

- If p is prime and a is a positive integer not divisible by p, then
  **a^(p−1) ≡ 1 (mod p)**.
- Alternative form: if p is prime and a is a positive integer, then **a^p ≡ a (mod p)**
  (this form does not need gcd(a, p) = 1).
- Examples: a = 7, p = 19: 7^2 = 49 ≡ 11; 7^4 ≡ 121 ≡ 7; 7^8 ≡ 49 ≡ 11; 7^16 ≡ 121 ≡ 7;
  a^(p−1) = 7^18 = 7^16 × 7^2 ≡ 7 × 11 = 77 ≡ **1 (mod 19)**. Also 6^10 mod 11 = **1**.
- **Use for exponent reduction:** 3^200 mod 13: since 3^12 ≡ 1 (mod 13) and 200 = 12·16
  + 8, 3^200 ≡ 3^8 = 6561 ≡ **9 (mod 13)**. (Even quicker here: 3^3 = 27 ≡ 1 (mod 13),
  200 = 3·66 + 2, so 3^200 ≡ 3^2 = 9.)

## Euler's totient function ø(n)

- When doing arithmetic modulo n, the **complete set of residues** is 0..n−1; the
  **reduced set of residues** is those numbers (residues) which are **relatively prime
  to n**. Example: for n = 10, the complete set of residues is {0, 1, 2, 3, 4, 5, 6, 7, 8,
  9} and the reduced set is {1, 3, 7, 9}.
- The number of elements in the reduced set of residues is called **Euler's totient
  function ø(n)**: the number of positive integers less than n and relatively prime to n.
  By convention ø(1) = 1.
- **Computing ø(n):**
  - for **p prime**: **ø(p) = p − 1** (example: ø(37) = 36).
  - for **n = p·q** with p, q distinct primes: **ø(n) = (p − 1)(q − 1)** (example:
    ø(21) = ø(3)·ø(7) = 2 × 6 = 12; the 12 integers are {1, 2, 4, 5, 8, 10, 11, 13, 16,
    17, 19, 20}).
  - for a prime power: **ø(p^k) = p^k − p^(k−1)**.
  - in general, for n = p1^a1 × ... × pt^at: **ø(n) = n × Π (1 − 1/pi)**.
- **Some values:** ø(1)=1, ø(2)=1, ø(3)=2, ø(4)=2, ø(5)=4, ø(6)=2, ø(7)=6, ø(8)=4,
  ø(9)=6, ø(10)=4, ø(11)=10, ø(12)=4, ø(13)=12, ø(14)=6, ø(15)=8, ø(16)=8, ø(17)=16,
  ø(18)=6, ø(19)=18, ø(20)=8, ø(21)=12, ø(35)=24, ø(100)=40.

## Euler's theorem

- A generalization of Fermat's theorem: for every a and n that are **relatively prime**:
  **a^ø(n) ≡ 1 (mod n)**.
- Examples: a = 3, n = 10: ø(10) = 4, 3^4 = 81 ≡ 1 (mod 10). a = 2, n = 11: ø(11) = 10,
  2^10 = 1024 ≡ 1 (mod 11).
- Alternative form (true even without gcd(a, n) = 1, for the RSA case n = p·q):
  **a^(ø(n)+1) ≡ a (mod n)**.
- **Examples (exponent reduction):**
  - **6^10 mod 11:** 11 is prime, ø(11) = 10, so 6^10 ≡ 1 (mod 11).
  - **7^222 mod 10:** gcd(7, 10) = 1, ø(10) = 4, 222 = 4·55 + 2, so 7^222 ≡ 7^2 = 49 ≡
    **9 (mod 10)**.
- Euler's theorem is the reason RSA works: with n = p·q and e·d ≡ 1 (mod ø(n)),
  (m^e)^d = m^(k·ø(n)+1) ≡ m (mod n).

## Testing for primality

- For many cryptographic algorithms it is necessary to select one or more very large
  prime numbers at random; thus we need to determine whether a given large number is
  prime. There is no simple yet efficient means of accomplishing this task.
- **Deterministic** approach: trial division by all primes up to √n: too slow for large n.
- **Probabilistic** approach: algorithms that yield a number that is **almost certainly a
  prime**, such as **Miller-Rabin**.
- **Two properties of primes** used by Miller-Rabin:
  1. If p is an odd prime, write **p − 1 = 2^k · q** with k > 0 and q odd.
  2. If p is prime and a is a positive integer less than p, then a^2 mod p = 1 if and
     only if a mod p = 1 or a mod p = −1 (= p − 1).
  3. Consequently, **one of the numbers a^q, a^(2q), a^(4q), ..., a^(2^(k−1)·q) mod p
     must be p − 1, unless a^q mod p = 1** (by Fermat, the last term of the sequence
     a^q, a^2q, ..., a^(2^k·q) = a^(p−1) is 1, and the term before the first 1 must be
     −1).

## The Miller-Rabin algorithm

- **TEST(n):**
  1. Find integers k, q, with k > 0 and q odd, so that **n − 1 = 2^k · q**.
  2. Select a random integer a, 1 < a < n − 1.
  3. **if a^q mod n = 1, then return "inconclusive"** (n may be prime).
  4. **for j = 0 to k − 1: if a^(2^j · q) mod n = n − 1, then return "inconclusive".**
  5. return **"composite"**.
- "Inconclusive" means n passed the test for this base (it may be prime); "composite"
  means n is certainly composite (a is a **witness**).
- **Repeated use:** if n is composite, the probability that one test with a random a
  returns "inconclusive" is less than 1/4. With t tests on different random bases, the
  probability that a composite n passes all of them is **less than (1/4)^t** (for t = 10,
  less than 10^−6).

## Miller-Rabin worked examples

- **n = 561 (a Carmichael number), a = 2:** n − 1 = 560 = 2^4 × 35, so k = 4, q = 35.
  - a^q = 2^35 mod 561 = **263** (not 1, not 560).
  - j = 1: 2^70 mod 561 = 263^2 mod 561 = **166**; j = 2: 2^140 mod 561 = **67**;
    j = 3: 2^280 mod 561 = **1**.
  - No term equals 560 = n − 1 → **composite** (561 = 3 × 11 × 17). Fermat's test
    alone is fooled by 561 (2^560 ≡ 1), but Miller-Rabin is not.
- **n = 1729, a = 2:** n − 1 = 1728 = 2^6 × 27, so k = 6, q = 27.
  - 2^27 mod 1729 = **645**; then 645^2 mod 1729 = **1065**; then 1065^2 mod 1729 = **1**.
  - The sequence reached 1 without passing through 1728 = n − 1 → **composite**
    (1729 = 7 × 13 × 19, the Hardy-Ramanujan number). With a = 5: 1217, 1065, 1, ...
    also composite.
- **n = 29 (prime), a = 10:** 28 = 2^2 × 7, so k = 2, q = 7: 10^7 mod 29 = 17 (not 1,
  not 28); 10^14 mod 29 = 17^2 mod 29 = 289 mod 29 = 28 = n − 1 → **inconclusive**
  (consistent with 29 being prime).

## The Chinese remainder theorem (CRT)

- One of the most useful results of number theory: it is possible to reconstruct
  integers in a certain range from their residues modulo a set of **pairwise relatively
  prime** moduli.
- **Statement:** let m1, m2, ..., mk be pairwise relatively prime, and M = m1 × m2 × ... ×
  mk. The system x ≡ a1 (mod m1), x ≡ a2 (mod m2), ..., x ≡ ak (mod mk) has a **unique
  solution modulo M**.
- **Solution recipe:**
  1. M = m1 × m2 × ... × mk.
  2. **Mi = M / mi** for each i.
  3. **Mi^−1 = the inverse of Mi mod mi** (extended Euclid).
  4. **x = (a1·M1·M1^−1 + a2·M2·M2^−1 + ... + ak·Mk·Mk^−1) mod M**.
- **Worked example (the classic one):** x ≡ 2 (mod 3), x ≡ 3 (mod 5), x ≡ 2 (mod 7).
  - M = 3 × 5 × 7 = 105. M1 = 35, M2 = 21, M3 = 15.
  - M1^−1 = 35^−1 mod 3 = 2^−1 mod 3 = 2; M2^−1 = 21^−1 mod 5 = 1^−1 = 1; M3^−1 =
    15^−1 mod 7 = 1^−1 = 1.
  - x = (2·35·2 + 3·21·1 + 2·15·1) mod 105 = (140 + 63 + 30) mod 105 = 233 mod 105 =
    **23**. Check: 23 mod 3 = 2, 23 mod 5 = 3, 23 mod 7 = 2. ✓
- Exercise result (checked): x ≡ 17 (mod 101), x ≡ 29 (mod 103), x ≡ 53 (mod 107) has the
  solution **x = 1112532 (mod 1113121)**.
- **Uses:** speeding up RSA decryption (compute mod p and mod q separately, then combine);
  representing big numbers by small residues (arithmetic on the residues in parallel).

## Primitive roots and discrete logarithms

- **Order:** from Euler's theorem, for gcd(a, n) = 1 there is at least one integer m
  (namely ø(n)) with a^m ≡ 1 (mod n). The least positive m with a^m ≡ 1 (mod n) is called
  the **order of a (mod n)** (also the exponent to which a belongs, or the length of the
  period generated by a).
- **Primitive root:** if the order of a (mod n) is ø(n), then a is a **primitive root** of
  n. If a is a primitive root of a prime p, then its powers a, a^2, ..., a^(p−1) are
  distinct (mod p) and are a permutation of 1..p−1. Example: the primitive roots of 19
  are **2, 3, 10, 13, 14, 15**. Not all integers have primitive roots: the only integers
  with primitive roots are those of the form 2, 4, p^α and 2p^α (p any odd prime).
- **Discrete logarithm:** for a primitive root a of prime p, for any integer b (not
  divisible by p) there is a unique exponent i, 0 ≤ i ≤ p − 1, with **b ≡ a^i (mod p)**;
  i is the **discrete logarithm** of b for the base a, mod p: **i = dlog_(a,p)(b)**.
- Example: 3^x ≡ 13 (mod 17): 3^4 = 81 = 4·17 + 13, so **x = dlog_(3,17)(13) = 4**.
- **Computing discrete logarithms is believed to be hard** for large primes (the best
  known algorithms are far slower than modular exponentiation), while computing
  y = a^x mod p is easy: the one-way basis of Diffie-Hellman and ElGamal.

## Key formulas of Chapter 2 (summary)

| Concept | Formula |
|---|---|
| Division algorithm | a = q·n + r, 0 ≤ r < n |
| Euclid | gcd(a, b) = gcd(b, a mod b) |
| Bézout | a·x + b·y = gcd(a, b) |
| Inverse exists | b^−1 mod n exists ⇔ gcd(b, n) = 1 |
| Extended Euclid t column | t = t1 − q·t2; inverse = t1 mod n when r1 = 1 |
| Fermat | a^(p−1) ≡ 1 (mod p), p prime, p ∤ a |
| Euler | a^ø(n) ≡ 1 (mod n), gcd(a, n) = 1 |
| Totient | ø(p) = p − 1; ø(pq) = (p−1)(q−1); ø(p^k) = p^k − p^(k−1) |
| Miller-Rabin | n − 1 = 2^k·q; inconclusive if a^q ≡ 1 or some a^(2^j·q) ≡ −1 |
| Miller-Rabin error | < (1/4)^t after t random bases |
| CRT | x = Σ ai·Mi·(Mi^−1 mod mi) mod M |
| Discrete log | b ≡ a^i (mod p) ⇒ i = dlog_(a,p)(b) |
