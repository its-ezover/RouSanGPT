# Cryptography, chapters 6-9 (course slides)

## AES: history and structure  (aes_structure, section 6.1)

**1. How AES was chosen** _(course_slide Ch06-AES.pdf #2)_  
Bullets: NIST call: 1997 · Rijndael selected: 2000 · FIPS PUB 197: 2001

NIST issued a call for a standard cipher in 1997, open internationally. 15 of 21 candidates were accepted, and a shortlist of 5 was selected: MARS, RC6, Rijndael, Serpent and Twofish. Rijndael, from Belgium, was selected as the AES in October 2000, and it was issued as the FIPS PUB 197 standard in November 2001. AES is a symmetric block cipher intended to replace DES.

**2. The Rijndael cipher** _(course_slide Ch06-AES.pdf #5)_  
Bullets: 128/192/256-bit keys, 128-bit data · Not a Feistel cipher · 4 columns of 4 bytes

Rijndael was designed by Rijmen and Daemen in Belgium. It has 128, 192 or 256-bit keys and 128-bit data. It is an iterative cipher rather than a Feistel cipher: it processes the data as a block of 4 columns of 4 bytes, and operates on the entire data block in every round. It was designed for resistance against known attacks, speed and code compactness on many CPUs, and design simplicity, and it is stronger and faster than triple-DES.

**3. The state and the key** _(course_slide Ch06-AES.pdf #8)_  
Bullets: State: 4 x 4 bytes · AES-128, AES-192, AES-256 · Round keys: 128 bits

The cipher takes a plaintext block of 128 bits, or 16 bytes, depicted as a 4 by 4 square matrix of bytes called the State array. The key length can be 16, 24 or 32 bytes, 128, 192 or 256 bits, and the algorithm is called AES-128, AES-192 or AES-256 depending on the key length. However, the round keys are always 128 bits.

**4. Rounds and transformations** _(course_slide Ch06-AES.pdf #12)_  
Bullets: SubBytes, ShiftRows, MixColumns, AddRoundKey · Final round: three steps · Initial AddRoundKey

The cipher consists of N rounds, where the number of rounds depends on the key length. The first N minus 1 rounds consist of four distinct transformation functions: SubBytes, ShiftRows, MixColumns and AddRoundKey. The final round contains only three transformations, and there is an initial single transformation, AddRoundKey, before the first round.

**5. Why it decrypts** _(course_slide Ch06-AES.pdf #15)_  
Bullets: Every stage reversible · Expanded key in reverse order · Only AddRoundKey uses the key

Each stage is easily reversible, and XOR is self-reversible for AddRoundKey, so it is easy to verify that decryption recovers the plaintext. The decryption algorithm uses the expanded key in reverse order. AddRoundKey by itself would not be enough, and the other three stages together provide confusion, diffusion and nonlinearity, but by themselves would provide no security, because they do not use the key.

**6. Summary: the structure of AES** _(none)_  
Bullets: 

AES, the Rijndael cipher, encrypts 128-bit blocks held as a 4 by 4 State of bytes. After an initial AddRoundKey, each round applies SubBytes, ShiftRows, MixColumns and AddRoundKey, the last round skipping MixColumns. It is not a Feistel cipher: decryption inverts each stage and uses the round keys in reverse.

_Predict (before scene 2):_ Is AES a Feistel cipher like DES? → No: AES processes the whole State in every round, with no halves.  
_Pause and think:_ Which of the four AES stages uses the key? → Only AddRoundKey.

## AES SubBytes and the S-box  (aes_subbytes, section 6.2)

**1. SubBytes** _(course_slide Ch06-AES.pdf #17)_  
Bullets: Left 4 bits: row · Right 4 bits: column · Non-linear: multiplicative inverse

Substitute bytes, SubBytes, is a lookup table, or a mathematical computation. Each byte is mapped to a different byte: the leftmost 4 bits of the byte are used as a row value and the rightmost 4 bits as a column value, which index into the S-box. The transformation is non-linear, because it uses the multiplicative inverse, and has low correlation between input and output bits.

**2. How the S-box is built** _(course_slide Ch06-AES.pdf #19)_  
Bullets: Start with yx at row y, column x · Inverse in GF(2^8) · Then the affine transformation

To construct the S-box mathematically, initialize it with the byte values in ascending sequence, row by row, so the byte at row y and column x holds yx. Map each byte to its multiplicative inverse in the finite field GF(2^8); the value 00 is mapped to itself. Then apply an affine transformation to each bit of the result.

**3. SubBytes of 95** _(anim_explainer:aes_subbytes ['95'])_  
Bullets: S-box index: 9, 5 · Inverse: 8A · S-box: 2A

The figure follows the byte 95 through SubBytes. Its left digit, 9, and its right digit, 5, index the S-box. Mathematically, the inverse of 95 in GF(2^8) is 8A, and the affine transformation turns it into 2A, the value in the table.

**4. Summary: AES SubBytes** _(none)_  
Bullets: 

SubBytes replaces every byte of the State through the S-box: the byte's left digit picks the row and the right digit the column. Each entry is the byte's inverse in GF(2^8) followed by an affine transformation, which makes the step non-linear.

_Predict (before scene 3):_ Which digits of the byte 95 does SubBytes use to index the S-box? → The left digit 9 and the right digit 5 of 95 index the S-box.  
_Pause and think:_ What makes AES SubBytes non-linear? → The multiplicative inverse in GF(2^8).

## AES ShiftRows  (aes_shiftrows, section 6.3)

**1. ShiftRows** _(course_slide Ch06-AES.pdf #20)_  
Bullets: Row 1: no change · Rows 2, 3, 4: shift 1, 2, 3 · Inverse: shift right

ShiftRows shifts the rows of the State. The first row is not changed, the second row is shifted by 1, the third row by 2 and the fourth row by 3, as a circular shift left in the forward operation. In the slide's example, 43 5a 31 37, shifted by 1, becomes 5a 31 37 43. For the inverse operation, InvShiftRows, the shifting is to the right.

**2. ShiftRows on the State** _(anim_explainer:aes_shiftrows)_  
Bullets: Rotate left by row number · Bytes move between columns

The figure shows the State's rows before and after ShiftRows: the first row stays, and the second, third and fourth rows rotate left by one, two and three bytes. Since the State is processed by columns, this step permutes bytes between the columns.

**3. Why ShiftRows matters** _(course_slide Ch06-AES.pdf #21)_  
Bullets: State: four 4-byte columns · Round key applied by column · Each byte moves to another column

ShiftRows is more substantial than it may first appear. The State, as well as the cipher input and output, is treated as an array of four 4-byte columns; on encryption, the first 4 bytes of the plaintext are copied to the first column of State, and so on, and the round key is applied column by column. So a row shift moves an individual byte from one column to another, which is a linear distance of a multiple of 4 bytes, and it spreads each column's bytes across four different columns.

**4. Summary: AES ShiftRows** _(none)_  
Bullets: 

ShiftRows rotates the second, third and fourth rows of the State left by one, two and three bytes, and the inverse rotates right. Because the State is handled column by column, this moves bytes between columns, so that MixColumns mixes bytes from different columns in the next round.

_Predict (before scene 1):_ In AES ShiftRows, by how many bytes is the fourth row of the State shifted? → By 3, circularly to the left.  
_Pause and think:_ Which direction does the inverse of AES ShiftRows shift the rows? → To the right.

## AES MixColumns  (aes_mixcolumns, section 6.4)

**1. MixColumns** _(course_slide Ch06-AES.pdf #22)_  
Bullets: One column at a time · Each byte depends on all four

MixColumns operates on each column individually. Each byte of a column is mapped into a new value that is a function of all four bytes in that column.

**2. The constant matrix** _(course_slide Ch06-AES.pdf #23)_  
Bullets: Constant matrix times the column · Add: XOR · Multiply: in GF(2^8)

The MixColumns transformation on a single column of State can be expressed as a matrix multiplication: the column is multiplied by a constant matrix whose rows are 02 03 01 01, 01 02 03 01, 01 01 02 03 and 03 01 01 02. The additions are XORs and the multiplications are in GF(2^8), with the AES polynomial. InvMixColumns uses a different constant matrix.

**3. Mixing the column 87 6E 46 A6** _(anim_explainer:aes_mixcolumns ['87 6E 46 A6'])_  
Bullets: Coefficients 02 03 01 01 · Terms XORed · New column: 47 37 94 ED

The figure mixes the column 87 6E 46 A6. For the first output byte, the coefficients 02 03 01 01 multiply the four bytes, 02 times the first, 03 times the second, and the last two unchanged, and the four terms are XORed. Multiplying by 02 is a shift with a conditional XOR with 1B, and multiplying by 03 adds the byte itself. The new column is 47 37 94 ED.

**4. Why MixColumns** _(course_slide Ch06-AES.pdf #26)_  
Bullets: Maximal distance code · Good mixing in each column · With ShiftRows: full diffusion

The coefficients of the matrix are based on a linear code with maximal distance between code words, which ensures a good mixing among the bytes of each column. The MixColumns transformation combined with the ShiftRows transformation ensures that, after a few rounds, all output bits depend on all input bits.

**5. Summary: AES MixColumns** _(none)_  
Bullets: 

MixColumns multiplies each State column by a constant matrix in GF(2^8), so every output byte depends on all four bytes of its column. Together with ShiftRows, which moves bytes between columns, it spreads every input bit over the whole block within a few rounds.

_Predict (before scene 3):_ In AES MixColumns, what is the first new byte of the column 87 6E 46 A6? → 47.  
_Pause and think:_ Which AES transformation combines with MixColumns so that all output bits depend on all input bits? → ShiftRows.

## AES AddRoundKey and key expansion  (aes_addroundkey_key_expansion, section 6.5)

**1. AddRoundKey** _(course_slide Ch06-AES.pdf #27)_  
Bullets: State XOR round key · Column with one key word · Simple, touches every bit

In AddRoundKey, the 128 bits of State are bitwise XORed with the 128 bits of the round key. The operation is viewed as a columnwise operation between the 4 bytes of a State column and one word of the round key, and can also be viewed as a byte-level operation. It is as simple as possible and affects every bit of State; the complexity of the round key expansion, plus the complexity of the other stages, ensures security.

**2. Key expansion** _(course_slide Ch06-AES.pdf #29)_  
Bullets: Input: a 16-byte key · 44 words out · Initial key plus 10 rounds

AES key expansion takes as input a four-word, 16-byte key and produces a linear array of 44 words, 176 bytes, in the case of a 128-bit key. This is sufficient to provide a four-word round key for the initial AddRoundKey stage and each of the 10 rounds of the cipher. The key is copied into the first four words of the expanded key, and the remainder is filled in four words at a time.

**3. The function g** _(course_slide Ch06-AES.pdf #31)_  
Bullets: w[i] = w[i - 1] XOR w[i - 4] · g: RotWord, SubWord, Rcon

Each added word w[i] depends on the immediately preceding word, w[i minus 1], and the word four positions back, w[i minus 4]: they are XORed. For a word whose position is a multiple of 4, a more complex function g is applied to w[i minus 1] first. g consists of three subfunctions. RotWord performs a one-byte circular left shift on a word, so B0, B1, B2, B3 becomes B1, B2, B3, B0. SubWord performs a byte substitution on each byte of its input word, using the S-box. And the result of steps 1 and 2 is XORed with a round constant, Rcon[j].

**4. Expanding a key** _(anim_explainer:aes_key_expansion)_  
Bullets: w[0..3] = the key · g every fourth word

The figure runs AES key expansion. The first four words, w[0] to w[3], are the key itself. Each next word XORs the word before it with the word four back, and every fourth word first passes the previous word through g: RotWord, SubWord and the round constant Rcon.

**5. Why this design** _(course_slide Ch06-AES.pdf #32)_  
Bullets: Resists known attacks · Rcon breaks the symmetry · Partial key reveals little

The Rijndael developers designed the key expansion algorithm to be resistant to known cryptanalytic attacks. The round-dependent round constant eliminates the symmetry between the ways in which round keys are generated in different rounds. Knowledge of a part of the cipher key or round key does not enable calculation of many other round-key bits.

**6. Summary: AddRoundKey and key expansion** _(none)_  
Bullets: 

AddRoundKey XORs the State with a 128-bit round key, the only step that uses the key. Key expansion stretches a 16-byte key into 44 words, XORing each word with the one four back and passing every fourth through g, so each round gets a different key.

_Predict (before scene 2):_ How many words does AES key expansion produce from a 128-bit key? → 44 words: four for the initial AddRoundKey and four for each of the 10 rounds.  
_Pause and think:_ What are the three steps of the AES key expansion function g? → RotWord, SubWord, and XOR with the round constant Rcon.

## Modes of operation: ECB and CBC  (ecb_cbc, section 7.1)

**1. Why modes of operation** _(course_slide Ch07-Modes o #2)_  
Bullets: Break the message into blocks · Same key: security issues · Five NIST modes

A block cipher takes a fixed-length block of text of b bits and a key, and produces a b-bit block of ciphertext. To encrypt a large message, we break it into smaller pieces and encrypt each piece. But when a message of multiple blocks is encrypted using the same key, a number of security issues arise. A mode of operation adapts the block cipher to such an application, and NIST defines five modes.

**2. Electronic codebook** _(course_slide Ch07-Modes o #5)_  
Bullets: Each block encrypted alone · Same key for every block · Same block, same ciphertext

The simplest mode is the electronic codebook, ECB, mode. The message is broken into b-bit blocks, padding the last block if necessary, and each block of plaintext is encrypted using the same key: C_i = E(K, P_i). Decryption is done one block at a time with the same key. The term codebook is used because, for a given key, there is a unique ciphertext for every b-bit block of plaintext.

**3. The weakness of ECB** _(course_slide Ch07-Modes o #7)_  
Bullets: Structured messages leak · Known plaintext pairs · Repeated blocks visible

For lengthy messages, the ECB mode may not be secure. If the message is highly structured, a cryptanalyst may exploit these regularities: if it is known that the message always starts out with certain predefined fields, the cryptanalyst may have a number of known plaintext and ciphertext pairs to work with, and repeated blocks show up as repeated ciphertext.

**4. Cipher block chaining** _(course_slide Ch07-Modes o #9)_  
Bullets: XOR with the previous ciphertext · IV for the first block · Repeats hidden

Cipher block chaining, CBC, makes the same plaintext block, if repeated, produce different ciphertext blocks. The input to the encryption algorithm is the XOR of the current plaintext block and the preceding ciphertext block, and the same key is used for each block. So repeating patterns are not exposed, and a ciphertext block depends on all blocks before it. An initialization vector, IV, is XORed with the first block; it must be known to both sender and receiver, but unpredictable by a third party.

**5. CBC block by block** _(anim_explainer:block_modes ['CBC', '00000001 00000010', '10110101', '01010101'])_  
Bullets: C1 = 00001111 · C2 = 11000101

The figure runs CBC on the plaintext blocks 00000001 00000010, with a toy 8-bit block cipher under key 10110101 and IV 01010101. The first block is XORed with the IV and encrypted, giving 00001111; the second block is XORed with 00001111 and encrypted, giving 11000101. So the ciphertext is 00001111 11000101.

**6. Error propagation** _(course_slide Ch07-Modes o #12)_  
Bullets: ECB: one block affected · CBC: P_j garbled, one bit of P_(j+1)

In ECB, a single bit error in transmission can create errors in several bits of the corresponding block, but it has no effect on the other blocks. In CBC mode, a single bit error in ciphertext block C_j may create an error in most bits of plaintext block P_j during decryption, and it flips the corresponding bit position in plaintext block P_(j+1). Other blocks remain the same.

**7. Summary: ECB and CBC** _(none)_  
Bullets: 

ECB encrypts every block independently, so equal plaintext blocks give equal ciphertext and structure leaks. CBC XORs each block with the previous ciphertext block, starting from an unpredictable IV, which hides repeats; an error garbles one block and one bit of the next.

_Predict (before scene 3):_ In ECB mode, what happens when the same plaintext block appears twice? → It gives the same ciphertext block twice.  
_Pause and think:_ In CBC mode, what is XORed with the first plaintext block? → The initialization vector, IV.

## Stream modes: CFB and OFB  (cfb_ofb, section 7.2)

**1. Stream modes** _(course_slide Ch07-Modes o #13)_  
Bullets: No padding · Same length as plaintext · Block cipher as a generator

Block modes encrypt an entire block: b = 64 for DES and b = 128 for AES. But we may need to operate on smaller units without padding. Stream modes eliminate the need for padding: the ciphertext is the same length as the plaintext, they work on smaller sizes, such as b = 8, and they can operate in real time. Essentially, the block cipher is used as some form of pseudo-random number generator.

**2. Cipher feedback** _(course_slide Ch07-Modes o #14)_  
Bullets: Segments of s bits · Ciphertext fed back · Common s = 8

In cipher feedback, CFB, mode, as with CBC, the units of plaintext are chained together, so the ciphertext of any plaintext unit is a function of all the preceding plaintext. Rather than blocks of b bits, the plaintext is divided into segments of s bits, and a common value is s = 8. The ciphertext segment is fed back into a shift register that forms the next input to the encryption function.

**3. CFB is not a typical stream cipher** _(course_slide Ch07-Modes o #16)_  
Bullets: Typical: stream from key and IV · CFB: stream depends on plaintext

Although CFB can be viewed as a stream cipher, it does not conform to the typical construction of a stream cipher. In a typical stream cipher, the cipher takes an initial value and a key and generates a stream of bits, which is XORed with the plaintext bits. In CFB, the stream of bits that is XORed with the plaintext also depends on the plaintext.

**4. Output feedback** _(course_slide Ch07-Modes o #18)_  
Bullets: Encryption output fed back · Key stream independent of message · Computed in advance

The output feedback, OFB, mode is similar in structure to CFB, but the output of the encryption function is fed back to become the input for encrypting the next block. The generation of the key stream is independent of the message being encrypted, so it can be computed in advance. OFB typically operates on full blocks of plaintext and ciphertext, whereas CFB operates on an s-bit subset.

**5. Nonces** _(course_slide Ch07-Modes o #20)_  
Bullets: Number used once · Unique, unpredictable · Reuse leaks the output stream

OFB's initialization vector must be a nonce, a number used once. It must be unique, never used before in the lifetime of the system, and, depending on the use, unpredictable. If it is not unique, and two different messages had an identical block of plaintext in the identical position, an attacker could determine that portion of the output stream.

**6. Errors in CFB and OFB** _(course_slide Ch07-Modes o #22)_  
Bullets: OFB: errors do not propagate · CFB: corruption downstream · OFB: stream modification risk

One advantage of OFB is that bit errors in transmission do not propagate: if a bit error occurs in C_1, only the recovered value of P_1 is affected. With CFB, C_1 also serves as input to the shift register, and therefore causes additional corruption downstream. The disadvantage of OFB is that it is more vulnerable to a message stream modification attack than CFB.

**7. Summary: CFB and OFB** _(none)_  
Bullets: 

CFB and OFB turn a block cipher into a stream cipher with no padding. CFB feeds the ciphertext back, so its stream depends on the plaintext and errors spread to later segments. OFB feeds the cipher output back, so the stream can be precomputed and errors stay put, but its IV must be a nonce.

_Predict (before scene 6):_ A bit error hits ciphertext C_1. In which mode, CFB or OFB, does the error spread to later plaintext? → CFB: C_1 enters the shift register; in OFB only P_1 is affected.  
_Pause and think:_ Why can the OFB key stream be computed in advance? → Because OFB's key stream is independent of the message.

## Counter (CTR) mode  (ctr_mode, section 7.3)

**1. Counter mode** _(course_slide Ch07-Modes o #24)_  
Bullets: Encrypt a counter · XOR with the plaintext block · No chaining

Counter, CTR, mode derives a one-time pad from an increasing counter. It is similar to OFB, but encrypts a counter value rather than any feedback value. For encryption, the counter is encrypted and then XORed with the plaintext block to produce the ciphertext block, and there is no chaining. CTR is used in ATM network security and IPsec, and for high-speed network encryption.

**2. Counter rules** _(course_slide Ch07-Modes o #26)_  
Bullets: T_1 must be a nonce · All counters unique · Reuse reveals plaintext

As with the OFB mode, the initial counter value, T_1, must be a nonce: it must be different for all messages encrypted using the same key, and all T_i values across all messages must be unique. If any plaintext block that is encrypted using a given counter value is known, the output of the encryption function can be determined easily from the associated ciphertext block, and that output reveals any other plaintext block encrypted with the same counter value.

**3. CTR, block by block** _(anim_explainer:block_modes ['CTR', '00000001 00000010', '10110101', '01010101'])_  
Bullets: Encrypt each counter · XOR its plaintext block · Blocks independent

The figure runs CTR mode on two plaintext blocks, with a toy 8-bit cipher. Each counter value is encrypted and XORed with its plaintext block. No block depends on another, so the blocks could be processed in any order, or in parallel.

**4. Advantages of CTR** _(course_slide Ch07-Modes o #27)_  
Bullets: Parallel · Preprocessing · Random access · Provable security

CTR has several advantages. Hardware efficiency: it can be done in parallel, unlike the chaining modes. Software efficiency: parallelism can be used on processors with parallel features. Preprocessing: it does not depend on the plaintext or ciphertext, so the output of the encryption box can be prepared earlier. Random access: a block does not depend on previous blocks. And provable security: it is at least as secure as the other modes.

**5. Summary: counter mode** _(none)_  
Bullets: 

CTR mode encrypts a sequence of unique counter values and XORs the results with the plaintext blocks. With no chaining, it runs in parallel, can be precomputed, and decrypts any block directly, as long as no counter value is ever reused under the same key.

_Predict (before scene 3):_ In counter mode, can block 5 be decrypted without decrypting blocks 1 to 4? → Yes: CTR has no chaining, so it offers random access.  
_Pause and think:_ What must be true of the counter values in CTR mode? → Every counter must be unique across all messages under the same key.

## Random and pseudorandom numbers  (random_numbers, section 8.1)

**1. Two approaches** _(course_slide Ch08-Stream  #1)_  
Bullets: PRNG: algorithm, deterministic · TRNG: physical source

Generating random bit streams is very important in cryptography, and there are two approaches. Pseudorandom number generators, PRNGs, also called deterministic random bit generators, DRBGs, compute bits deterministically using an algorithm. True random number generators, TRNGs, also called non-deterministic random bit generators, NRBGs, produce bits non-deterministically, using a physical source that produces some sort of random output.

**2. Uses in cryptography** _(course_slide Ch08-Stream  #2)_  
Bullets: Nonces against replay · Session keys · RSA primes · Stream cipher key streams

Random numbers are used in key distribution and mutual authentication schemes, where nonces in handshaking prevent replay attacks; in session key generation; in generating keys for RSA, by selecting a random possible prime and checking whether it is prime; and in generating a bit stream, the key stream, for symmetric stream encryption.

**3. Randomness and unpredictability** _(course_slide Ch08-Stream  #3)_  
Bullets: Uniform · Independent · Unpredictable

In all these applications, the numbers must be statistically uniform, meaning the frequency of ones and zeros is approximately equal; independent, so no subsequence can be inferred from the others; and unpredictable, so the next numbers cannot be guessed. True random numbers provide this, and care is needed with generated random numbers.

**4. TRNG and PRNG sources** _(course_slide Ch08-Stream  #4)_  
Bullets: TRNG: disk, mouse, keystroke timing · /dev/random in Linux · PRNG: output fixed by the seed

A TRNG is based on physical randomness: the operating system can gather disk timing, mouse moves, keystroke timing patterns and disk electrical activity, as /dev/random does in Linux, or a special-purpose device such as a noisy diode can be used. A PRNG takes a fixed value, the seed, and its output bit stream is determined solely by that seed; quite often, the seed is generated by a TRNG.

**5. Why use a PRNG** _(course_slide Ch08-Stream  #8)_  
Bullets: Seed must be secret · Seed from a TRNG · Stream ciphers need a PRNG

The seed must be secure: if an adversary knows it, they can determine the output, so it must be random or pseudorandom, and is typically generated by a TRNG. If a TRNG is available, why use a PRNG? For a stream cipher, a TRNG is not practical: the sender would need to generate a keystream of bits as long as the plaintext, and then transmit both the keystream and the ciphertext securely.

**6. Summary: random and pseudorandom numbers** _(none)_  
Bullets: 

Cryptography needs random numbers that are uniform, independent and unpredictable, for nonces, keys and key streams. TRNGs collect physical randomness; PRNGs stretch a secret seed, often from a TRNG, into a long deterministic stream that a receiver can regenerate.

_Predict (before scene 5):_ Why do stream ciphers use a PRNG instead of a TRNG for the key stream? → Because the receiver can regenerate a PRNG stream from the seed; a TRNG stream would have to be sent securely.  
_Pause and think:_ What are the three requirements for random numbers in cryptography? → Uniform, independent, and unpredictable.

## PRNG algorithms: LCG, BBS and block-cipher PRNGs  (prng_algorithms, section 8.2)

**1. PRNG requirements** _(course_slide Ch08-Stream  #7)_  
Bullets: Uniformity, scalability, consistency · Forward unpredictability · Backward unpredictability

A PRNG must appear random even though it is deterministic. No single test proves it, but the output should show uniformity, where a zero or one is equally likely; scalability, where any subsequence is also random; and consistency across seeds. It must also be unpredictable: forward, if the seed is unknown, the next output bit should be unpredictable, and backward, the seed should not be determinable from the outputs.

**2. The linear congruential generator** _(anim_explainer:lcg ['7', '0', '32', '1', '10'])_  
Bullets: X(n+1) = (a X(n) + c) mod m · Sequence: 7, 17, 23, 1, 7, 17, 23, 1 · Period: 4

A classic PRNG from the textbook is the linear congruential generator: X_(n+1) = (a X_n + c) mod m. The figure computes it with a = 7, c = 0, m = 32 and the seed 1: X_1 = 7, X_2 = 17, and the sequence runs 7, 17, 23, 1, 7, 17, 23, 1. Only 4 distinct values appear before it repeats, so a, c and m must be chosen carefully, and even then, an attacker who sees a few values can solve for the parameters.

**3. Blum Blum Shub** _(anim_explainer:bbs ['383', '503', '101355', '10'])_  
Bullets: p, q ≡ 3 mod 4 · X(i) = X(i-1)^2 mod n · Output: least significant bit

Blum Blum Shub is a cryptographically secure PRNG. It chooses two large primes p and q, both congruent to 3 mod 4, and n = p times q. Starting from a seed relatively prime to n, it repeats X_i = X_(i minus 1)^2 mod n and outputs the least significant bit of each X_i. The figure runs it with p = 383, q = 503 and the seed 101355, and the bits are 1100111000. Its security rests on the difficulty of factoring n.

**4. PRNGs from a block cipher** _(course_slide Ch08-Stream  #9)_  
Bullets: CTR: key and counter are the seed · OFB also works · One block at a time

A fast, widely used PRNG uses a block cipher in CTR mode: the key and the initial counter are the seed, and the output is the XOR pad from CTR mode, ignoring the plaintext. If AES-CTR mode is a secure encryption scheme, then this is a secure PRNG. OFB mode can also be used, where the value of V is updated to equal the preceding PRNG block. In both cases, the bits are produced one block at a time.

**5. Summary: PRNG algorithms** _(none)_  
Bullets: 

A good PRNG looks uniform and is unpredictable in both directions. The linear congruential generator is simple but predictable; Blum Blum Shub squares mod n and is as hard to predict as factoring; and a block cipher in CTR or OFB mode gives fast, secure pseudorandom blocks.

_Predict (before scene 2):_ A linear congruential generator with m = 32: can its period be longer than 32? → No: a linear congruential generator mod 32 has at most 32 values; here only 4 distinct values appear.  
_Pause and think:_ What is the seed of a PRNG built from AES in CTR mode? → The key and the initial counter.

## Stream ciphers and the one-time pad  (stream_ciphers, section 8.3)

**1. Modern stream ciphers** _(course_slide Ch08-Stream  #12)_  
Bullets: r bits at a time · Plaintext, key and ciphertext streams

In a modern stream cipher, encryption and decryption are done r bits at a time. We have a plaintext bit stream P, a ciphertext bit stream C, and a key bit stream K, in which p_i, c_i and k_i are r-bit words. Each r-bit word of the plaintext stream is enciphered using an r-bit word of the key stream, to create the corresponding r-bit word of the ciphertext stream.

**2. Generic structure** _(course_slide Ch08-Stream  #13)_  
Bullets: Secret state s · Transition function f · Output function g

A typical stream cipher has three elements: a secret state s, its memory; a state transition function f; and an output function g, which produces the key stream. A secret key K is used to initialize the state, s_0, and may also serve as input to f. Some stream ciphers also include an initialization vector, IV. Encryption is through XOR.

**3. Keystream XOR plaintext** _(explainer:stream_cipher)_  
Bullets: Key -> keystream generator · Plaintext XOR keystream

The figure shows the general idea of a stream cipher: the key drives a keystream generator, and each plaintext bit is XORed with the matching keystream bit to give the ciphertext; XORing the ciphertext with the same keystream gives the plaintext back.

**4. Stream cipher versus one-time pad** _(course_slide Ch08-Stream  #16)_  
Bullets: One-time pad: truly random · Stream cipher: pseudorandom · Never reuse the key stream

The stream cipher is similar to the one-time pad, which uses a random key as long as the message, with a new key for each message. However, the one-time pad uses a genuine random number stream, whereas a stream cipher uses a pseudorandom number stream. And while a block cipher key can be reused, a stream cipher's key stream must never be reused.

**5. Design considerations** _(course_slide Ch08-Stream  #17)_  
Bullets: Large period · Close to truly random · Equal 1s and 0s

The encryption sequence should have a large period: a pseudorandom generator eventually repeats, and the longer the period, the harder the cryptanalysis. The keystream should approximate the properties of a true random number stream as closely as possible, with an approximately equal number of 1s and 0s.

**6. Synchronous and nonsynchronous** _(course_slide Ch08-Stream  #18)_  
Bullets: Synchronous: independent of the data · Nonsynchronous: depends on the data

Modern stream ciphers are divided into two broad categories. In a synchronous stream cipher, the key stream is independent of the plaintext and the ciphertext, as in the one-time pad. In a nonsynchronous stream cipher, each key in the key stream depends on the previous plaintext or ciphertext.

**7. Summary: stream ciphers** _(none)_  
Bullets: 

A stream cipher XORs data with a pseudorandom key stream made from a secret state. It approximates the one-time pad, so its key stream needs a large period, random-looking statistics, and must never be reused. Synchronous ciphers make the stream independently of the data; nonsynchronous ones feed the data back in.

_Predict (before scene 4):_ Can a stream cipher reuse its key stream the way a block cipher reuses its key? → No: the key stream must never be reused.  
_Pause and think:_ What distinguishes a synchronous stream cipher from a nonsynchronous one? → The synchronous key stream is independent of the plaintext and ciphertext.

## Linear feedback shift registers  (lfsr, section 8.4)

**1. Feedback shift registers** _(course_slide Ch08-Stream  #20)_  
Bullets: m one-bit cells · Shift right each clock · New bit from a feedback function

Most recently developed stream ciphers are based on feedback shift registers, FSRs, which give good performance with a compact hardware implementation. An FSR is a sequence of m one-bit memory cells and a feedback function. At each clock, the content shifts right; the rightmost bit is output, and the leftmost bit, b_m, is calculated as a function of the other bits.

**2. Linear feedback** _(course_slide Ch08-Stream  #21)_  
Bullets: Feedback: XOR of chosen bits · c_i is 0 or 1 · c_0 = 1

An FSR is linear if the feedback function only involves modulo-2, exclusive-OR, addition of bits in the register: b_m = c_(m minus 1) b_(m minus 1) XOR and so on down to c_0 b_0, where each c_i is 1 or 0, and c_0 should be 1 to get feedback from the output.

**3. The LFSR with taps b1 b0** _(anim_explainer:lfsr ['b1 b0', '0001', '20'])_  
Bullets: Seed 0001 · Stream: 10001001101011110001 · Period: 15

The figure runs a 4-cell LFSR whose new bit is the XOR of b1 b0, from the seed 0001, for 20 shifts. Each row shows the cells, the feedback bit and the output bit. The key stream begins 10001001, and in full it is 10001001101011110001. The sequence repeats every 15 bits.

**4. The maximum period** _(course_slide Ch08-Stream  #26)_  
Bullets: Periodic key stream · Maximum period: 2^m - 1

The key stream looks random at first glance, but the sequence is periodic: the key stream of an LFSR is a pseudorandom sequence repeated after N bits. The maximum period of an LFSR is 2^m minus 1, and it is reached when the characteristic polynomial is primitive.

**5. Nonlinear feedback** _(course_slide Ch08-Stream  #28)_  
Bullets: Nonlinear feedback · No theory for the maximum period

A nonlinear feedback shift register has the same structure as an LFSR, except that b_m is a nonlinear function of the other bits: its coefficients may be variables, as in B5 = B4 XOR B3 B2. NFSRs are not common, because there is no mathematical foundation for making an NFSR with the maximum period.

**6. Summary: linear feedback shift registers** _(none)_  
Bullets: 

An LFSR shifts its cells and feeds back the XOR of selected bits, producing a key stream cheaply in hardware. Its output is periodic, at most 2^m minus 1 bits long with a primitive characteristic polynomial, and nonlinear feedback has no such theory.

_Predict (before scene 3):_ A 4-cell LFSR can have at most how long a period before its key stream repeats? → 2^4 - 1 = 15 bits.  
_Pause and think:_ What is the maximum period of an LFSR with m cells? → 2^m - 1.

## RC4  (rc4, section 8.5)

**1. RC4** _(course_slide Ch08-Stream  #30)_  
Bullets: Rivest, 1987 · Byte-oriented · Random permutation

RC4 is a stream cipher designed in 1987 by Ron Rivest for RSA Security. It is a variable key size stream cipher with byte-oriented operations, based on the use of a random permutation. Analysis shows that the period of the cipher is enormous. It is efficient in both hardware and software, and it was used in WiFi Protected Access, WPA.

**2. The state vector** _(course_slide Ch08-Stream  #31)_  
Bullets: S: 256 bytes · Always a permutation · Key: 1 to 256 bytes

RC4 is a self-modifying lookup table: a 256-byte state vector S, which always contains a permutation of the byte values 0 to 255. A variable-length key of 1 to 256 bytes initializes the permutation. At each step, RC4 swaps elements in the current table and selects a keystream byte k from the table.

**3. Initialization** _(course_slide Ch08-Stream  #32)_  
Bullets: S[i] = i, T = repeated key · j = (j + S[i] + T[i]) mod 256 · Swap S[i], S[j]

Initialization sets S[i] = i, and fills T by repeating the key as many times as necessary. Then, with j starting at 0, for i = 0 to 255: j = (j + S[i] + T[i]) mod 256, and swap S[i] with S[j]. S still contains all the numbers from 0 through 255, only in a key-dependent order.

**4. A small RC4: key 1 2 3 6** _(anim_explainer:rc4_init ['1 2 3 6', '1 2 2 2', '8'])_  
Bullets: S of 8 entries · Key 1 2 3 6 · S = 2 3 7 4 6 0 1 5

To follow every swap, the figure uses a small RC4 with an S of 8 entries instead of 256, and the key 1 2 3 6. Running the same initialization loop, mod 8, the permutation ends as S = 2 3 7 4 6 0 1 5.

**5. The keystream** _(course_slide Ch08-Stream  #33)_  
Bullets: i, j update; swap · k = S[(S[i] + S[j]) mod 256] · Discard the first 256 bytes

Once S is initialized, the input key is no longer used. For each keystream byte, with i and j starting at 0: i = (i + 1) mod 256, j = (j + S[i]) mod 256, swap S[i] and S[j], t = (S[i] + S[j]) mod 256, and the keystream byte is k = S[t]. The keystream bytes are used like a one-time pad. The first 256 bytes should be discarded; otherwise a related key attack exists. In the small example, the keystream is 5 1 0 1, and XORing it with the plaintext 1 2 2 2 gives 4 3 2 3.

**6. Strength of RC4** _(course_slide Ch08-Stream  #34)_  
Bullets: Weaknesses found · RFC 7465: no RC4 in TLS · NIST prohibits it

Recent cryptanalysis of RC4 discovered weaknesses that reduce the effort to discover the key or to recover repeatedly encrypted plaintexts. None of these is practical against RC4 with a reasonable key length, such as 128 bits. Still, the IETF issued RFC 7465, prohibiting the use of RC4 in TLS, and NIST also prohibited RC4 for government use.

**7. Summary: RC4** _(none)_  
Bullets: 

RC4 keeps a permutation S of the 256 byte values. The key shuffles S once, and then every keystream byte swaps two entries and outputs a third, to be XORed with the data. It is fast and simple, but its weaknesses led the IETF and NIST to prohibit it.

_Predict (before scene 4):_ After RC4 initialization, does the state vector S still contain every value exactly once? → Yes: the swaps only reorder S, a permutation.  
_Pause and think:_ Why should the first 256 RC4 keystream bytes be discarded? → Otherwise a related key attack can leak the key.
_Never say:_ RC4 is secure for TLS

## Principles of public-key cryptosystems  (public_key_principles, section 9.1)

**1. Why public keys** _(course_slide Ch09-Public- #2)_  
Bullets: One shared key · Disclosed key: all compromised · No protection from forgery

Traditional private, secret or single-key cryptography uses one key, shared by both sender and receiver. If this key is disclosed, communications are compromised. It is also symmetric, so the parties are equal, and it does not protect the sender from a receiver who forges a message and claims it was sent by the sender.

**2. Public-key cryptography** _(course_slide Ch09-Public- #3)_  
Bullets: Public key: encrypt, verify · Private key: decrypt, sign · Private key not derivable

Public-key, two-key or asymmetric cryptography uses two keys: a public key, which may be known by anybody, and can be used to encrypt messages and verify signatures; and a related private key, known only to the recipient, used to decrypt messages and sign, or create, signatures. It is infeasible to determine the private key from the public key.

**3. Misconceptions** _(course_slide Ch09-Public- #4)_  
Bullets: Not more secure · Not making symmetric obsolete · Key distribution not trivial

Three misconceptions are common. That public-key encryption is more secure from cryptanalysis than symmetric encryption; that it has made symmetric encryption obsolete; and that key distribution is trivial with public keys. None is true: security depends on the key length and the work needed to break the cipher, symmetric encryption is still used for bulk data, and public keys still need distribution protocols.

**4. Secrecy and authentication** _(course_slide Ch09-Public- #12)_  
Bullets: Secrecy: receiver's public key · Authentication: sender's private key · Both: Z = E(PUb, E(PRa, X))

For secrecy, Bob encrypts with Alice's public key, and only Alice's private key decrypts. For authentication, A encrypts with A's private key and anyone decrypts with A's public key, which authenticates the source and the data integrity, but gives no confidentiality. For both, A encrypts first with its own private key and then with B's public key: Z = E(PU_b, E(PR_a, X)), and B decrypts with X = D(PU_a, D(PR_b, Z)).

**5. Applications and requirements** _(course_slide Ch09-Public- #13)_  
Bullets: Encryption/decryption · Digital signature · Key exchange · Trap-door one-way function

Public-key cryptosystems serve three categories: encryption and decryption, with the recipient's public key; digital signatures, signed with the sender's private key; and key exchange, where two sides cooperate to exchange a session key. Some algorithms suit all three, others only one or two. All of them need a trap-door one-way function: easy to compute, and infeasible to invert unless the trap-door information, the private key, is known.

**6. Summary: public-key principles** _(none)_  
Bullets: 

Public-key cryptography gives each user a public key, for encrypting and verifying, and a private key, for decrypting and signing, that cannot be derived from it. It supports secrecy, authentication, digital signatures and key exchange, all built on trap-door one-way functions.

_Predict (before scene 4):_ To prove a message came from A, which key does A use: A's private key or B's public key? → A's private key; anyone verifies with A's public key.  
_Pause and think:_ Name the three applications of public-key cryptosystems. → Encryption/decryption, digital signatures, and key exchange.

## Computing RSA: fast exponentiation and key generation  (rsa_computation, section 9.3)

**1. Exponentiation mod n** _(course_slide Ch09-Public- #25)_  
Bullets: Reduce after every multiplication · Square and multiply

Both encryption and decryption in RSA raise an integer to an integer power, mod n. They use a property of modular arithmetic: [(a mod n) times (b mod n)] mod n = (a times b) mod n, so we can reduce after every multiplication. With potentially large exponents, efficiency matters, so we square and multiply, instead of n multiplications for x^n.

**2. Fast modular exponentiation** _(course_slide Ch09-Public- #26)_  
Bullets: Write b in binary · Square for every bit · Multiply on 1 bits

To find a^b mod n, express b as a binary number, b_k b_(k minus 1) down to b_0, so b is a sum of powers of 2. The algorithm then walks the bits from left to right: square for every bit, and multiply by a when the bit is 1, reducing mod n each time.

**3. 7^560 mod 561** _(anim_explainer:modular_power ['7', '560', '561'])_  
Bullets: 560 = 1000110000 · Result: 1

The figure computes 7^560 mod 561. The exponent 560 is 1000110000 in binary, 10 bits. The table squares once per bit and multiplies on the 1 bits, 9 squarings and 2 multiplications in all, reducing mod 561 after each, and the result is 1.

**4. Key generation** _(course_slide Ch09-Public- #28)_  
Bullets: Pick primes p and q · Choose e, compute d · Large, efficient primes

Before using a public-key cryptosystem, each participant must generate a pair of keys: determine two prime numbers p and q, select either e or d, and calculate the other. Because n = p q will be known to any potential adversary, the primes must be chosen from a sufficiently large set, and the method for finding large primes must be reasonably efficient.

**5. Picking a prime** _(course_slide Ch09-Public- #29)_  
Bullets: Random odd n · Random a < n · Probabilistic test, repeated

To pick a prime: pick an odd integer n at random; pick an integer a less than n at random; perform the probabilistic primality test, such as Miller-Rabin, with a as a parameter, and if n fails, reject it and go back to step 1. If n has passed a sufficient number of tests, accept n; otherwise, go to step 2.

**6. Summary: computing RSA** _(none)_  
Bullets: 

RSA's powers are computed by square and multiply, walking the exponent's bits and reducing mod n at every step. Its keys start from two large random primes, found by testing random odd numbers with a probabilistic test such as Miller-Rabin until one passes enough rounds.

_Predict (before scene 3):_ How many squarings will fast exponentiation need for the exponent 560 = 1000110000? → One per bit after the first, about 10.  
_Pause and think:_ In fast modular exponentiation for RSA, when does the algorithm multiply instead of only squaring? → When the exponent's bit is 1: fast exponentiation squares for every bit and multiplies on the 1 bits.

## The security of RSA  (rsa_security, section 9.4)

**1. Five attacks on RSA** _(course_slide Ch09-Public- #30)_  
Bullets: Brute force · Mathematical · Timing · Hardware fault · Chosen ciphertext

There are five possible approaches to attacking RSA. Brute force tries all possible private keys. Mathematical attacks are several approaches, all equivalent in effort to factoring the product of two primes. Timing attacks depend on the running time of the decryption algorithm. Hardware fault-based attacks induce hardware faults in the processor that is generating digital signatures. And chosen ciphertext attacks exploit properties of the RSA algorithm.

**2. The factoring problem** _(course_slide Ch09-Public- #31)_  
Bullets: Factor n, then phi(n), then d · Find phi(n): same as factoring · Find d: as hard as factoring

There are three approaches to attacking RSA mathematically. Factor n into its two prime factors, which enables calculating phi(n) = (p minus 1) times (q minus 1), and then d, the inverse of e mod phi(n). Determine phi(n) directly without first determining p and q, which is equivalent to factoring n. Finding d directly is no easier. So RSA's security rests on factoring being hard.

**3. Timing attacks** _(course_slide Ch09-Public- #33)_  
Bullets: Kocher: measure decryption time · Ciphertext-only · Time reveals the key's bits

Paul Kocher demonstrated that a snooper can determine a private key by keeping track of how long a computer takes to decipher messages. Timing attacks apply not just to RSA, but to other public-key systems too, and they are alarming for two reasons: they come from a completely unexpected direction, and they are ciphertext-only attacks. Modular exponentiation is done bit by bit, with an extra modular multiplication only on the 1 bits, so the running time reveals the bits.

**4. Countermeasures** _(course_slide Ch09-Public- #34)_  
Bullets: Constant exponentiation time · Random delay · Blinding

There are three countermeasures. Constant exponentiation time: ensure all exponentiations take the same time before returning a result, a simple fix that degrades performance. Random delay: add a random delay to confuse the timing attack. Blinding: multiply the ciphertext by a random number before performing exponentiation, which prevents the attacker from knowing which ciphertext bits are being processed.

**5. Chosen ciphertext attacks** _(course_slide Ch09-Public- #35)_  
Bullets: Adversary picks ciphertexts · Gets the plaintexts · Counter: padding such as OAEP

In a chosen ciphertext attack, the adversary chooses a number of ciphertexts and is given the corresponding plaintexts, decrypted with the target's private key. The adversary exploits properties of RSA, selecting blocks of data that, once processed with the private key, yield the information needed for cryptanalysis. To counter it, practical RSA pads the plaintext with a random, structured encoding before encryption, such as OAEP.

**6. Summary: the security of RSA** _(none)_  
Bullets: 

RSA can be attacked by brute force, by factoring n, by timing the decryption, by inducing hardware faults, or with chosen ciphertexts. Large keys defeat brute force and factoring, constant time, random delays and blinding defeat timing attacks, and padding defeats chosen ciphertext attacks.

_Predict (before scene 3):_ Can an attacker who measures only how long RSA decryption takes learn the private key? → Yes: that is a timing attack, as Kocher showed.  
_Pause and think:_ What does blinding do against RSA timing attacks? → It multiplies the ciphertext by a random number before exponentiation, hiding which bits are processed.
