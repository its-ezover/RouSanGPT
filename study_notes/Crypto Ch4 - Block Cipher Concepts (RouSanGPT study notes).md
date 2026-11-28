# Cryptography Chapter 4: Modern Block Cipher Concepts (study notes)

RouSanGPT's own study notes for Chapter 4 of the Cryptography and Network Security
course (Stallings; Forouzan). Written in our own words; follow the lecture slides for
the professor's exact notation. Every worked example here was checked by computer.

## Modern cryptography: traditional versus modern ciphers

- Traditional (classical) ciphers are **character-oriented**: they substitute or transpose
  letters. Modern symmetric-key ciphers are **bit-oriented**: they operate on blocks or
  streams of bits, so that any kind of data (text, images, audio, video) can be encrypted.
- Modern ciphers combine the classical ideas (substitution, transposition) in many rounds,
  with keys long enough to defeat brute force.

## Stream ciphers

- A **stream cipher** encrypts a digital data stream **one bit or one byte at a time**.
- Examples: the autokeyed **Vigenère cipher** and the **Vernam cipher / one-time pad**.
- In the ideal case, a one-time-pad version of the Vernam cipher would be used, in which
  the keystream (ki) is as long as the plaintext bit stream (pi). If the keystream is
  random, this cipher is unbreakable by any means other than acquiring the keystream; but
  the keystream must be provided to both users in advance via some independent and secure
  channel, which introduces insurmountable logistical problems if the intended data
  traffic is very large.
- Practical stream ciphers therefore use a **bit-stream generator**: an algorithmically
  generated keystream from a short key: **ci = pi ⊕ ki** (encryption) and **pi = ci ⊕ ki**
  (decryption), where both users share only the generating key, and each can produce the
  keystream.

## Block ciphers

- A **block of plaintext is treated as a whole** and used to produce a ciphertext block of
  **equal length**.
- Typically, a block size of **64 or 128 bits** is used.
- As with a stream cipher, the two users share a symmetric encryption key.
- Using some of the modes of operation, a block cipher can be used to achieve the same
  effect as a stream cipher.
- Far more effort has gone into analyzing block ciphers; in general they seem applicable
  to a broader range of applications than stream ciphers. The vast majority of
  network-based symmetric cryptographic applications make use of block ciphers.

## Motivation for the Feistel cipher structure: the ideal block cipher

- A block cipher operates on a plaintext block of **n bits** to produce a ciphertext block
  of n bits. There are **2^n possible different plaintext blocks** and, for the encryption
  to be reversible (so decryption is possible), each must produce a **unique** ciphertext
  block: such a transformation is called **reversible**, or **nonsingular**.
- Example (n = 2): a reversible mapping 00 → 11, 01 → 10, 10 → 00, 11 → 01; an
  irreversible mapping would send two different plaintexts (for example 00 and 01) to the
  same ciphertext, so the ciphertext could not be uniquely decrypted.
- **The ideal block cipher:** allows the **maximum number of possible encryption
  mappings** from the plaintext block: for an n-bit block there are **2^n!** different
  reversible mappings (permutations).
  - Example for n = 4: a 4-bit input produces one of 16 possible input states, which is
    mapped by the substitution cipher into a unique one of 16 possible output states.
    The encryption and decryption mappings can be defined by a tabulation (the table is
    the key).
- **The problem with the ideal block cipher:**
  - If a small block size, such as n = 4, is used, then the system is equivalent to a
    classical substitution cipher: vulnerable to a statistical analysis of the plaintext
    (not because of the substitution itself, but because of the small block size).
  - If n is sufficiently large and an arbitrary reversible substitution between plaintext
    and ciphertext is allowed, then the statistical characteristics of the source
    plaintext are masked to such an extent that this type of cryptanalysis is infeasible.
  - **But it is not practical:** the "key" is the mapping itself, and it requires
    **n × 2^n bits**. For n = 4, the required key length is 4 × 16 = **64 bits**. For
    n = 64, the required key length is 64 × 2^64 = 2^70 ≈ **10^21 bits**.
- In general, for an n-bit general substitution block cipher, the size of the key is
  n × 2^n. For a 64-bit block, which is a desirable length to thwart statistical attacks,
  the required key length is 64 × 2^64 = 2^70 ≈ 10^21 bits: impossible to handle.
- **Feistel's insight:** approximate the ideal block cipher system for large n, built up
  out of components that are easily realizable: a **product cipher** with a key of k bits
  (much smaller than n × 2^n) that selects only **2^k of the 2^n! possible mappings**.

## Product ciphers: Shannon's confusion and diffusion

- **Product cipher:** the execution of two or more simple ciphers in sequence in such a
  way that the final result or product is cryptographically stronger than any of the
  component ciphers. Modern block ciphers are product ciphers.
- **Claude Shannon (1945, 1949)** introduced the concepts of **diffusion** and
  **confusion**, to thwart cryptanalysis based on statistical analysis:
  - **Diffusion:** the statistical structure of the plaintext is **dissipated into
    long-range statistics of the ciphertext**. This is achieved by having **each
    plaintext digit affect the value of many ciphertext digits**; generally, this is
    equivalent to having each ciphertext digit be affected by many plaintext digits. In a
    binary block cipher, diffusion is achieved by repeatedly performing some
    **permutation** on the data followed by applying a function to that permutation.
    Diffusion seeks to make the statistical **relationship between the plaintext and
    ciphertext** as complex as possible, in order to thwart attempts to deduce the key.
  - **Confusion:** seeks to make the **relationship between the statistics of the
    ciphertext and the value of the encryption key** as complex as possible, again to
    thwart attempts to discover the key. Even if the attacker can get some handle on the
    statistics of the ciphertext, the way in which the key was used to produce that
    ciphertext is so complex as to make it difficult to deduce the key. This is achieved
    by the use of a **complex substitution** algorithm.
- **Example of diffusion (Stallings):** encrypt a message M = m1, m2, m3, ... of characters
  with an averaging operation yn = (Σ i=1..k of m(n+i)) mod 26: adding k successive letters
  to get a ciphertext letter yn. The letter frequencies in the ciphertext will be more
  nearly equal than in the plaintext; the digram frequencies will also be more nearly
  equal, and so on.
- **Substitution-permutation network (SPN):** Feistel proposed alternating substitutions
  and permutations (Shannon's idea): **substitution:** each plaintext element or group of
  elements is uniquely replaced by a corresponding ciphertext element or group of
  elements; **permutation:** a sequence of plaintext elements is replaced by a permutation
  of that sequence (no elements are added, deleted or replaced; the order changes).

## The Feistel cipher structure

- The input to the encryption algorithm is a plaintext block of length **2w bits** and a
  key K. The plaintext block is divided into two halves, **L0** and **R0**.
- The two halves of the data pass through **n rounds** of processing and then combine to
  produce the ciphertext block. Each round i has as inputs L(i−1) and R(i−1), derived
  from the previous round, as well as a **subkey Ki**, derived from the overall K. In
  general, the subkeys Ki are different from K and from each other.
- All rounds have the same structure:
  - a **substitution** is performed on the left half of the data: apply a **round
    function F** to the right half of the data and then take the exclusive-OR (XOR) of the
    output of that function and the left half of the data.
  - the round function F has the same general structure for each round but is
    parameterized by the round subkey Ki.
  - following this substitution, a **permutation** is performed that consists of the
    **interchange of the two halves** of the data.
- **Round equations:**
  - **L(i) = R(i−1)**
  - **R(i) = L(i−1) ⊕ F(R(i−1), K(i))**
- After the last round, the two halves are swapped once more (or equivalently, the final
  round omits the swap), so the ciphertext is (R(n), L(n)).
- This structure is a particular form of the substitution-permutation network (SPN)
  proposed by Shannon.

## Feistel decryption

- **The process of decryption with a Feistel cipher is essentially the same as the
  encryption process.** The rule: use the ciphertext as input to the algorithm, but use
  the subkeys Ki **in reverse order**: Kn in the first round, K(n−1) in the second round,
  and so on, until K1 is used in the last round.
- **This is a nice feature, because it means we need not implement two different
  algorithms** (one for encryption and one for decryption).
- **Why it works:** in decryption round 1, the input is (R(n), L(n)) after the swap, i.e.
  the left half is R(n) = L(n−1) ⊕ F(R(n−1), Kn) and the right half is L(n) = R(n−1).
  Computing left ⊕ F(right, Kn) = [L(n−1) ⊕ F(R(n−1), Kn)] ⊕ F(R(n−1), Kn) = L(n−1),
  because **x ⊕ y ⊕ y = x**. So each decryption round undoes one encryption round, and
  **F never needs to be inverted** (F does not need to be reversible).

## Feistel cipher: a worked example

- Toy parameters: 8-bit block (two 4-bit halves), 2 rounds, round function
  F(R, K) = R ⊕ K (a deliberately weak F, only to show the structure), subkeys
  K1 = 1100, K2 = 0011, plaintext L0 = 1011, R0 = 0110.
- **Round 1:** L1 = R0 = 0110; R1 = L0 ⊕ F(R0, K1) = 1011 ⊕ (0110 ⊕ 1100) = 1011 ⊕ 1010
  = **0001**.
- **Round 2:** L2 = R1 = 0001; R2 = L1 ⊕ F(R1, K2) = 0110 ⊕ (0001 ⊕ 0011) = 0110 ⊕ 0010
  = **0100**.
- **Final swap:** ciphertext = (R2, L2) = **0100 0001**.
- **Decryption** with the same algorithm and subkeys in reverse order (K2, then K1),
  starting from 0100 0001, gives back **1011 0110**: the plaintext.

## Feistel cipher design features

- **Block size:** larger block sizes mean greater security (all other things being equal)
  but reduced encryption/decryption speed for a given algorithm. The greater security is
  achieved by greater diffusion. Traditionally, a block size of **64 bits** has been
  considered a reasonable tradeoff; nearly universal in block cipher design. The newer
  AES uses a **128-bit** block size.
- **Key size:** larger key size means greater security but may decrease
  encryption/decryption speed. The greater security is achieved by greater resistance to
  brute-force attacks and greater confusion. Key sizes of 64 bits or less are now widely
  considered to be inadequate, and **128 bits** has become a common size.
- **Number of rounds:** the essence of the Feistel cipher is that a single round offers
  inadequate security but that multiple rounds offer increasing security. A typical size
  is **16 rounds**.
- **Subkey generation algorithm:** greater complexity in this algorithm should lead to
  greater difficulty of cryptanalysis.
- **Round function F:** again, greater complexity generally means greater resistance to
  cryptanalysis.
- Two other considerations:
  - **Fast software encryption/decryption:** in many cases encryption is embedded in
    applications or utility functions in such a way as to preclude a hardware
    implementation; accordingly, the speed of execution of the algorithm becomes a
    concern.
  - **Ease of analysis:** although we would like to make our algorithm as difficult as
    possible to cryptanalyze, there is great benefit in making the algorithm easy to
    analyze: if the algorithm can be concisely and clearly explained, it is easier to
    analyze it for cryptanalytic vulnerabilities and therefore develop a higher level of
    assurance as to its strength.

## The Data Encryption Standard (DES): overview

- Issued in 1977 by the National Bureau of Standards (now NIST) as Federal Information
  Processing Standard 46 (FIPS PUB 46); the most widely used encryption scheme until the
  introduction of AES in 2001. The algorithm itself is referred to as the Data Encryption
  Algorithm (DEA).
- **Parameters:** data encrypted in **64-bit blocks** using a **56-bit key** (the key is
  given as 64 bits, of which every 8th bit is a parity bit and ignored); the algorithm
  transforms 64-bit input in a series of steps into a 64-bit output; the same steps, with
  the same key, are used to reverse the encryption. **16 rounds**, each using a **48-bit
  subkey** derived from the 56-bit key.
- **Structure:** an **initial permutation (IP)** of the 64 bits; 16 Feistel rounds; a 32-bit
  swap; the **inverse initial permutation (IP^−1)**.
- **The DES round function F(R, K)** on the 32-bit right half:
  1. **Expansion E:** expand R from 32 bits to 48 bits (some bits are duplicated).
  2. XOR the result with the 48-bit subkey Ki.
  3. **S-boxes:** pass the 48 bits through **8 S-boxes**, each mapping **6 input bits to 4
     output bits** (the outer two bits select a row, the inner four bits a column of a
     4 × 16 table): 48 bits in, 32 bits out. The S-boxes are the only non-linear part of
     DES and provide its confusion.
  4. **Permutation P** of the 32 bits (diffusion).
- **Key schedule:** the 56 key bits are split into two 28-bit halves; in each round both
  halves are rotated left by 1 or 2 bits, and a permuted choice (PC-2) selects 48 bits as
  the round subkey.
- **Decryption:** as with any Feistel cipher, use the same algorithm with the subkeys
  applied in reverse order (K16 first).

## The avalanche effect

- A desirable property of any encryption algorithm: **a small change in either the
  plaintext or the key should produce a significant change in the ciphertext**. In
  particular, a change in **one bit** of the plaintext or one bit of the key should
  produce a change in **many bits** (ideally about half) of the ciphertext.
- If the change were small, this might provide a way to reduce the size of the plaintext
  or key space to be searched.
- DES exhibits a strong avalanche effect: after only a few rounds, changing one plaintext
  bit (or one key bit) changes about 32 of the 64 ciphertext bits.

## The strength of DES

- **Key size:** with a key length of 56 bits there are 2^56 ≈ 7.2 × 10^16 possible keys:
  a brute-force attack appears impractical at first sight (at one encryption per
  microsecond, more than a thousand years), but special hardware broke it: in 1998 the
  Electronic Frontier Foundation's "DES cracker" machine (under $250,000) broke a DES
  challenge in **less than three days**; today it can be done much faster. **DES is no
  longer considered secure**; Triple DES (3DES, with 112 or 168 effective key bits) and
  then **AES** replaced it.
- **The nature of the algorithm:** concern about the design criteria of the S-boxes
  (which were classified); despite this, no fatal weakness in the S-boxes has been
  publicly discovered.
- **Timing attacks:** information about the key or the plaintext is obtained by observing
  how long it takes a given implementation to perform decryptions on various ciphertexts.
- **Cryptanalysis:** **differential cryptanalysis** (studies how differences in plaintext
  pairs propagate through the rounds; for DES it needs about 2^47 chosen plaintexts) and
  **linear cryptanalysis** (finds linear approximations of the cipher; about 2^43 known
  plaintexts for DES). Both are more efficient than brute force in theory but need
  impractically many plaintext-ciphertext pairs.

## Block cipher design principles (summary)

- **Number of rounds:** the greater the number of rounds, the more difficult it is to
  perform cryptanalysis, even for a relatively weak F. The criterion: the number of
  rounds should be chosen so that known cryptanalytic efforts require greater effort than
  a simple brute-force key search attack.
- **Design of the function F:** the heart of a Feistel block cipher; it must be
  **non-linear** (the more non-linear, the more difficult any type of cryptanalysis);
  it should have good avalanche properties (the **strict avalanche criterion (SAC):** any
  output bit j of an S-box should change with probability 1/2 when any single input bit i
  is inverted); the **bit independence criterion (BIC):** output bits j and k should change
  independently when any single input bit i is inverted.
- **S-box design:** larger S-boxes are, by and large, more resistant to differential and
  linear cryptanalysis, but harder to design; S-boxes can be chosen randomly, randomly
  with testing, human-made, or math-made.
- **Key schedule algorithm:** select subkeys to maximize the difficulty of deducing
  individual subkeys and the difficulty of working back to the main key; the key schedule
  should guarantee key/ciphertext SAC and BIC.

## Key points of Chapter 4 (summary)

| Concept | Remember |
|---|---|
| Stream cipher | one bit/byte at a time: ci = pi ⊕ ki |
| Block cipher | n-bit block → n-bit block (64 or 128 bits) |
| Ideal block cipher | 2^n! mappings; key of n × 2^n bits (64 bits for n = 4; ≈ 10^21 bits for n = 64) |
| Diffusion | each plaintext bit affects many ciphertext bits (permutations) |
| Confusion | complex relation between key and ciphertext (substitutions, S-boxes) |
| Feistel round | L(i) = R(i−1); R(i) = L(i−1) ⊕ F(R(i−1), Ki) |
| Feistel decryption | same algorithm, subkeys in reverse order; F need not be invertible |
| Feistel design choices | block size, key size, rounds, subkey generation, F, speed, ease of analysis |
| DES | 64-bit block, 56-bit key, 16 rounds, 48-bit subkeys, 8 S-boxes (6 → 4 bits) |
| Avalanche effect | 1 changed input bit changes about half of the output bits |
