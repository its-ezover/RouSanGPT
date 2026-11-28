# Cryptography Chapter 3: Classical Encryption Techniques (study notes)

RouSanGPT's own study notes for Chapter 3 of the Cryptography and Network Security
course (Stallings; Forouzan). Written in our own words; follow the lecture slides for
the professor's exact notation. Every worked example here was checked by computer.
Letters are numbered a = 0, b = 1, ..., z = 25.

## Definitions

- **Plaintext:** the original message. **Ciphertext:** the coded message.
- **Enciphering / encryption:** converting plaintext to ciphertext. **Deciphering /
  decryption:** restoring the plaintext from the ciphertext.
- **Cryptography:** the area of study of the many schemes used for encryption; such a
  scheme is a **cryptographic system** or a **cipher**.
- **Cryptanalysis:** techniques used for deciphering a message without any knowledge of
  the enciphering details ("breaking the code"). **Cryptology:** cryptography and
  cryptanalysis together.

## The symmetric cipher model

- Also called **conventional**, **secret-key** or **single-key** encryption: the only type
  of encryption in use prior to the development of public-key encryption in the 1970s;
  remains by far the most widely used of the two types.
- **Five ingredients:**
  1. **Plaintext:** the original message or data fed into the algorithm as input.
  2. **Encryption algorithm:** performs various substitutions and transformations on the
     plaintext.
  3. **Secret key:** also input to the encryption algorithm; the exact substitutions and
     transformations performed depend on the key.
  4. **Ciphertext:** the scrambled message produced as output; depends on the plaintext
     and the secret key; for a given message, two different keys produce two different
     ciphertexts.
  5. **Decryption algorithm:** the encryption algorithm run in reverse: takes the
     ciphertext and the secret key and produces the original plaintext.
- Notation: **Y = E(K, X)** and **X = D(K, Y)**, where X is the plaintext, Y the
  ciphertext, K the key, E encryption, D decryption.

## Requirements for secure use of conventional encryption

1. **A strong encryption algorithm:** the opponent should be unable to decrypt the
   ciphertext or discover the key even if in possession of a number of ciphertexts
   together with the plaintext that produced each ciphertext.
2. **The sender and receiver must have obtained copies of the secret key in a secure
   fashion and must keep the key secure.** If someone can discover the key and knows the
   algorithm, all communication using this key is readable.
- We assume it is impractical to decrypt a message on the basis of the ciphertext plus
  knowledge of the encryption/decryption algorithm: **we do not need to keep the
  algorithm secret; we need to keep only the key secret** (Kerckhoffs's principle). This
  makes symmetric encryption feasible for widespread use (low-cost chip
  implementations).
- **Characterizing cryptographic systems** along three independent dimensions: the type
  of operations used to transform plaintext to ciphertext (**substitution**,
  **transposition**, or product systems with multiple stages); the number of keys used
  (**symmetric**: single-key, secret-key, conventional; **asymmetric**: two-key,
  public-key); the way the plaintext is processed (**block cipher** or **stream cipher**).

## Cryptanalysis and brute-force attacks

- Two general approaches to attacking a conventional encryption scheme:
  - **Cryptanalysis:** relies on the nature of the algorithm plus some knowledge of the
    general characteristics of the plaintext, or some sample plaintext-ciphertext pairs;
    exploits the characteristics of the algorithm to deduce a specific plaintext or the
    key.
  - **Brute-force attack:** try every possible key on a piece of ciphertext until an
    intelligible translation into plaintext is obtained. **On average, half of all
    possible keys must be tried to achieve success.**
- If either attack succeeds in deducing the key, the effect is catastrophic: all future
  and past messages encrypted with that key are compromised.
- **Types of attacks on encrypted messages** (by what the cryptanalyst knows):

| Type of attack | Known to the cryptanalyst |
|---|---|
| Ciphertext only | encryption algorithm; ciphertext |
| Known plaintext | + one or more plaintext-ciphertext pairs formed with the secret key |
| Chosen plaintext | + plaintext messages chosen by the cryptanalyst, with their ciphertexts |
| Chosen ciphertext | + ciphertexts chosen by the cryptanalyst, with their decrypted plaintexts |
| Chosen text | chosen plaintext and chosen ciphertext together |

- **Why study brute force?** It is simple to implement; it always works in principle
  (it sets an upper bound on the attacker's effort); and the key length needed to resist
  it shows how strong a cipher must be.
- **Brute-force requirements:** to be useful, the attacker must recognize plaintext when
  it appears: if the message is plain English text, the result pops out easily; if the
  text has been compressed or is numerical data, recognition is harder.
- **Average time for exhaustive key search** (half the key space, at 10^9 and at 10^13
  decryptions per second):

| Key size (bits) | Number of keys | Time at 10^9 decryptions/s | Time at 10^13 decryptions/s |
|---|---|---|---|
| 56 (DES) | 2^56 ≈ 7.2 × 10^16 | 2^55 ns ≈ 1.125 years | 1 hour |
| 128 (AES) | 2^128 ≈ 3.4 × 10^38 | 5.3 × 10^21 years | 5.3 × 10^17 years |
| 168 (Triple DES) | 2^168 ≈ 3.7 × 10^50 | 5.8 × 10^33 years | 5.8 × 10^29 years |
| 192 (AES) | 2^192 ≈ 6.3 × 10^57 | 9.8 × 10^40 years | 9.8 × 10^36 years |
| 256 (AES) | 2^256 ≈ 1.2 × 10^77 | 1.8 × 10^60 years | 1.8 × 10^56 years |
| 26 characters (permutation) | 26! ≈ 4 × 10^26 | 6.3 × 10^9 years | 6.3 × 10^6 years |

## Encryption scheme security

- **Unconditionally secure:** no matter how much time an opponent has, it is impossible
  to decrypt the ciphertext unless the key is known: the ciphertext does not contain
  enough information to determine the corresponding plaintext uniquely. With the
  exception of the **one-time pad**, no encryption algorithm is unconditionally secure.
- **Computationally secure:** the encryption scheme is computationally secure if either
  (1) the **cost of breaking the cipher exceeds the value** of the encrypted information,
  or (2) the **time required to break the cipher exceeds the useful lifetime** of the
  information. In practice we aim for computational security, since unconditional
  security is unachievable for practical ciphers.

## Substitution techniques

- A **substitution technique** is one in which the letters of plaintext are replaced by
  other letters, or by numbers or symbols. If the plaintext is viewed as a sequence of
  bits, substitution involves replacing plaintext bit patterns with ciphertext bit
  patterns.

## The Caesar cipher

- The simplest and earliest known use of a substitution cipher, used by Julius Caesar:
  **replace each letter of the alphabet with the letter standing three places further
  down the alphabet**; the alphabet wraps around (z is followed by a).
- Example: plain: **meet me after the toga party** → cipher: **PHHW PH DIWHU WKH WRJD
  SDUWB**.
- **Algorithm:** for each plaintext letter p, substitute the ciphertext letter C:
  **C = E(3, p) = (p + 3) mod 26**. A shift may be of any amount, so the general Caesar
  algorithm is **C = E(k, p) = (p + k) mod 26**, where k takes on a value in the range 1
  to 25. Decryption: **p = D(k, C) = (C − k) mod 26**.
- **Brute-force cryptanalysis** of the Caesar cipher is easily performed: simply try all
  the **25 possible keys**. Three important characteristics enabled this: the encryption
  and decryption algorithms are known; there are only 25 keys to try; the language of the
  plaintext is known and easily recognizable.

## The affine cipher

- A generalization of the Caesar cipher: **C = (a·p + b) mod 26**, decryption
  **p = a^−1·(C − b) mod 26**.
- **Requirement:** a must be **relatively prime to 26** (so that a^−1 mod 26 exists and the
  mapping is one-to-one). Allowed values of a: 1, 3, 5, 7, 9, 11, 15, 17, 19, 21, 23, 25
  (12 values); b can be 0..25, so there are 12 × 26 = **312 keys** (311 non-trivial).
- If a is not coprime with 26 (for example a = 2), two plaintext letters map to the same
  ciphertext letter and decryption is impossible.
- **Worked example:** a = 7, b = 3, plaintext **hot** = (7, 14, 19): h → (7·7 + 3) mod 26
  = 52 mod 26 = 0 = A; o → (7·14 + 3) mod 26 = 101 mod 26 = 23 = X; t → (7·19 + 3) mod
  26 = 136 mod 26 = 6 = G. Ciphertext **AXG**. To decrypt, 7^−1 mod 26 = **15** (7 × 15
  = 105 = 4·26 + 1): A = 0 → 15·(0 − 3) = −45 mod 26 = 7 = h ✓.

## Monoalphabetic substitution ciphers

- With only 25 possible keys, the Caesar cipher is far from secure. A dramatic increase in
  the key space is achieved by allowing an **arbitrary substitution**.
- A **permutation** of a finite set of elements S is an ordered sequence of all the
  elements of S, with each element appearing exactly once. If the "cipher" line can be
  any permutation of the 26 alphabetic characters, there are **26! ≈ 4 × 10^26** possible
  keys: larger than the key space of DES by 10 orders of magnitude.
- **Counting:** the first letter can be chosen in one of 26 ways, the second in 25 ways,
  ..., giving 26 × 25 × ... × 1 = 26! permutations.
- This approach is referred to as a **monoalphabetic substitution cipher**, because a
  single cipher alphabet (mapping from plain alphabet to cipher alphabet) is used per
  message.
- **But it is easy to break**, because it reflects the frequency data of the original
  alphabet: if the cryptanalyst knows the nature of the plaintext (for example
  noncompressed English text), the cryptanalyst can exploit the **regularities of the
  language**.

## Frequency analysis of monoalphabetic ciphers

- **Relative frequency of letters in English text** (the most common, in percent):
  e 12.70, t 9.06, a 8.17, o 7.51, i 6.97, n 6.75, s 6.33, h 6.09, r 5.99, d 4.25,
  l 4.03, c 2.78, u 2.76, m 2.41, w 2.36, f 2.23, g 2.02, y 1.97, p 1.93, b 1.29,
  v 0.98, k 0.77, j 0.15, x 0.15, q 0.10, z 0.07.
- **Method:** compute the relative frequency of the letters in the ciphertext and compare
  them with the standard English distribution. The most frequent ciphertext letters are
  probably e, t, a, o; then look at **digrams** (two-letter combinations: "th" is the most
  common) and **trigrams** ("the"). Example (Stallings): in a ciphertext where P (13.33%)
  and Z (11.67%) are the most common letters, guess P = e and Z = t; the frequent digram
  ZW suggests W = h (ZW = th), and ZWP = the; working outward from these guesses fills in
  the "skeleton" of a message, then the rest.
- A more systematic approach: tables of letter, digram and trigram frequencies.
- **Countermeasure: homophones:** provide multiple substitutes ("homophones") for a single
  letter (for example e could be assigned a number of different cipher symbols, used in
  rotation or randomly). However, even with homophones, each element of plaintext affects
  only one element of ciphertext, and multiple-letter patterns (digram frequencies) still
  survive in the ciphertext, making cryptanalysis relatively straightforward.
- Two principal methods are used in substitution ciphers to lessen the extent to which
  the structure of the plaintext survives in the ciphertext: **encrypt multiple letters of
  plaintext** (Playfair, Hill), and **use multiple cipher alphabets** (polyalphabetic
  ciphers).

## The Playfair cipher

- The best-known **multiple-letter** encryption cipher: treats **digrams** in the
  plaintext as single units and translates these units into ciphertext digrams.
- **Based on a 5 × 5 matrix of letters constructed using a keyword:** fill in the letters
  of the keyword (minus duplicates) from left to right and top to bottom, then fill in the
  remainder of the matrix with the remaining letters in alphabetic order. **I and J count
  as one letter.**
- **Example matrix, keyword MONARCHY:**

```
M O N A R
C H Y B D
E F G I/J K
L P Q S T
U V W X Z
```

- **Encryption rules** (plaintext is encrypted two letters at a time):
  1. **Repeating plaintext letters that are in the same pair are separated with a filler
     letter, such as x**, so that balloon would be treated as **ba lx lo on**. (An odd
     final letter is also padded with x.)
  2. Two plaintext letters that fall in the **same row** of the matrix are each replaced
     by the letter **to the right**, with the first element of the row circularly
     following the last. For example, **ar** is encrypted as **RM**.
  3. Two plaintext letters that fall in the **same column** are each replaced by the
     letter **beneath**, with the top element of the column circularly following the last.
     For example, **mu** is encrypted as **CM**.
  4. Otherwise, each plaintext letter in a pair is replaced by the letter that lies in its
     own **row** and the **column occupied by the other** plaintext letter (the opposite
     corner of the rectangle). Thus, **hs** becomes **BP** and **ea** becomes **IM** (or JM,
     as the encipherer wishes).
- **Worked example:** balloon → ba lx lo on:
  - **ba:** same column (column 4: A, B, I, S, X): b → I (below b), a → B (below a) → **IB**
  - **lx:** rectangle: l (row 4, col 1), x (row 5, col 4) → l takes x's column: S; x takes
    l's column: U → **SU**
  - **lo:** rectangle: l (row 4, col 1), o (row 1, col 2) → l → P, o → M → **PM**
  - **on:** same row (row 1): o → N, n → A → **NA**
  - Ciphertext: **IBSUPMNA**.
- **Decryption:** reverse the rules: same row → letter to the **left**; same column →
  letter **above**; rectangle → the same corner swap.
- **Security:** a great advance over simple monoalphabetic ciphers: there are only 26
  letters but 26 × 26 = **676 digrams**, so identification of individual digrams is more
  difficult; the relative frequencies of individual letters exhibit a much greater range
  than those of digrams, making frequency analysis much more difficult. For these reasons
  it was long considered unbreakable; it was used as the standard field system by the
  British Army in World War I and still enjoyed considerable use by the US Army and other
  Allied forces during World War II. Despite this, it is relatively easy to break, because
  it still leaves much of the structure of the plaintext language intact: a few hundred
  letters of ciphertext are generally sufficient.

## The Hill cipher

- Another interesting multiletter cipher, developed by the mathematician Lester Hill in
  1929. It encrypts **m plaintext letters at a time** using linear algebra mod 26.
- **Concepts from linear algebra:** the **inverse** K^−1 of a square matrix K satisfies
  K·K^−1 = K^−1·K = I (the identity matrix). Not every matrix has an inverse; the inverse
  exists (mod 26) when the **determinant is nonzero and relatively prime to 26**.
- **Determinant (2 × 2):** for K = [[k11, k12], [k21, k22]], det K = k11·k22 − k12·k21;
  K^−1 = (det K)^−1 × [[k22, −k12], [−k21, k11]] (mod 26).
- **The Hill algorithm** (row-vector form, as in Stallings): **C = E(K, P) = P·K mod 26**
  and **P = D(K, C) = C·K^−1 mod 26 = P·K·K^−1 = P**. For m = 3:
  (c1 c2 c3) = (p1 p2 p3) · [[k11 k12 k13], [k21 k22 k23], [k31 k32 k33]] mod 26.
- **Worked example (3 × 3):** K = [[17, 17, 5], [21, 18, 21], [2, 2, 19]], plaintext
  **paymoremoney**:
  - "pay" = (15, 0, 24); (15 0 24)·K mod 26 = (17, 17, 11) = **RRL**
  - "mor" → **MWB**; "emo" → **KAS**; "ney" → **PDH**
  - Ciphertext: **RRLMWBKASPDH**.
  - K^−1 mod 26 = [[4, 9, 15], [15, 17, 6], [24, 0, 17]] (check: K·K^−1 ≡ I mod 26), and
    multiplying the ciphertext blocks by K^−1 gives back paymoremoney.
- **Worked example (2 × 2):** K = [[5, 8], [17, 3]]: det K = 5·3 − 8·17 = 15 − 136 =
  −121 ≡ **9 (mod 26)**; 9^−1 mod 26 = 3 (9 × 3 = 27 ≡ 1); K^−1 = 3 × [[3, −8], [−17, 5]]
  = [[9, −24], [−51, 15]] ≡ **[[9, 2], [1, 15]] (mod 26)**. Encrypting **hill** = (7, 8),
  (11, 11): (7 8)·K = (171, 80) ≡ (15, 2) = PC; (11 11)·K = (242, 121) ≡ (8, 17) = IR:
  ciphertext **PCIR**.
- **Note on conventions:** some books and slides use column vectors, C = K·P. The result
  differs (for the 3 × 3 example above the column form gives LNSHDLEWMTRW): always use
  the convention your slides use.
- **Strength:** the Hill cipher completely hides single-letter frequencies; using a 3 × 3
  matrix also hides two-letter frequency information; a strong defence against a
  ciphertext-only attack. **But it is easily broken with a known-plaintext attack:** with
  m plaintext-ciphertext pairs of length m (forming m × m matrices X and Y with Y = X·K),
  the key is **K = X^−1·Y** (if X is invertible).

## Polyalphabetic ciphers

- An improvement on the simple monoalphabetic technique: use **different monoalphabetic
  substitutions** as one proceeds through the plaintext message. Common features:
  1. A set of related monoalphabetic substitution rules is used.
  2. A key determines which particular rule is chosen for a given transformation.

## The Vigenère cipher

- The best known, and one of the simplest, polyalphabetic ciphers: the set of related
  monoalphabetic substitution rules consists of the **26 Caesar ciphers** with shifts of
  0 through 25; each cipher is denoted by a key letter, which is the ciphertext letter
  that substitutes for the plaintext letter a.
- **Algorithm:** with key K = k0 k1 ... k(m−1) and plaintext P = p0 p1 ... :
  **Ci = (pi + k(i mod m)) mod 26** and **pi = (Ci − k(i mod m)) mod 26**. The key is
  repeated as many times as needed to match the plaintext length.
- **Worked example:** key **deceptive**, plaintext **wearediscoveredsaveyourself**:

```
key:        deceptivedeceptivedeceptive
plaintext:  wearediscoveredsaveyourself
ciphertext: ZICVTWQNGRZGVTWAVZHCQYGLMGJ
```

- (w = 22 + d = 3 = 25 = Z; e = 4 + e = 4 = 8 = I; a = 0 + c = 2 = C; ...)
- **Strength:** there are **multiple ciphertext letters for each plaintext letter**, one
  for each unique letter of the keyword: the letter frequency information is obscured.
  But not all knowledge of the plaintext structure is lost.
- **Breaking Vigenère:** first determine the **key length** (the period): if two identical
  sequences of plaintext letters occur at a distance that is a multiple of the keyword
  length, they produce identical ciphertext sequences (**Kasiski method**: look for
  repeated ciphertext sequences and the distances between them; the key length divides
  those distances). In the example, the two occurrences of "VTW" are 9 letters apart: a
  key length of 9 (or 3) is likely. Then each "column" (every 9th letter) is a Caesar
  cipher, broken by frequency analysis.

## The autokey cipher

- The periodic nature of the keyword can be eliminated by using a **nonrepeating keyword
  that is as long as the message** itself. Vigenère proposed the **autokey system**: a
  keyword is concatenated with the plaintext itself to provide a running key.
- Example: key **deceptive**, plaintext wearediscoveredsaveyourself:

```
key:        deceptivewearediscoveredsav
plaintext:  wearediscoveredsaveyourself
ciphertext: ZICVTWQNGKZEIIGASXSTSLVVWLA
```

- Even this scheme is vulnerable to cryptanalysis: because the key and the plaintext
  share the same frequency distribution of letters, a statistical technique can be
  applied (for example, e enciphered by e is expected with probability 0.127² ≈ 0.016).

## The Vernam cipher and the one-time pad

- **Vernam cipher (1918):** works on binary data (bits) rather than letters:
  **ci = pi ⊕ ki**, and since XOR is its own inverse, **pi = ci ⊕ ki**. The keystream is
  a long, nonrepeating (in Vernam's version, a long but eventually repeating loop) sequence
  of bits.
- Example: plaintext bits 10110011, key bits 01101001: ciphertext = 10110011 ⊕ 01101001 =
  **11011010**; XORing the ciphertext with the same key gives back 10110011.
- **One-time pad (Mauborgne's improvement):** use a **random key that is as long as the
  message**, so that the key need not be repeated; the key is used to encrypt and decrypt
  a single message, and then is discarded. Each new message requires a new key of the same
  length as the new message.
- **The one-time pad offers complete security (it is unconditionally secure):** it
  produces random output that bears no statistical relationship to the plaintext; for any
  ciphertext, any plaintext of the same length is equally possible (given a suitable key),
  so the cryptanalyst has no way to choose the right one.
- **Two fundamental difficulties:** (1) the practical problem of **making large quantities
  of random keys**; (2) even more daunting, the problem of **key distribution and
  protection**: for every message to be sent, a key of equal length is needed by both
  sender and receiver. Because of these difficulties, the one-time pad is of limited
  utility, useful primarily for low-bandwidth channels requiring very high security.

## Transposition techniques

- A very different kind of mapping is achieved by performing some sort of **permutation
  on the plaintext letters**: the letters stay the same, only their positions change. A
  pure transposition cipher is easily recognized because it has the **same letter
  frequencies as the original plaintext**.

## The rail fence cipher

- The simplest transposition cipher: the plaintext is written down as a sequence of
  diagonals and then read off as a sequence of rows.
- **Worked example (depth 2):** meet me after the toga party:

```
m e m a t r h t g p r y
 e t e f e t e o a a t
```

- Ciphertext: **MEMATRHTGPRYETEFETEOAAT** (the first row, then the second row).
- Trivial to cryptanalyze (try a few depths).

## Row transposition

- A more complex scheme: write the message in a rectangle, **row by row**, and read the
  message off **column by column**, but permute the order of the columns; the order of the
  columns then becomes the key.
- **Worked example:** key **4312567**, plaintext **attackpostponeduntiltwoamxyz** (padded
  with xyz to fill the rectangle):

```
Key:        4 3 1 2 5 6 7
Plaintext:  a t t a c k p
            o s t p o n e
            d u n t i l t
            w o a m x y z
```

- Read the column numbered 1 first (t t n a), then column 2 (a p t m), column 3 (t s u o),
  column 4 (a o d w), column 5 (c o i x), column 6 (k n l y), column 7 (p e t z):
- Ciphertext: **TTNAAPTMTSUOAODWCOIXKNLYPETZ**.
- **Cryptanalysis:** a pure transposition cipher is easily recognized (same letter
  frequencies as the plaintext); for the row transposition, laying out the ciphertext in a
  matrix and playing around with column positions helps; digram and trigram frequency
  tables are useful.
- **Double transposition:** performing more than one stage of transposition makes it
  significantly more secure: the result is a more complex permutation that is not easily
  reconstructed. Encrypting the ciphertext above again with the same key gives
  NSCYAUOPTTWLTMDNAOIEPAXTTOKZ.

## Rotor machines and steganography (brief)

- **Rotor machines** (for example the German Enigma and the Japanese Purple in World War
  II): multiple stages of encryption; each rotor is a cylinder with 26 input pins and 26
  output pins with internal wiring implementing a monoalphabetic substitution; after each
  input key is depressed, the rotor rotates one position, so the substitution changes for
  each letter. With 3 rotors there are 26³ = 17,576 different substitution alphabets used
  before the system repeats.
- **Steganography:** conceals the **existence** of the message (for example character
  marking, invisible ink, pin punctures, typewriter correction ribbon, hiding data in the
  least significant bits of image pixels). Disadvantage: a lot of overhead to hide a
  relatively few bits of information; once the system is discovered, it becomes virtually
  worthless. Encryption, by contrast, renders the message unintelligible.

## Key points of Chapter 3 (summary)

| Cipher | Encryption | Key space / weakness |
|---|---|---|
| Caesar | C = (p + k) mod 26 | 25 keys: brute force |
| Affine | C = (a·p + b) mod 26, gcd(a, 26) = 1 | 312 keys: brute force, frequencies |
| Monoalphabetic | arbitrary permutation | 26! ≈ 4 × 10^26: frequency analysis |
| Playfair | digrams in a 5 × 5 keyword square | 676 digrams: still breakable with a few hundred letters |
| Hill | C = P·K mod 26 | hides frequencies; known plaintext: K = X^−1·Y |
| Vigenère | Ci = (pi + k(i mod m)) mod 26 | Kasiski finds the key length, then Caesar per column |
| Autokey | key = keyword + plaintext | statistical attack |
| One-time pad | ci = pi ⊕ ki, random key as long as the message, used once | unconditionally secure; key generation and distribution problems |
| Rail fence | write diagonals, read rows | try the few depths |
| Row transposition | write rows, read columns in key order | same letter frequencies as plaintext |
