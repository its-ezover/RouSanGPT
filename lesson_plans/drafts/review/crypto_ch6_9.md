# Cryptography, chapters 6-9 (course slides)

## AES: history and structure  (aes_structure, section 6.1)

**1. How AES was chosen** _(course_slide Ch06-AES.pdf #2)_  
Bullets: NIST call: 1997 · Rijndael selected: 2000 · FIPS PUB 197: 2001

NIST issued a call for a standard cipher in 1997, open internationally. 15 of 21 candidates were accepted, and a shortlist of 5 was selected. Rijndael was selected as the AES in October 2000, and it was issued as the FIPS PUB 197 standard in November 2001. AES is a symmetric block cipher intended to replace DES.

**2. The five finalists** _(course_slide Ch06-AES.pdf #3)_  
Bullets: MARS (IBM), RC6 (USA) · Rijndael (Belgium) · Serpent (Europe), Twofish (USA)

The five finalists were MARS, from IBM; RC6, from the USA; Rijndael, from Belgium; Serpent, from Europe; and Twofish, from the USA.

**3. The evaluation criteria** _(course_slide Ch06-AES.pdf #4)_  
Bullets: General security · Software speed: 8 to 64 bit · Hardware cost: smartcards · Timing and power attacks

The final criteria used to select the winner were general security, where NIST relied on evaluation done by the cryptographic community; software implementation performance, meaning execution speed across 8 to 64 bit platforms; hardware implementation, where not only timings but also cost is important, especially for restricted space environments such as smartcards; and resistance to implementation attacks, using timing and power. These criteria can be used to judge any symmetric encryption algorithm.

**4. The Rijndael cipher** _(course_slide Ch06-AES.pdf #5)_  
Bullets: 128/192/256-bit keys, 128-bit data · Not a Feistel cipher · 4 columns of 4 bytes

Rijndael was designed by Rijmen and Daemen in Belgium. It has 128, 192 or 256-bit keys and 128-bit data. It is an iterative cipher rather than a Feistel cipher: it processes the data as a block of 4 columns of 4 bytes, and operates on the entire data block in every round. It was designed for resistance against known attacks, speed and code compactness on many CPUs, and design simplicity, and it is stronger and faster than triple-DES.

**5. AES today** _(course_slide Ch06-AES.pdf #6)_  
Bullets: Most widely used symmetric cipher · GCM, CCM, CBC in TLS 1.2 · FTPS, HTTPS, SFTP

AES has become the most widely used symmetric cipher. Its modes AES GCM, AES CCM and AES CBC are used in TLS 1.2, and so in FTPS, HTTPS, SFTP and other secure protocols.

**6. Finite field review** _(course_slide Ch06-AES.pdf #7)_  
Bullets: Bytes in GF(2^8) · m(x) = x^8 + x^4 + x^3 + x + 1 · Times 2: shift, conditional XOR · Add: XOR

In AES, all operations are performed on 8-bit bytes, over the finite field GF(2^8). Every polynomial in GF(2^n) can be represented by an n-bit number, and an irreducible polynomial must be chosen: in AES it is m(x) = x^8 + x^4 + x^3 + x + 1. Multiplying a number by 2 is a left shift followed by a conditional XOR with a constant, the binary representation of the irreducible polynomial, and multiplication by larger numbers repeats this rule. Addition of two bytes is the bitwise XOR.

**7. The state and the key** _(course_slide Ch06-AES.pdf #8)_  
Bullets: State: 4 x 4 bytes · AES-128, AES-192, AES-256 · Round keys: 128 bits

The cipher takes a plaintext block of 128 bits, or 16 bytes, depicted as a 4 by 4 square matrix of bytes called the State array. The key length can be 16, 24 or 32 bytes, 128, 192 or 256 bits, and the algorithm is called AES-128, AES-192 or AES-256 depending on the key length. However, the round keys are always 128 bits.

**8. Bytes in column order** _(course_slide Ch06-AES.pdf #9)_  
Bullets: Fill by column · First bytes: first column · Same order out

The ordering of bytes within a matrix is by column. The input bytes fill the State's first column from top to bottom, then the second column, and so on. After the rounds, the State is copied out in the same column order.

**9. Key and expanded key** _(course_slide Ch06-AES.pdf #10)_  
Bullets: Key bytes by column · Word = four bytes · 44 words: w0 to w43

The key is laid out the same way, k0 to k15 by column, and the expansion turns the 128-bit key into words: each word is four bytes, and the total key schedule is 44 words, w0 to w43.

**10. A State, filled** _(course_slide Ch06-AES.pdf #11)_  
Bullets: Column major order · First column: 32 43 f6 a8 · 2a = 0010 1010

Here is a real block. The plaintext 32 43 f6 a8 88 5a 30 8d 31 31 98 2a e0 37 07 39 fills the 4 by 4 grid in column major order: the first column is 32 43 f6 a8, the second 88 5a 30 8d, and so on. The key fills its own grid the same way. One byte is two hex digits: 2a is the 8 bits 0010 1010.

**11. Rounds and transformations** _(course_slide Ch06-AES.pdf #12)_  
Bullets: SubBytes, ShiftRows, MixColumns, AddRoundKey · Final round: three steps · Initial AddRoundKey

The cipher consists of N rounds, where the number of rounds depends on the key length. The first N minus 1 rounds consist of four distinct transformation functions: SubBytes, ShiftRows, MixColumns and AddRoundKey. The final round contains only three transformations, and there is an initial single transformation, AddRoundKey, before the first round.

**12. AES parameters** _(course_slide Ch06-AES.pdf #13)_  
Bullets: Keys: 128, 192, 256 bits · Rounds: 10, 12, 14 · Expanded key: 44, 52, 60 words

Table 6.1 lists the parameters. The key size is 4, 6 or 8 words: 16, 24 or 32 bytes, 128, 192 or 256 bits. The number of rounds is 10, 12 or 14, and the expanded key is 44, 52 or 60 words: 176, 208 or 240 bytes.

**13. The detailed structure** _(course_slide Ch06-AES.pdf #14)_  
Bullets: One permutation, three substitutions · Nine full rounds, then three stages · Begins and ends with AddRoundKey

AES processes the entire data block as a single matrix in each round, using substitutions and permutation, with no halves. Of its four stages, one is a permutation, ShiftRows, and three are substitutions: SubBytes with its S-box, MixColumns with arithmetic over GF(2^8), and AddRoundKey, a simple bitwise XOR with a portion of the expanded key. Key expansion makes enough keys for all the rounds. The cipher begins with an AddRoundKey stage, followed by nine rounds of all four stages, then a tenth round of three, so it begins and ends with AddRoundKey.

**14. Why it decrypts** _(course_slide Ch06-AES.pdf #15)_  
Bullets: Every stage reversible · XOR undoes itself · Expanded key in reverse order

Each stage is easily reversible, and XOR is self-reversible for AddRoundKey, so it is easy to verify that decryption recovers the plaintext. The decryption algorithm uses the expanded key in reverse order.

**15. Encryption and decryption** _(course_slide Ch06-AES.pdf #16)_  
Bullets: Encrypt: w[0, 3] first · Decrypt: inverses, keys reversed · Only AddRoundKey uses the key

The figure puts it side by side. Encryption adds the first round key, w[0, 3], then each round substitutes bytes, shifts rows, mixes columns and adds the next four key words; round 10 skips the column mixing. Decryption runs the inverses from the ciphertext back, inverse shift rows, inverse sub bytes, add round key and inverse mix columns, with the round keys in reverse, ending with w[0, 3]. AddRoundKey by itself is not enough. The other three stages together provide confusion, diffusion and nonlinearity, but by themselves would provide no security, because they do not use the key.

**16. Summary: the structure of AES** _(none)_  
Bullets: 

AES, the Rijndael cipher, encrypts 128-bit blocks held as a 4 by 4 State of bytes. After an initial AddRoundKey, each round applies SubBytes, ShiftRows, MixColumns and AddRoundKey, the last round skipping MixColumns. It is not a Feistel cipher: decryption inverts each stage and uses the round keys in reverse.

_Predict (before scene 4):_ Is AES a Feistel cipher like DES? → No: AES processes the whole State in every round, with no halves.  
_Pause and think:_ Which of the four AES stages uses the key? → Only AddRoundKey.

## AES SubBytes and the S-box  (aes_subbytes, section 6.2)

**1. SubBytes** _(course_slide Ch06-AES.pdf #17)_  
Bullets: Left 4 bits: row · Right 4 bits: column · Non-linear: multiplicative inverse

Substitute bytes, SubBytes, is a lookup table, or a mathematical computation. Each byte is mapped to a different byte: the leftmost 4 bits of the byte are used as a row value and the rightmost 4 bits as a column value, which index into the S-box. The transformation is non-linear, because it uses the multiplicative inverse, and has low correlation between input and output bits.

**2. A State through the S-box** _(course_slide Ch06-AES.pdf #18)_  
Bullets: Row e, column a holds 87 · EA becomes 87 · First row: 87 F2 4D 97

The table lookup in action. The State's first byte, EA, has row e and column a, where the S-box holds 87; 04 becomes F2, 65 becomes 4D, and 85 becomes 97. Every one of the 16 bytes is substituted the same way, giving the new State whose first row is 87 F2 4D 97.

**3. How the S-box is built** _(course_slide Ch06-AES.pdf #19)_  
Bullets: Start with yx at row y, column x · Inverse in GF(2^8) · Then the affine transformation

To construct the S-box mathematically, initialize it with the byte values in ascending sequence, row by row, so the byte at row y and column x holds yx. Map each byte to its multiplicative inverse in the finite field GF(2^8); the value 00 is mapped to itself. Then apply an affine transformation to each bit of the result.

**4. SubBytes of 95** _(anim_explainer:aes_subbytes ['95'])_  
Bullets: S-box index: 9, 5 · Inverse: 8A · S-box: 2A

The figure follows the byte 95 through SubBytes. Its left digit, 9, and its right digit, 5, index the S-box. Mathematically, the inverse of 95 in GF(2^8) is 8A, and the affine transformation turns it into 2A, the value in the table.

**5. Summary: AES SubBytes** _(none)_  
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

**4. One byte by hand** _(course_slide Ch06-AES.pdf #24)_  
Bullets: 02 x 87 = 0001 0101 · 03 x 6E = 1011 0010 · XOR with 46, A6: 47

The example works out the first byte of the column 87, 6E, 46, A6. 02 times 87: shift 87 left and, because the top bit was 1, XOR 0001 1011, giving 0001 0101. 03 times 6E is 6E XOR 02 times 6E, which is 1011 0010. Then XOR the four terms: 0001 0101, 1011 0010, 46 as 0100 0110, and A6 as 1010 0110, which gives 0100 0111: the new byte is 47.

**5. The whole State** _(course_slide Ch06-AES.pdf #25)_  
Bullets: Column 1: 47 37 94 ED · Column 2: 40 D4 E4 A5 · Each byte: one matrix row

Doing the same for every byte mixes the whole State. The column 87, 6E, 46, A6 becomes 47, 37, 94, ED: for example, the second byte is 87 XOR 02 times 6E XOR 03 times 46 XOR A6, which is 37. The other columns give 40 D4 E4 A5, A3 70 3A A6, and 4C 9F 42 BC.

**6. Why MixColumns** _(course_slide Ch06-AES.pdf #26)_  
Bullets: Maximal distance code · Good mixing in each column · With ShiftRows: full diffusion

The coefficients of the matrix are based on a linear code with maximal distance between code words, which ensures a good mixing among the bytes of each column. The MixColumns transformation combined with the ShiftRows transformation ensures that, after a few rounds, all output bits depend on all input bits.

**7. Summary: AES MixColumns** _(none)_  
Bullets: 

MixColumns multiplies each State column by a constant matrix in GF(2^8), so every output byte depends on all four bytes of its column. Together with ShiftRows, which moves bytes between columns, it spreads every input bit over the whole block within a few rounds.

_Predict (before scene 3):_ In AES MixColumns, what is the first new byte of the column 87 6E 46 A6? → 47.  
_Pause and think:_ Which AES transformation combines with MixColumns so that all output bits depend on all input bits? → ShiftRows.

## AES AddRoundKey and key expansion  (aes_addroundkey_key_expansion, section 6.5)

**1. AddRoundKey** _(course_slide Ch06-AES.pdf #27)_  
Bullets: State XOR round key · Column with one key word · Simple, touches every bit

In AddRoundKey, the 128 bits of State are bitwise XORed with the 128 bits of the round key. The operation is viewed as a columnwise operation between the 4 bytes of a State column and one word of the round key, and can also be viewed as a byte-level operation. It is as simple as possible and affects every bit of State; the complexity of the round key expansion, plus the complexity of the other stages, ensures security.

**2. Inputs for a single round** _(course_slide Ch06-AES.pdf #28)_  
Bullets: S-box, matrix: constant · Round key: variable · One State in, one out

The figure collects the inputs to a single round. The State matrix at the beginning of the round passes through SubBytes, which uses the S-box; ShiftRows; MixColumns, which uses the MixColumns matrix; and AddRoundKey, which uses the round key, giving the State matrix at the end of the round. SubBytes and MixColumns use constant inputs, the same in every round; only AddRoundKey takes a variable input, the round key.

**3. Key expansion** _(course_slide Ch06-AES.pdf #29)_  
Bullets: Input: a 16-byte key · 44 words out · Initial key plus 10 rounds

AES key expansion takes as input a four-word, 16-byte key and produces a linear array of 44 words, 176 bytes, in the case of a 128-bit key. This is sufficient to provide a four-word round key for the initial AddRoundKey stage and each of the 10 rounds of the cipher. The key is copied into the first four words of the expanded key, and the remainder is filled in four words at a time.

**4. The function g** _(course_slide Ch06-AES.pdf #31)_  
Bullets: w[i] = w[i - 1] XOR w[i - 4] · g: RotWord, SubWord, Rcon

Each added word w[i] depends on the immediately preceding word, w[i minus 1], and the word four positions back, w[i minus 4]: they are XORed. For a word whose position is a multiple of 4, a more complex function g is applied to w[i minus 1] first. g consists of three subfunctions. RotWord performs a one-byte circular left shift on a word, so B0, B1, B2, B3 becomes B1, B2, B3, B0. SubWord performs a byte substitution on each byte of its input word, using the S-box. And the result of steps 1 and 2 is XORed with a round constant, Rcon[j].

**5. Expanding a key** _(anim_explainer:aes_key_expansion)_  
Bullets: w[0..3] = the key · g every fourth word

The figure runs AES key expansion. The first four words, w[0] to w[3], are the key itself. Each next word XORs the word before it with the word four back, and every fourth word first passes the previous word through g: RotWord, SubWord and the round constant Rcon.

**6. Expanded once, used every round** _(course_slide Ch06-AES.pdf #30)_  
Bullets: Expand once, at the start · Four words per round · Used in each round

The key is expanded at the beginning: the key bytes become the words of the expanded key, and the round keys, four words each, are then used in each round, while the input block moves through the State array to the output.

**7. Why this design** _(course_slide Ch06-AES.pdf #32)_  
Bullets: Resists known attacks · Rcon breaks the symmetry · Partial key reveals little

The Rijndael developers designed the key expansion algorithm to be resistant to known cryptanalytic attacks. The round-dependent round constant eliminates the symmetry between the ways in which round keys are generated in different rounds. Knowledge of a part of the cipher key or round key does not enable calculation of many other round-key bits.

**8. Summary: AddRoundKey and key expansion** _(none)_  
Bullets: 

AddRoundKey XORs the State with a 128-bit round key, the only step that uses the key. Key expansion stretches a 16-byte key into 44 words, XORing each word with the one four back and passing every fourth through g, so each round gets a different key.

_Predict (before scene 2):_ How many words does AES key expansion produce from a 128-bit key? → 44 words: four for the initial AddRoundKey and four for each of the 10 rounds.  
_Pause and think:_ What are the three steps of the AES key expansion function g? → RotWord, SubWord, and XOR with the round constant Rcon.

## Modes of operation: ECB and CBC  (ecb_cbc, section 7.1)

**1. Why modes of operation** _(course_slide Ch07-Modes o #2)_  
Bullets: Break the message into blocks · Same key: security issues · Five NIST modes

A block cipher takes a fixed-length block of text of b bits and a key, and produces a b-bit block of ciphertext. To encrypt a large message, we break it into smaller pieces and encrypt each piece. But when a message of multiple blocks is encrypted using the same key, a number of security issues arise. A mode of operation adapts the block cipher to such an application, and NIST defines five modes.

**2. What a mode is** _(course_slide Ch07-Modes o #3)_  
Bullets: Adapt a cipher to an application · Any symmetric block cipher · Triple DES, AES

A mode of operation is a technique for enhancing the effect of a cryptographic algorithm or adapting it for an application, such as applying a block cipher to a sequence of data blocks or a data stream. The five NIST modes are intended to cover a wide variety of applications, and they can be used with any symmetric block cipher, including triple DES and AES.

**3. The five modes** _(course_slide Ch07-Modes o #4)_  
Bullets: ECB: single values, e.g. a key · CBC, CFB: general purpose, authentication · OFB: noisy channels · CTR: high speed

The table lists the five modes and their typical applications. ECB encodes each block independently with the same key: for secure transmission of single values, such as an encryption key. CBC XORs the next plaintext block with the preceding ciphertext block: for general-purpose block-oriented transmission and authentication. CFB processes s bits at a time, feeding back ciphertext: for general-purpose stream-oriented transmission and authentication. OFB is like CFB but feeds back the encryption output, with full blocks: for stream-oriented transmission over a noisy channel, such as satellite communication. And CTR XORs each block with an encrypted counter: for general-purpose block-oriented transmission and high-speed requirements.

**4. Electronic codebook** _(course_slide Ch07-Modes o #5)_  
Bullets: Each block encrypted alone · Same key for every block · Same block, same ciphertext

The simplest mode is the electronic codebook, ECB, mode. The message is broken into b-bit blocks, padding the last block if necessary, and each block of plaintext is encrypted using the same key: C_i = E(K, P_i). Decryption is done one block at a time with the same key. The term codebook is used because, for a given key, there is a unique ciphertext for every b-bit block of plaintext.

**5. ECB, drawn** _(course_slide Ch07-Modes o #6)_  
Bullets: C_i = E(K, P_i) · P_i = D(K, C_i) · No link between blocks

The ECB figure shows the blocks side by side, C_i = E(K, P_i) and P_i = D(K, C_i), with no arrow joining one block to the next.

**6. The weakness of ECB** _(course_slide Ch07-Modes o #7)_  
Bullets: Structured messages leak · Known plaintext pairs · Repeated blocks visible

For lengthy messages, the ECB mode may not be secure. If the message is highly structured, a cryptanalyst may exploit these regularities: if it is known that the message always starts out with certain predefined fields, the cryptanalyst may have a number of known plaintext and ciphertext pairs to work with, and repeated blocks show up as repeated ciphertext.

**7. ECB error propagation** _(course_slide Ch07-Modes o #8)_  
Bullets: One bad bit: one bad block · Other blocks unaffected

In ECB, a single bit error in transmission can create errors in several bits of the corresponding block. However, the error does not have any effect on the other blocks.

**8. Cipher block chaining** _(course_slide Ch07-Modes o #9)_  
Bullets: XOR with the previous ciphertext · IV for the first block · Repeats hidden

Cipher block chaining, CBC, makes the same plaintext block, if repeated, produce different ciphertext blocks. The input to the encryption algorithm is the XOR of the current plaintext block and the preceding ciphertext block, and the same key is used for each block. So repeating patterns are not exposed, and a ciphertext block depends on all blocks before it. An initialization vector, IV, is XORed with the first block; it must be known to both sender and receiver, but unpredictable by a third party.

**9. CBC, drawn** _(course_slide Ch07-Modes o #10)_  
Bullets: C_1 = E(K, [IV XOR P_1]) · C_j = E(K, [C_(j-1) XOR P_j]) · Decrypt: XOR cancels

In the CBC figure, encryption computes C_1 = E(K, [IV XOR P_1]), and then C_j = E(K, [C_(j-1) XOR P_j]): each ciphertext block is carried over to the next XOR. Decryption reverses it: P_1 = IV XOR D(K, C_1), and C_(j-1) XOR D(K, C_j) = C_(j-1) XOR C_(j-1) XOR P_j = P_j, because XORing C_(j-1) twice cancels.

**10. Protecting the IV** _(course_slide Ch07-Modes o #11)_  
Bullets: Unpredictable in advance · Fixed, or sent with ECB · A changed IV flips bits of P_1

On decryption, the same IV is XORed with the output of the decryption algorithm to recover the first block of plaintext. For any given plaintext, it must not be possible to predict the IV in advance. The IV can be a fixed value or sent using ECB encryption. One reason for protecting it: if an opponent can fool the receiver into using a different IV, the opponent can invert selected bits in the first block of plaintext. So long as it is unpredictable, the specific choice of IV is unimportant.

**11. CBC block by block** _(anim_explainer:block_modes ['CBC', '00000001 00000010', '10110101', '01010101'])_  
Bullets: C1 = 00001111 · C2 = 11000101

The figure runs CBC on the plaintext blocks 00000001 00000010, with a toy 8-bit block cipher under key 10110101 and IV 01010101. The first block is XORed with the IV and encrypted, giving 00001111; the second block is XORed with 00001111 and encrypted, giving 11000101. So the ciphertext is 00001111 11000101.

**12. CBC error propagation** _(course_slide Ch07-Modes o #12)_  
Bullets: P_j garbled · One bit of P_(j+1) flipped · Other blocks fine

In CBC mode, a single bit error in ciphertext block C_j may create an error in most bits of plaintext block P_j during decryption, and it flips the corresponding bit position in plaintext block P_(j+1). Other blocks remain the same.

**13. Summary: ECB and CBC** _(none)_  
Bullets: 

ECB encrypts every block independently, so equal plaintext blocks give equal ciphertext and structure leaks. CBC XORs each block with the previous ciphertext block, starting from an unpredictable IV, which hides repeats; an error garbles one block and one bit of the next.

_Predict (before scene 5):_ In ECB mode, what happens when the same plaintext block appears twice? → It gives the same ciphertext block twice.  
_Pause and think:_ In CBC mode, what is XORed with the first plaintext block? → The initialization vector, IV.

## Stream modes: CFB and OFB  (cfb_ofb, section 7.2)

**1. Stream modes** _(course_slide Ch07-Modes o #13)_  
Bullets: No padding · Same length as plaintext · Block cipher as a generator

Block modes encrypt an entire block: b = 64 for DES and b = 128 for AES. But we may need to operate on smaller units without padding. Stream modes eliminate the need for padding: the ciphertext is the same length as the plaintext, they work on smaller sizes, such as b = 8, and they can operate in real time. Essentially, the block cipher is used as some form of pseudo-random number generator.

**2. Cipher feedback** _(course_slide Ch07-Modes o #14)_  
Bullets: Segments of s bits · Ciphertext fed back · Common s = 8

In cipher feedback, CFB, mode, as with CBC, the units of plaintext are chained together, so the ciphertext of any plaintext unit is a function of all the preceding plaintext. Rather than blocks of b bits, the plaintext is divided into segments of s bits, and a common value is s = 8. The ciphertext segment is fed back into a shift register that forms the next input to the encryption function.

**3. CFB, drawn** _(course_slide Ch07-Modes o #15)_  
Bullets: I_1 = IV · C_j = P_j XOR MSB_s(O_j) · Ciphertext shifted into the register · Decrypt: also Encrypt

In the s-bit CFB figure, the shift register starts as I_1 = IV. Each step encrypts it, O_j = E(K, I_j), selects the most significant s bits and discards the other b minus s bits, and XORs them with the plaintext segment: C_j = P_j XOR MSB_s(O_j). Then the register shifts, I_j = LSB_(b-s)(I_(j-1)) followed by C_(j-1), so the ciphertext segment enters it. Decryption runs the same encryption function, P_j = C_j XOR MSB_s(O_j), for j = 2 to N.

**4. CFB is not a typical stream cipher** _(course_slide Ch07-Modes o #16)_  
Bullets: Typical: stream from key and IV · CFB: stream depends on plaintext

Although CFB can be viewed as a stream cipher, it does not conform to the typical construction of a stream cipher. In a typical stream cipher, the cipher takes an initial value and a key and generates a stream of bits, which is XORed with the plaintext bits. In CFB, the stream of bits that is XORed with the plaintext also depends on the plaintext.

**5. CFB error propagation** _(course_slide Ch07-Modes o #17)_  
Bullets: Error copied into P_i · Next segments garbled · Then it recovers

In CFB, errors in the i-th ciphertext block are copied into the corresponding i-th plaintext block. Subsequent plaintext units or segments are also completely garbled, since the error stays in the state register for that many steps. From then on, the decryption recovers.

**6. Output feedback** _(course_slide Ch07-Modes o #18)_  
Bullets: Encryption output fed back · Key stream independent of message · Computed in advance

The output feedback, OFB, mode is similar in structure to CFB, but the output of the encryption function is fed back to become the input for encrypting the next block. The generation of the key stream is independent of the message being encrypted, so it can be computed in advance. OFB typically operates on full blocks of plaintext and ciphertext, whereas CFB operates on an s-bit subset.

**7. OFB, drawn** _(course_slide Ch07-Modes o #19)_  
Bullets: I_j = O_(j-1) · C_j = P_j XOR O_j · Last block: MSB_u · Calculated beforehand

In the OFB figure, I_1 is a nonce, and I_j = O_(j-1). O_j = E(K, I_j), and C_j = P_j XOR O_j, for j = 1 to N minus 1; the last, partial block uses only the most significant u bits, C*_N = P*_N XOR MSB_u(O_N). Decryption XORs the same O_j with C_j. The chain of Encrypt boxes never sees the plaintext, so it can be calculated beforehand.

**8. Nonces** _(course_slide Ch07-Modes o #20)_  
Bullets: Number used once · Unique, unpredictable · Reuse leaks the output stream

OFB's initialization vector must be a nonce, a number used once. It must be unique, never used before in the lifetime of the system, and, depending on the use, unpredictable. If it is not unique, and two different messages had an identical block of plaintext in the identical position, an attacker could determine that portion of the output stream.

**9. Where nonces come from** _(course_slide Ch07-Modes o #21)_  
Bullets: Counter: easy, predictable, can overflow · Clock: just a counter · Random: large space, strong generator

There are three nonce sources. A counter requires state, is easy to implement, can overflow, and is highly predictable. A clock is just a counter. A random number generator might not be unique, unless the nonce is drawn from a large space, and it might or might not be unpredictable: standard library generators often are not cryptographically strong, that is, unpredictable by attackers.

**10. Errors in CFB and OFB** _(course_slide Ch07-Modes o #22)_  
Bullets: OFB: errors do not propagate · CFB: corruption downstream · OFB: stream modification risk

One advantage of OFB is that bit errors in transmission do not propagate: if a bit error occurs in C_1, only the recovered value of P_1 is affected. With CFB, C_1 also serves as input to the shift register, and therefore causes additional corruption downstream. The disadvantage of OFB is that it is more vulnerable to a message stream modification attack than CFB.

**11. OFB as a stream cipher** _(course_slide Ch07-Modes o #23)_  
Bullets: Stream independent of the plaintext · Full blocks: 64 or 128 bits · Many stream ciphers: one byte

OFB has the structure of a typical stream cipher: the generated stream that is XORed with the plaintext is itself independent of the plaintext. One distinction from the stream ciphers is that OFB encrypts plaintext a full block at a time, where typically a block is 64 or 128 bits, while many stream ciphers encrypt one byte at a time.

**12. Summary: CFB and OFB** _(none)_  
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

**3. CTR, drawn** _(course_slide Ch07-Modes o #25)_  
Bullets: T_i: a sequence of counters · C_j = P_j XOR E(K, T_j) · Decrypt with Encrypt too

In the CTR figure, the T_i are a sequence of counters, Counter 1 to Counter N, each encrypted under K. Encryption is C_j = P_j XOR E(K, T_j) for j = 1 to N minus 1, and a partial last block uses only MSB_u of E(K, T_N). Decryption runs the same Encrypt boxes, P_j = C_j XOR E(K, T_j). No box feeds another.

**4. CTR, block by block** _(anim_explainer:block_modes ['CTR', '00000001 00000010', '10110101', '01010101'])_  
Bullets: Encrypt each counter · XOR its plaintext block · Blocks independent

The figure runs CTR mode on two plaintext blocks, with a toy 8-bit cipher. Each counter value is encrypted and XORed with its plaintext block. No block depends on another, so the blocks could be processed in any order, or in parallel.

**5. Advantages of CTR** _(course_slide Ch07-Modes o #27)_  
Bullets: Parallel · Preprocessing · Random access · Provable security

CTR has several advantages. Hardware efficiency: it can be done in parallel, unlike the chaining modes. Software efficiency: parallelism can be used on processors with parallel features. Preprocessing: it does not depend on the plaintext or ciphertext, so the output of the encryption box can be prepared earlier. Random access: a block does not depend on previous blocks. And provable security: it is at least as secure as the other modes.

**6. Feedback in the four modes** _(course_slide Ch07-Modes o #28)_  
Bullets: All but ECB use feedback · CBC, CFB: ciphertext fed back · OFB, CTR: independent of the data

Figure 7.8 compares the feedback. With the exception of ECB, all of the NIST-approved block cipher modes of operation involve feedback: the input register is updated one block at a time by the feedback mechanism. CBC feeds back the ciphertext, XORed with the next plaintext block; CFB feeds the ciphertext into the input register; OFB feeds back the output register; and CTR loads a counter. Both OFB and CTR produce output that is independent of both the plaintext and the ciphertext.

**7. Summary: counter mode** _(none)_  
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

**4. Pseudorandom numbers** _(course_slide Ch08-Stream  #5)_  
Bullets: Deterministic algorithms · Pass many randomness tests · Unbounded-length stream

Cryptographic applications typically use algorithmic techniques for random number generation. These algorithms are deterministic, so the sequences are not statistically random, but if the algorithm is good, the resulting sequences will pass many tests of randomness. They are called pseudorandom numbers, created by pseudorandom number generators, and under most circumstances they perform as well as random numbers would for a given use. A PRNG delivers an unbounded-length sequence: a stream.

**5. TRNG and PRNG sources** _(course_slide Ch08-Stream  #4)_  
Bullets: TRNG: disk, mouse, keystroke timing · /dev/random in Linux · PRNG: output fixed by the seed

A TRNG is based on physical randomness: the operating system can gather disk timing, mouse moves, keystroke timing patterns and disk electrical activity, as /dev/random does in Linux, or a special-purpose device such as a noisy diode can be used. A PRNG takes a fixed value, the seed, and its output bit stream is determined solely by that seed; quite often, the seed is generated by a TRNG.

**6. TRNG, PRNG and PRF** _(course_slide Ch08-Stream  #6)_  
Bullets: TRNG: entropy source to bits · PRNG: seed to open-ended stream · PRF: fixed length, keys and nonces

The figure compares three generators. A TRNG converts a source of true randomness, often referred to as an entropy source, to binary, giving a random bit stream. A PRNG feeds a seed, a fixed value, into a deterministic algorithm, with its output fed back, and produces an open-ended pseudorandom bit stream, the key stream; the output is determined solely by the input value. A PRF takes a seed plus context-specific values and produces a fixed-length pseudorandom value, such as keys and nonces. Quite often, the seed is generated by a TRNG.

**7. Why use a PRNG** _(course_slide Ch08-Stream  #8)_  
Bullets: Seed must be secret · Seed from a TRNG · Stream ciphers need a PRNG

The seed must be secure: if an adversary knows it, they can determine the output, so it must be random or pseudorandom, and is typically generated by a TRNG. If a TRNG is available, why use a PRNG? For a stream cipher, a TRNG is not practical: the sender would need to generate a keystream of bits as long as the plaintext, and then transmit both the keystream and the ciphertext securely.

**8. Summary: random and pseudorandom numbers** _(none)_  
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
Bullets: CTR: key and counter are the seed · Output: the XOR pad · Secure if AES-CTR is

A fast, widely used PRNG uses a block cipher in CTR mode: the key and the initial counter are the seed, and the output is the XOR pad from CTR mode, ignoring the plaintext. If AES-CTR mode is a secure encryption scheme, then this is a secure PRNG.

**5. Or OFB** _(course_slide Ch08-Stream  #10)_  
Bullets: V = the preceding PRNG block · One block at a time · AES: 128 bits at a time

OFB mode can also be used, where the value of V is updated to equal the value of the preceding PRNG block. In both the CTR and OFB cases, pseudorandom bits are produced one block at a time: for AES, 128 bits at a time.

**6. PRNGs versus TRNGs** _(course_slide Ch08-Stream  #11)_  
Bullets: Efficient · Deterministic: reproducible · Periodic: eventually repeats

Compared with TRNGs, PRNGs have three characteristics. They are efficient, meaning they can produce many numbers in a short time. They are deterministic, meaning a given sequence of numbers can be reproduced at a later date if the starting point in the sequence is known. And they are periodic, which means the sequence will eventually repeat itself.

**7. Summary: PRNG algorithms** _(none)_  
Bullets: 

A good PRNG looks uniform and is unpredictable in both directions. The linear congruential generator is simple but predictable; Blum Blum Shub squares mod n and is as hard to predict as factoring; and a block cipher in CTR or OFB mode gives fast, secure pseudorandom blocks.

_Predict (before scene 2):_ A linear congruential generator with m = 32: can its period be longer than 32? → No: a linear congruential generator mod 32 has at most 32 values; here only 4 distinct values appear.  
_Pause and think:_ What is the seed of a PRNG built from AES in CTR mode? → The key and the initial counter.

## Stream ciphers and the one-time pad  (stream_ciphers, section 8.3)

**1. Modern stream ciphers** _(course_slide Ch08-Stream  #12)_  
Bullets: r bits at a time · Plaintext, key and ciphertext streams

In a modern stream cipher, encryption and decryption are done r bits at a time. We have a plaintext bit stream P, a ciphertext bit stream C, and a key bit stream K, in which p_i, c_i and k_i are r-bit words. Each r-bit word of the plaintext stream is enciphered using an r-bit word of the key stream, to create the corresponding r-bit word of the ciphertext stream.

**2. The general idea, drawn** _(course_slide Ch08-Stream  #14)_  
Bullets: p_i with k_i gives c_i · Same key stream decrypts

The figure draws it: the plaintext words p_1, p_2, up to p_n go into encryption with the key stream k_1 up to k_n, producing c_1 up to c_n; decryption, fed the same key stream, turns them back into p_1 up to p_n.

**3. Why stream ciphers** _(course_slide Ch08-Stream  #15)_  
Bullets: Fast: simple XOR · AES narrowed the gap · Easy in hardware · Issue: making the key stream

Stream ciphers are faster than block ciphers, using simple XOR encryption, although that advantage has diminished, because AES is quite efficient in software, and special hardware instructions and acceleration techniques have made AES faster still. The hardware implementation of a stream cipher is also easier, as with the LFSR, coming later, and stream ciphers are more immune to the corruption of bits during transmission. The main issue in modern stream ciphers is how to generate the key stream.

**4. Generic structure** _(course_slide Ch08-Stream  #13)_  
Bullets: Secret state s · Transition function f · Output function g

A typical stream cipher has three elements: a secret state s, its memory; a state transition function f; and an output function g, which produces the key stream. A secret key K is used to initialize the state, s_0, and may also serve as input to f. Some stream ciphers also include an initialization vector, IV. Encryption is through XOR.

**5. Keystream XOR plaintext** _(explainer:stream_cipher)_  
Bullets: Key -> keystream generator · Plaintext XOR keystream

The figure shows the general idea of a stream cipher: the key drives a keystream generator, and each plaintext bit is XORed with the matching keystream bit to give the ciphertext; XORing the ciphertext with the same keystream gives the plaintext back.

**6. Stream cipher versus one-time pad** _(course_slide Ch08-Stream  #16)_  
Bullets: One-time pad: truly random · Stream cipher: pseudorandom · Never reuse the key stream

The stream cipher is similar to the one-time pad, which uses a random key as long as the message, with a new key for each message. However, the one-time pad uses a genuine random number stream, whereas a stream cipher uses a pseudorandom number stream. And while a block cipher key can be reused, a stream cipher's key stream must never be reused.

**7. Design considerations** _(course_slide Ch08-Stream  #17)_  
Bullets: Large period · Close to truly random · Equal 1s and 0s

The encryption sequence should have a large period: a pseudorandom generator eventually repeats, and the longer the period, the harder the cryptanalysis. The keystream should approximate the properties of a true random number stream as closely as possible, with an approximately equal number of 1s and 0s.

**8. Synchronous and nonsynchronous** _(course_slide Ch08-Stream  #18)_  
Bullets: Synchronous: independent of the data · Nonsynchronous: depends on the data

Modern stream ciphers are divided into two broad categories. In a synchronous stream cipher, the key stream is independent of the plaintext and the ciphertext, as in the one-time pad. In a nonsynchronous stream cipher, each key in the key stream depends on the previous plaintext or ciphertext.

**9. The one-time pad as a synchronous cipher** _(course_slide Ch08-Stream  #19)_  
Bullets: Random bit generator · Key over a secure channel · 1 bit at a time

The one-time pad is the model synchronous stream cipher. A random sequence bit generator makes each key bit k_i, which reaches the receiver over a secure key-exchange channel. Each 1-bit p_i is XORed with k_i, the 1-bit c_i crosses the insecure channel, and the receiver XORs it with the same k_i to get p_i back.

**10. Nonsynchronous examples** _(course_slide Ch08-Stream  #29)_  
Bullets: Key depends on the data · CFB: nonsynchronous · OFB, CTR: synchronous

In a nonsynchronous stream cipher, the key depends on either the plaintext or the ciphertext. Of the previous chapter's modes, CFB is one: its stream depends on the ciphertext. The slide recalls output feedback and counter mode here, but their key streams are independent of the plaintext and ciphertext, which makes them synchronous.

**11. Summary: stream ciphers** _(none)_  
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

**3. A 5-cell design** _(course_slide Ch08-Stream  #22)_  
Bullets: b_5 = b_4 XOR b_2 XOR b_0 · c_1 = c_3 = 0 · Three connections

Example: create a linear feedback shift register with 5 cells in which b_5 = b_4 XOR b_2 XOR b_0. Here c_1 and c_3 are 0, which means there are only three connections, from b_4, b_2 and b_0, into the feedback function, and the output k_i comes from b_0.

**4. A 4-cell example** _(course_slide Ch08-Stream  #23)_  
Bullets: b_4 = b_1 XOR b_0 · Seed 0001, 20 shifts · k_i XOR plaintext

The second example: a linear feedback shift register with 4 cells, in which b_4 = b_1 XOR b_0, shows the output for 20 transitions if the seed is 0001. The key stream generator feeds the XOR of b_1 and b_0 back into b_4 and outputs k_i from b_0, which is XORed with the plaintext to encrypt it.

**5. The LFSR with taps b1 b0** _(anim_explainer:lfsr ['b1 b0', '0001', '20'])_  
Bullets: Seed 0001 · Stream: 10001001101011110001 · Period: 15

The figure runs a 4-cell LFSR whose new bit is the XOR of b1 b0, from the seed 0001, for 20 shifts. Each row shows the cells, the feedback bit and the output bit. The key stream begins 10001001, and in full it is 10001001101011110001. The sequence repeats every 15 bits.

**6. The table, first half** _(course_slide Ch08-Stream  #24)_  
Bullets: Initial: b_4 = 1, then 0001 · First output: 1 · First ten: 1000100110

The table lists the cell values and the key sequence. The initial state has b_3 to b_0 = 0001, so b_4 = 1. The key bits for the first ten states are 1, 0, 0, 0, 1, 0, 0, 1, 1, 0.

**7. The table, second half** _(course_slide Ch08-Stream  #25)_  
Bullets: Next ten: 1011110001 · Fifteenth state: back to the start · Then it repeats

The next ten give 1, 0, 1, 1, 1, 1, 0, 0, 0, 1. The fifteenth state returns to the initial cells, so from then on the key bits repeat: the last five match the first five.

**8. The maximum period** _(course_slide Ch08-Stream  #26)_  
Bullets: Periodic key stream · Maximum period: 2^m - 1

The key stream looks random at first glance, but the sequence is periodic: the key stream of an LFSR is a pseudorandom sequence repeated after N bits. The maximum period of an LFSR is 2^m minus 1, and it is reached when the characteristic polynomial is primitive.

**9. Getting the maximum period** _(course_slide Ch08-Stream  #27)_  
Bullets: Characteristic polynomial, degree m · Primitive: period 2^m - 1 · x^4 + x + 1: period 15

The characteristic polynomial of an LFSR is a polynomial of degree m representing it, with binary coefficients. From b_m = c_(m-1) b_(m-1) XOR down to c_0 b_0, write x^m = c_(m-1) x^(m-1) + up to c_0 x^0, and, because addition and subtraction are the same in this field, move all terms to one side. The example's polynomial, x^4 + x + 1, is primitive, so its period reaches the maximum, 2^4 minus 1 = 15.

**10. Nonlinear feedback** _(course_slide Ch08-Stream  #28)_  
Bullets: Nonlinear feedback · No theory for the maximum period

A nonlinear feedback shift register has the same structure as an LFSR, except that b_m is a nonlinear function of the other bits: its coefficients may be variables, as in B5 = B4 XOR B3 B2. NFSRs are not common, because there is no mathematical foundation for making an NFSR with the maximum period.

**11. Summary: linear feedback shift registers** _(none)_  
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

**5. The handout's swaps** _(none)_  
Bullets: T = 1 2 3 6 1 2 3 6 · j = 1, 3, 0, 6, 3, 2, 5, 2 · S = 2 3 7 4 6 0 1 5

The course handout steps through it by hand. S starts as 0 to 7 and T as 1 2 3 6 1 2 3 6. For i = 0, j = 1, so S[0] and S[1] swap: 1 0 2 3 4 5 6 7. Then j = 3, 0, 6, 3, 2, 5 and 2 for i = 1 to 7, and after the last swap S = 2 3 7 4 6 0 1 5.

**6. The keystream** _(course_slide Ch08-Stream  #33)_  
Bullets: i, j update; swap · k = S[(S[i] + S[j]) mod 256] · Discard the first 256 bytes

Once S is initialized, the input key is no longer used. For each keystream byte, with i and j starting at 0: i = (i + 1) mod 256, j = (j + S[i]) mod 256, swap S[i] and S[j], t = (S[i] + S[j]) mod 256, and the keystream byte is k = S[t]. The keystream bytes are used like a one-time pad. The first 256 bytes should be discarded; otherwise a related key attack exists.

**7. The handout's keystream** _(none)_  
Bullets: First k = 5: 5 XOR 1 = 4 · K = 5 1 0 1 · C = 4 3 2 3

In the handout, the first iteration has i = 1 and j = 3, swaps them, and t = 7, so k = S[7] = 5, and 5 XOR 1 = 101 XOR 001 = 100 = 4. The next three give k = 1, 0 and 1, so the keystream is 5 1 0 1, and the ciphertext of 1 2 2 2 is 4 3 2 3: in binary, 100 011 010 011.

**8. Strength of RC4** _(course_slide Ch08-Stream  #34)_  
Bullets: Weaknesses found · RFC 7465: no RC4 in TLS · NIST prohibits it

Recent cryptanalysis of RC4 discovered weaknesses that reduce the effort to discover the key or to recover repeatedly encrypted plaintexts. None of these is practical against RC4 with a reasonable key length, such as 128 bits. Still, the IETF issued RFC 7465, prohibiting the use of RC4 in TLS, and NIST also prohibited RC4 for government use.

**9. Summary: RC4** _(none)_  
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

**4. Terminology** _(course_slide Ch09-Public- #5)_  
Bullets: Asymmetric keys: complementary pair · Certificate: CA binds name to key · PKI: issue, maintain, revoke

Table 9.1, from NIST's glossary, fixes the terms. Asymmetric keys are two related keys, a public key and a private key, used for complementary operations, such as encryption and decryption, or signature generation and signature verification. A public key certificate is a digital document, issued and digitally signed by the private key of a Certification Authority, that binds the name of a subscriber to a public key. A public key cryptographic algorithm uses the two related keys, and deriving the private key from the public key is computationally infeasible. A public key infrastructure, PKI, is the set of policies, processes, platforms and software used to issue, maintain and revoke public key certificates.

**5. Two problems, one breakthrough** _(course_slide Ch09-Public- #6)_  
Bullets: Key distribution without a KDC · Digital signatures · Diffie and Hellman, 1976

Public-key cryptography grew from an attempt to attack two of the most difficult problems of symmetric encryption. Key distribution: how to have secure communications in general without having to trust a KDC with your key. And digital signatures: how to verify that a message comes intact from the claimed sender. Whitfield Diffie and Martin Hellman, at Stanford University, achieved a breakthrough in 1976 with a method that addressed both problems and was radically different from all previous approaches.

**6. Six ingredients** _(course_slide Ch09-Public- #7)_  
Bullets: Plaintext, ciphertext · Encryption, decryption algorithms · Public key, private key

A public-key encryption scheme has six ingredients. The plaintext, the readable message or data fed into the algorithm. The encryption algorithm, which performs various transformations on the plaintext. The public key and the private key, a pair where one is used for encryption and the other for decryption. The ciphertext, the scrambled message produced as output. And the decryption algorithm, which accepts the ciphertext and the matching key and produces the original plaintext.

**7. Four steps** _(course_slide Ch09-Public- #8)_  
Bullets: 1. Generate a key pair · 2. Publish the public key · 3. Encrypt with Alice's public key · 4. Alice decrypts privately

It works in four steps. One: each user generates a pair of keys. Two: each user places one of the two keys, the public key, in a public register or other accessible file, and keeps the companion key private. Three: if Bob wishes to send a confidential message to Alice, Bob encrypts the message using Alice's public key. Four: when Alice receives the message, she decrypts it using her private key. No other recipient can decrypt the message, because only Alice knows Alice's private key.

**8. Conventional versus public-key** _(course_slide Ch09-Public- #9)_  
Bullets: Conventional: one shared secret key · Public-key: a matched pair · One key kept secret

Table 9.2 compares the two. Conventional encryption needs the same algorithm with the same key for encryption and decryption, and the sender and receiver must share the algorithm and the key; for security, the key must be kept secret. Public-key encryption uses one algorithm for encryption and a related one for decryption, with a pair of keys, and the sender and receiver each have one of the matched pair; for security, one of the two keys must be kept secret. In both, it must be impossible, or at least impractical, to decipher a message without the secret key, even knowing the algorithm, samples of ciphertext and, for public keys, the other key.

**9. Secrecy, drawn** _(course_slide Ch09-Public- #10)_  
Bullets: Y = E[PU_b, X] · X = D[PR_b, Y] · Adversary knows E and D, not PR

For secrecy, source A takes the message X = [X1, X2, up to X_M], whose M elements are letters in some finite alphabet, and computes Y = E[PU_b, X] with B's public key. B recovers X = D[PR_b, Y] with B's private key, made by B's key pair source. The cryptanalyst sees Y and is assumed to know the encryption and decryption algorithms, but not the private keys; in fact, the goal is to get PR_a or PR_b.

**10. Authentication, drawn** _(course_slide Ch09-Public- #11)_  
Bullets: Y = E[PR_a, X] · Source and integrity · No confidentiality

For authentication, A encrypts using A's private key, Y = E[PR_a, X], and B decrypts using A's public key, X = D[PU_a, Y]. The message is authenticated both in terms of source and in terms of data integrity. Note that the entire message is encrypted, which costs storage and time, and that this encryption does not provide confidentiality, since anyone has A's public key.

**11. Secrecy and authentication** _(course_slide Ch09-Public- #12)_  
Bullets: Secrecy: receiver's public key · Authentication: sender's private key · Both: Z = E(PUb, E(PRa, X))

To get both, A encrypts first with its own private key and then with B's public key: Z = E(PU_b, E(PR_a, X)), and B decrypts with X = D(PU_a, D(PR_b, Z)).

**12. Applications and requirements** _(course_slide Ch09-Public- #13)_  
Bullets: Encryption/decryption · Digital signature · Key exchange

Public-key cryptosystems serve three categories: encryption and decryption, with the recipient's public key; digital signatures, signed with the sender's private key; and key exchange, where two sides cooperate to exchange a session key. Some algorithms suit all three, others only one or two.

**13. Which algorithm does what** _(course_slide Ch09-Public- #14)_  
Bullets: RSA, elliptic curve: all three · Diffie-Hellman: key exchange only · DSS: signatures only

Table 9.3 shows which. RSA and elliptic curve do all three: encryption and decryption, digital signature and key exchange. Diffie-Hellman does only key exchange. DSS does only digital signatures.

**14. Requirements** _(course_slide Ch09-Public- #15)_  
Bullets: Easy: make keys, encrypt, decrypt · Infeasible: private key from public · Keys work in either order

The algorithms must fulfill these conditions. It is computationally easy for a party B to generate a pair, public key PU_b and private key PR_b; easy for a sender A, knowing the public key and the message, to generate the ciphertext; and easy for the receiver B to decrypt it with the private key. It is computationally infeasible for an adversary, knowing the public key, to determine the private key, and infeasible, knowing the public key and a ciphertext, to recover the original message. And the two keys can be applied in either order.

**15. Trap-door one-way functions** _(course_slide Ch09-Public- #16)_  
Bullets: One-way: easy forward, infeasible back · Trap door k makes it easy · Basis of public-key schemes

This needs a trap-door one-way function. A one-way function maps a domain into a range so that every function value has a unique inverse, where computing Y = f(X) is easy but computing X = f inverse of Y is infeasible. A trap-door one-way function is a family of invertible functions f_k: Y = f_k(X) is easy if k and X are known; X = f_k inverse of Y is easy if k and Y are known; and infeasible if Y is known but k is not. A practical public-key scheme depends on a suitable trap-door one-way function.

**16. Public-key cryptanalysis** _(course_slide Ch09-Public- #17)_  
Bullets: Brute force: keys over 1024 bits · Too slow for bulk data · Probable-message attack: add random bits

A public-key scheme is vulnerable to brute force, as with symmetric encryption, and the countermeasure is large keys, over 1024 bits. The trade-off: the key must be small enough for practical encryption and decryption, and proposed key sizes make it too slow for general-purpose use, so public-key encryption is currently confined to key management and signature applications. Another attack computes the private key from the public key; it has not been mathematically proven infeasible for any particular algorithm. Finally, there is the probable-message attack on short messages: simply try all possible messages with the public key and match the transmitted ciphertext. Appending some random bits to simple messages thwarts it.

**17. Summary: public-key principles** _(none)_  
Bullets: 

Public-key cryptography gives each user a public key, for encrypting and verifying, and a private key, for decrypting and signing, that cannot be derived from it. It supports secrecy, authentication, digital signatures and key exchange, all built on trap-door one-way functions.

_Predict (before scene 8):_ To prove a message came from A, which key does A use: A's private key or B's public key? → A's private key; anyone verifies with A's public key.  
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

**4. The course example** _(course_slide Ch09-Public- #27)_  
Bullets: c: the exponent so far · f: the result so far · 7^560 mod 561 = 1

The algorithm keeps c, which ends as the value of the exponent, and f, the result: c starts at 0 and f at 1, and for each bit from the left, c doubles and f is squared mod n; on a 1 bit, c increases by 1 and f is multiplied by a. With a = 7, b = 560 = 1000110000 and n = 561, c runs 1, 2, 4, 8, 17, 35, 70, 140, 280, 560, and f runs 7, 49, 157, 526, 160, 241, 298, 166, 67, 1. So 7^560 mod 561 = 1.

**5. Key generation** _(course_slide Ch09-Public- #28)_  
Bullets: Pick primes p and q · Choose e, compute d · Large, efficient primes

Before using a public-key cryptosystem, each participant must generate a pair of keys: determine two prime numbers p and q, select either e or d, and calculate the other. Because n = p q will be known to any potential adversary, the primes must be chosen from a sufficiently large set, and the method for finding large primes must be reasonably efficient.

**6. Picking a prime** _(course_slide Ch09-Public- #29)_  
Bullets: Random odd n · Random a < n · Probabilistic test, repeated

To pick a prime: pick an odd integer n at random; pick an integer a less than n at random; perform the probabilistic primality test, such as Miller-Rabin, with a as a parameter, and if n fails, reject it and go back to step 1. If n has passed a sufficient number of tests, accept n; otherwise, go to step 2.

**7. Summary: computing RSA** _(none)_  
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

**3. Progress in factoring** _(course_slide Ch09-Public- #32)_  
Bullets: 512 bits: 1999 · 663 bits: 2005 · 768 bits: 2009

Table 9.5 tracks progress in RSA factorization. A 100-digit number, 332 bits, was factored in April 1991; 129 digits, 428 bits, in April 1994; 155 digits, 512 bits, in August 1999; 200 digits, 663 bits, in May 2005; and 232 digits, 768 bits, in December 2009. So RSA keys must stay well ahead of these sizes.

**4. Timing attacks** _(course_slide Ch09-Public- #33)_  
Bullets: Kocher: measure decryption time · Ciphertext-only · Time reveals the key's bits

Paul Kocher demonstrated that a snooper can determine a private key by keeping track of how long a computer takes to decipher messages. Timing attacks apply not just to RSA, but to other public-key systems too, and they are alarming for two reasons: they come from a completely unexpected direction, and they are ciphertext-only attacks. Modular exponentiation is done bit by bit, with an extra modular multiplication only on the 1 bits, so the running time reveals the bits.

**5. Countermeasures** _(course_slide Ch09-Public- #34)_  
Bullets: Constant exponentiation time · Random delay · Blinding

There are three countermeasures. Constant exponentiation time: ensure all exponentiations take the same time before returning a result, a simple fix that degrades performance. Random delay: add a random delay to confuse the timing attack. Blinding: multiply the ciphertext by a random number before performing exponentiation, which prevents the attacker from knowing which ciphertext bits are being processed.

**6. Chosen ciphertext attacks** _(course_slide Ch09-Public- #35)_  
Bullets: Adversary picks ciphertexts · Gets the plaintexts · Counter: padding such as OAEP

In a chosen ciphertext attack, the adversary chooses a number of ciphertexts and is given the corresponding plaintexts, decrypted with the target's private key. The adversary exploits properties of RSA, selecting blocks of data that, once processed with the private key, yield the information needed for cryptanalysis. To counter it, practical RSA pads the plaintext with a random, structured encoding before encryption, such as OAEP.

**7. The chapter's map** _(course_slide Ch09-Public- #36)_  
Bullets: Public-key principles and requirements · RSA: algorithm, computation, security

The chapter's summary lists its two halves. Public-key cryptosystems: their principles, their applications, the requirements for public-key cryptography, and public-key cryptanalysis. And the RSA algorithm: the description of the algorithm, its computational aspects, and the security of RSA.

**8. Summary: the security of RSA** _(none)_  
Bullets: 

RSA can be attacked by brute force, by factoring n, by timing the decryption, by inducing hardware faults, or with chosen ciphertexts. Large keys defeat brute force and factoring, constant time, random delays and blinding defeat timing attacks, and padding defeats chosen ciphertext attacks.

_Predict (before scene 3):_ Can an attacker who measures only how long RSA decryption takes learn the private key? → Yes: that is a timing attack, as Kocher showed.  
_Pause and think:_ What does blinding do against RSA timing attacks? → It multiplies the ciphertext by a random number before exponentiation, hiding which bits are processed.
