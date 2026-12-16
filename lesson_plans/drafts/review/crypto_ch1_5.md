# Cryptography, chapters 1-5 (textbook)

## Cybersecurity, information and network security  (security_concepts, section 1.1)

**1. Cybersecurity** _(none)_  
Bullets: Tools, policies, safeguards, training · Protects the cyber environment · Assets: devices, people, data

Cybersecurity is the collection of tools, policies, security concepts, safeguards, guidelines, risk management approaches, actions, training, best practices, assurance and technologies that can be used to protect the cyber environment, and the assets of organizations and users. Those assets include connected computing devices, personnel, infrastructure, applications, services, telecommunications systems, and the information transmitted or stored in the cyber environment.

**2. Information and network security** _(none)_  
Bullets: Information security: confidentiality, integrity, availability · Network security: protect networks and services

Cybersecurity has two subsets. Information security preserves the confidentiality, integrity and availability of information; it may also involve authenticity, accountability, non-repudiation and reliability. Network security protects networks and their services from unauthorized modification, destruction or disclosure, and makes sure the network performs its critical functions correctly, with no harmful side effects.

**3. Why security is hard** _(none)_  
Bullets: Mechanisms are complex · Secret information must be distributed · Attacker needs one weakness · Often an afterthought

Security is not as simple as it first appears. The requirements sound straightforward, but the mechanisms that meet them are often complex, and designers must always consider potential attacks on those very mechanisms. The procedures are often counterintuitive. Mechanisms involve more than one algorithm or protocol, and they need secret information, such as keys, which raises the question of how it is created, distributed and protected. It is a battle of wits between an attacker, who needs to find one weakness, and a designer, who must close them all. And security is too often an afterthought, added after the design is complete.

**4. Summary: security concepts** _(none)_  
Bullets: 

Cybersecurity protects the assets of a cyber environment. Information security keeps information confidential, intact and available, and network security protects networks and their services. Security is hard because its mechanisms are complex, depend on secrets, and face an attacker who needs only one weakness.

_Predict (before scene 3):_ In cybersecurity, who has the easier job: the attacker or the designer? → The attacker: one weakness is enough, while the designer must close them all.  
_Pause and think:_ What are the two subsets of cybersecurity? → Information security and network security.

## Security objectives: the CIA triad  (cia_triad, section 1.2)

**1. Three security objectives** _(explainer:cia_triad)_  
Bullets: Confidentiality · Integrity · Availability

Three key objectives sit at the heart of computer security, and the figure draws them as the CIA triad: confidentiality, integrity and availability, each with an example. Confidentiality means that private or confidential information is not made available or disclosed to unauthorized individuals. Integrity means that information and programs are changed only in a specified and authorized manner. Availability means that systems work promptly and service is not denied to authorized users.

**2. Confidentiality and integrity in detail** _(none)_  
Bullets: Data confidentiality and privacy · Data integrity and system integrity

Confidentiality covers two concepts: data confidentiality, and privacy, which means that individuals control what information related to them may be collected and stored, and by whom. Integrity also covers two concepts: data integrity, and system integrity, which means that a system performs its intended function, free from deliberate or inadvertent unauthorized manipulation.

**3. Beyond the triad** _(none)_  
Bullets: Authenticity: genuine and verifiable · Accountability: actions traced to an entity

Two more objectives are often added. Authenticity means being genuine, verifiable and trusted: users are who they say they are, and each input comes from a trusted source. Accountability means that the actions of an entity can be traced uniquely to that entity, which supports non-repudiation, deterrence, fault isolation and legal action.

**4. Levels of impact** _(none)_  
Bullets: Low: limited effect · Moderate: serious effect · High: severe or catastrophic

FIPS 199 rates the potential loss of each objective at three levels, low, moderate and high, for limited, serious, and severe or catastrophic harm. A student grade database, for example, needs high confidentiality, while a university's public web site mostly needs integrity and availability.

**5. Summary: the CIA triad** _(none)_  
Bullets: 

Security has three core objectives: confidentiality keeps information from unauthorized eyes, integrity allows only authorized changes, and availability keeps service running for authorized users. Authenticity and accountability complete the picture, and the impact of losing each one is graded low, moderate or high.

_Predict (before scene 1):_ An attacker changes a student's grade in the database without reading anything else. Which CIA objective is broken? → Integrity.  
_Pause and think:_ Which CIA triad objective does a denial of service attack break? → Availability.

## Security attacks: passive and active  (security_attacks, section 1.3)

**1. Passive and active attacks** _(explainer:security_attacks)_  
Bullets: Passive: Eve reads · Active: Eve changes

The figure contrasts the two kinds of security attacks. In a passive attack, Eve only reads Alice's message to Bob; in an active attack, she changes it. A passive attack tries to learn or use information from the system without affecting its resources.

**2. Passive attacks** _(none)_  
Bullets: Release of message contents · Traffic analysis · Hard to detect: prevent with encryption

Passive attacks eavesdrop on, or monitor, transmissions. There are two types. Release of message contents: a telephone conversation, an email or a file may hold sensitive information. Traffic analysis: even when the contents are encrypted, an opponent can observe the pattern of messages, the location and identity of the communicating hosts, and the frequency and length of messages, and guess the nature of the communication. Passive attacks are very difficult to detect, because they do not alter the data, so the emphasis is on prevention, usually by means of encryption.

**3. Active attacks** _(none)_  
Bullets: Masquerade · Replay · Modification of messages · Denial of service

Active attacks modify the data stream or create a false stream, in four categories. Masquerade: one entity pretends to be a different entity. Replay: data is captured passively and retransmitted later to produce an unauthorized effect. Modification of messages: some portion of a legitimate message is altered, delayed or reordered. Denial of service: the normal use or management of communications facilities is prevented or inhibited. Active attacks are difficult to prevent absolutely, so the goal is to detect them and recover from any disruption.

**4. Summary: security attacks** _(none)_  
Bullets: 

A passive attack only listens, by reading message contents or analyzing traffic; it is hard to detect, so we prevent it with encryption. An active attack changes things, by masquerade, replay, modification or denial of service; it is hard to prevent, so we detect it and recover.

_Predict (before scene 2):_ An opponent cannot read encrypted messages but notes who talks to whom and how often. Which passive attack is this? → Traffic analysis.  
_Pause and think:_ Why is the emphasis on prevention for passive attacks but on detection for active attacks? → Passive attacks alter nothing, so they are hard to detect; active attacks are hard to prevent absolutely.

## Security services and mechanisms  (security_services_mechanisms, section 1.4)

**1. Security services** _(none)_  
Bullets: Provided by a protocol layer · Implements security policies · Built from mechanisms

X.800 defines a security service as a service provided by a protocol layer of communicating open systems that ensures adequate security of the systems or of data transfers. RFC 4949 calls it a processing or communication service that a system provides to give a specific kind of protection to system resources. Security services implement security policies, and they are implemented by security mechanisms.

**2. Authentication and access control** _(none)_  
Bullets: Peer entity authentication · Data origin authentication · Access control

Authentication assures that a communicating entity is the one it claims to be. Peer entity authentication confirms the identity of a peer in a connection, and data origin authentication confirms the source of a data unit. Access control prevents the unauthorized use of a resource: who can have access, under what conditions, and what they may do.

**3. Confidentiality, integrity and nonrepudiation** _(none)_  
Bullets: Data confidentiality · Data integrity · Nonrepudiation · Availability service

Data confidentiality protects data from unauthorized disclosure, including traffic flow confidentiality. Data integrity assures that data received is exactly as sent by an authorized entity, with no modification, insertion, deletion or replay. Nonrepudiation protects against denial by one of the entities in a communication: the receiver can prove that the alleged sender sent the message, and the sender can prove that the alleged receiver received it. The availability service protects a system so that it stays available.

**4. Security mechanisms** _(none)_  
Bullets: Specific: encipherment, digital signature, traffic padding · Pervasive: audit trail, recovery

X.800 lists the mechanisms that provide these services. Specific security mechanisms include encipherment, digital signature, access control, data integrity, authentication exchange, traffic padding, routing control and notarization. Pervasive security mechanisms are not specific to any protocol layer: trusted functionality, security labels, event detection, security audit trail and security recovery.

**5. Summary: security services and mechanisms** _(none)_  
Bullets: 

Security services say what protection is given: authentication, access control, data confidentiality, data integrity, nonrepudiation and availability. Security mechanisms say how: encipherment, digital signatures, traffic padding, notarization and more, plus pervasive mechanisms such as audit trails.

_Predict (before scene 3):_ Which security service, among the X.800 security services, protects against a sender who denies sending a message? → Nonrepudiation, a security service.  
_Pause and think:_ Which security service confirms the source of a data unit? → Data origin authentication.

## A model for network security  (network_security_model, section 1.5)

**1. The network security model** _(none)_  
Bullets: Security-related transformation · Shared secret information · Trusted third party

In the model for network security, a message is transferred from one party to another across some sort of internet. The two principals cooperate by establishing a logical information channel. Security has two components: a security-related transformation of the message, such as encryption, which makes it unreadable by the opponent, and some secret information shared by the two principals and unknown to the opponent, such as an encryption key. A trusted third party may distribute the secret information, or arbitrate disputes.

**2. Four basic tasks** _(none)_  
Bullets: 1. Design the algorithm · 2. Generate the secret · 3. Distribute the secret · 4. Specify a protocol

This model gives four basic tasks in designing a security service. First, design an algorithm for the security-related transformation, one that an opponent cannot defeat. Second, generate the secret information to be used with the algorithm. Third, develop methods for the distribution and sharing of the secret information. Fourth, specify a protocol for the two principals that uses the algorithm and the secret information to achieve a particular security service.

**3. The network access security model** _(none)_  
Bullets: Opponents: hackers, viruses, worms · Gatekeeper function · Internal security controls

A second model protects an information system from unwanted access, by hackers, or by software such as viruses and worms. Its opponents face two lines of defense. A gatekeeper function, such as password-based login procedures, screens out unauthorized users. Behind it, internal security controls monitor activity and analyze the stored information to detect unwanted intruders.

**4. Summary: network security models** _(none)_  
Bullets: 

To protect a message in transit, the principals combine a security-related transformation with shared secret information, possibly from a trusted third party, which leads to four design tasks. To protect a system from unwanted access, a gatekeeper screens users, and internal controls catch intruders.

_Predict (before scene 3):_ In the network access security model, what screens out unauthorized users first? → A gatekeeper function, such as password-based login procedures.  
_Pause and think:_ In the network security model, what are the four basic tasks in designing a security service? → Design the algorithm, generate the secret information, distribute it, and specify the protocol.

## Divisibility and the Euclidean algorithm  (divisibility_gcd, section 2.1)

**1. Divisibility and the division algorithm** _(none)_  
Bullets: b divides a: a = m x b · a = qn + r, 0 <= r < n

We say that a nonzero b divides a if a = m times b for some integer m; then b is a divisor of a. For example, the positive divisors of 24 are 1, 2, 3, 4, 6, 8, 12 and 24. The division algorithm says that for any integer a and positive integer n, we can write a = q n + r, with a quotient q and a remainder r where 0 is less than or equal to r, and r is less than n. For example, 11 = 1 times 7 plus 4.

**2. The greatest common divisor** _(none)_  
Bullets: gcd: the largest common divisor · Relatively prime: gcd = 1

The greatest common divisor of a and b, gcd(a, b), is the largest integer that divides both a and b. For example, gcd(60, 24) = 12. Two integers are relatively prime if their only common positive divisor is 1, so gcd(a, b) = 1: 8 and 15 are relatively prime, although neither is prime.

**3. The Euclidean algorithm** _(none)_  
Bullets: gcd(a, b) = gcd(b, a mod b) · Repeat until remainder 0 · Last nonzero remainder = gcd

The Euclidean algorithm finds the gcd quickly, using one fact: gcd(a, b) = gcd(b, a mod b). So we divide, keep the divisor and the remainder, and divide again, until the remainder is 0. The last nonzero remainder is the gcd.

**4. Euclid's table for gcd(710, 310)** _(anim_explainer:gcd ['710', '310'])_  
Bullets: 710 = 2 times 310 plus 90 · 4 divisions · gcd = 10

The table computes gcd(710, 310) one division per row. First, 710 = 2 times 310 plus 90. Then the divisor and the remainder move down, and we divide again: 710 = 2 times 310 plus 90, then 310 = 3 times 90 plus 40, then 90 = 2 times 40 plus 10, then 40 = 4 times 10 plus 0. After 4 divisions, the remainder is 0, so the gcd is the last nonzero remainder: gcd(710, 310) = 10.

**5. Summary: divisibility and the gcd** _(none)_  
Bullets: 

Every division gives a quotient and a remainder smaller than the divisor. The gcd is the largest common divisor, and the Euclidean algorithm finds it by replacing the pair a, b with b, a mod b until the remainder is 0.

_Predict (before scene 3):_ How would you find gcd(710, 310) faster than listing all divisors? → Euclid: gcd(a, b) = gcd(b, a mod b), repeated until the remainder is 0.  
_Pause and think:_ In the Euclidean algorithm, which number is the gcd? → The last nonzero remainder.

## Modular arithmetic  (modular_arithmetic, section 2.2)

**1. The modulus** _(none)_  
Bullets: a mod n: the remainder · -11 mod 7 = 3 · 73 ≡ 4 (mod 23)

For a positive integer n, a mod n is the remainder when a is divided by n. So 11 mod 7 = 4, and for a negative number the remainder is still between 0 and n minus 1: minus 11 mod 7 = 3, because minus 11 = minus 2 times 7 plus 3. Two integers are congruent modulo n if they have the same remainder: 73 is congruent to 4 modulo 23, written 73 ≡ 4 (mod 23).

**2. Properties of modular arithmetic** _(none)_  
Bullets: Reduce at any step · (11 + 15) mod 8 = 2 · Same for multiplication

Modular arithmetic lets us reduce at any step. (a + b) mod n = [(a mod n) + (b mod n)] mod n, and the same holds for subtraction and multiplication. For example, with n = 8: (11 + 15) mod 8 = 26 mod 8 = 2, and [(11 mod 8) + (15 mod 8)] mod 8 = (3 + 7) mod 8 = 2 as well. RSA uses this property to keep its numbers small.

**3. Z_n and inverses** _(none)_  
Bullets: Z_n = {0, ..., n - 1} · Inverse exists iff gcd(a, n) = 1 · Z_8: 2 has no inverse

Z_n is the set of residues, 0 to n minus 1. In Z_n, every number has an additive inverse: the number that adds to 0 mod n. But a multiplicative inverse, the number that multiplies to 1 mod n, exists only when the number is relatively prime to n. In Z_8, 3 times 3 = 9, which is 1 mod 8, so 3 is its own inverse; but 2 has no inverse, because gcd(2, 8) = 2. In Z_p, for a prime p, every nonzero number has an inverse.

**4. Summary: modular arithmetic** _(none)_  
Bullets: 

a mod n is the remainder after division by n, and numbers with the same remainder are congruent. We can reduce mod n before or after adding, subtracting or multiplying. In Z_n, a number has a multiplicative inverse only if it is relatively prime to n.

_Predict (before scene 1):_ What is -11 mod 7 in modular arithmetic: -4 or 3? → 3: the remainder is always between 0 and n - 1.  
_Pause and think:_ In modular arithmetic, why does 2 have no multiplicative inverse mod 8? → Because gcd(2, 8) = 2, not 1.

## Extended Euclidean algorithm and modular inverses  (extended_euclid_inverse, section 2.2)

**1. The extended Euclidean algorithm** _(none)_  
Bullets: ax + by = gcd(a, b) · Euclid plus columns x and y

The extended Euclidean algorithm finds the gcd and also two integers x and y such that a x + b y = gcd(a, b). It runs the same divisions as Euclid, and keeps two more columns, x and y, that write each remainder as a combination of a and b.

**2. The table for 1759 and 550** _(anim_explainer:extended_euclid ['1759', '550'])_  
Bullets: gcd = 1 · x = -111, y = 355

The extended Euclidean table for a = 1759 and b = 550 has the columns r, q, x and y. Each new row is the row two above minus q times the row above. The remainders end with gcd = 1, and that row's x and y are x = -111 and y = 355. Check: 1759 times -111 plus 550 times 355 = 1.

**3. From the table to an inverse** _(none)_  
Bullets: ax + by = 1 · b y ≡ 1 (mod a) · y mod a is the inverse of b

When gcd(a, b) = 1, the same equation gives a modular inverse. a x + b y = 1 means that b y is congruent to 1 modulo a, so y mod a is the multiplicative inverse of b modulo a. Here, gcd = 1, and the inverse of 550 modulo 1759 is 355 mod 1759. RSA finds its private exponent d the same way.

**4. Summary: extended Euclid and inverses** _(none)_  
Bullets: 

The extended Euclidean algorithm writes the gcd as a x + b y. When the gcd is 1, y mod a is the multiplicative inverse of b modulo a, which is how RSA, and AES's S-box over GF(2^8), find their inverses.

_Predict (before scene 2):_ With the extended Euclidean algorithm for 1759 and 550, what will the gcd be? → 1.  
_Pause and think:_ When does a modular inverse of b modulo a exist? → Only when gcd(a, b) = 1.

## Prime numbers and factorization  (prime_numbers, section 2.3)

**1. Prime numbers** _(none)_  
Bullets: Only divisors: 1 and p · 25 primes under 100

An integer p greater than 1 is a prime number if and only if its only divisors are plus or minus 1 and plus or minus p. Prime numbers play a critical role in number theory and in cryptography: the primes under 100 begin 2, 3, 5, 7, 11, 13, and there are 25 of them.

**2. Unique factorization** _(none)_  
Bullets: Fundamental theorem of arithmetic · 91 = 7 x 13 · 3600 = 2^4 x 3^2 x 5^2

Any integer a greater than 1 can be factored in a unique way as a product of primes, each raised to a positive power: this is the fundamental theorem of arithmetic. For example, 91 = 7 times 13, and 3600 = 2^4 times 3^2 times 5^2. Factoring is easy to verify, but finding the factors of a large number is hard, and RSA's security rests on that.

**3. gcd from the factors** _(none)_  
Bullets: 300 = 2^2 x 3 x 5^2 · 18 = 2 x 3^2 · gcd = 2 x 3 = 6

Factorizations make the gcd easy to see: for each prime, take the smaller of the two exponents. For example, 300 = 2^2 times 3 times 5^2, and 18 = 2 times 3^2, so gcd(18, 300) = 2 times 3 = 6. And a number k divides a if every prime's exponent in k is at most its exponent in a.

**4. Summary: prime numbers** _(none)_  
Bullets: 

A prime has no divisors but 1 and itself. Every integer above 1 factors into primes in exactly one way, and the gcd of two numbers takes each prime with its smaller exponent. Multiplying primes is easy; factoring large products is hard.

_Predict (before scene 2):_ Can 3600 be written as a product of prime numbers in two different ways? → No: the prime factorization is unique.  
_Pause and think:_ Using prime factorizations, what is gcd(18, 300)? → 6 = 2 x 3.

## Fermat's and Euler's theorems  (fermat_euler, section 2.4)

**1. Fermat's theorem** _(none)_  
Bullets: Prime p does not divide the base · a^(p - 1) ≡ 1 (mod p)

Fermat's theorem states: if p is prime and a is a positive integer not divisible by p, then a^(p minus 1) is congruent to 1 modulo p. An equivalent form, true for every a, is a^p ≡ a (mod p).

**2. Checking 7^18 mod 19** _(anim_explainer:modular_power ['7', '18', '19'])_  
Bullets: 18 = 10010 in binary · Square, then multiply on 1 bits · Result: 1

Let us check Fermat's theorem with fast modular exponentiation for 7^18 mod 19. The exponent 18 in binary is 10010. The table squares once per bit and multiplies when the bit is 1, reducing mod 19 each time: 4 squarings and 1 multiplications. The result is 1.

**3. Euler's totient function** _(none)_  
Bullets: phi(n): count relatively prime · phi(p) = p - 1 · phi(pq) = (p - 1)(q - 1)

Euler's totient function, phi(n), is the number of positive integers less than n and relatively prime to n. For a prime p, phi(p) = p minus 1. For two distinct primes p and q, phi(p q) = (p minus 1)(q minus 1): phi(21) = 2 times 6 = 12, and the 12 numbers are 1, 2, 4, 5, 8, 10, 11, 13, 16, 17, 19 and 20.

**4. Euler's theorem** _(none)_  
Bullets: a^phi(n) ≡ 1 (mod n) · 3^4 = 81 ≡ 1 (mod 10) · Why RSA works

Euler's theorem generalizes Fermat's: for every a and n that are relatively prime, a^phi(n) ≡ 1 (mod n). For example, a = 3 and n = 10: phi(10) = 4, and 3^4 = 81, which is 1 mod 10. A corollary for n = p q is a^(k phi(n) + 1) ≡ a (mod n), and that is exactly why RSA decryption recovers the message.

**5. Summary: Fermat's and Euler's theorems** _(none)_  
Bullets: 

Fermat's theorem says a^(p minus 1) is 1 mod a prime p. Euler's totient counts the numbers relatively prime to n, with phi(p q) = (p minus 1)(q minus 1), and Euler's theorem, a^phi(n) ≡ 1 mod n, is the reason RSA decryption works.

_Predict (before scene 2):_ By Fermat's theorem, what should 7^18 mod 19 be, without computing it? → 1, since 19 is prime and does not divide 7.  
_Pause and think:_ What is Euler's totient phi(21)? → 12 = (3 - 1)(7 - 1).

## Testing for primality: Miller-Rabin  (miller_rabin, section 2.5)

**1. Testing primality** _(none)_  
Bullets: n - 1 = 2^k q, q odd · Pick a random base · Square roots of 1: only 1 and n - 1

Cryptography needs large primes, and checking them by trial division is far too slow. The Miller-Rabin test is a fast probabilistic test. It writes n minus 1 = 2^k times q, with q odd, picks a random a with 1 less than a, and a less than n minus 1, and uses two properties of a prime n: a^(n minus 1) is 1 mod n, and the only square roots of 1 mod n are 1 and n minus 1.

**2. The test** _(none)_  
Bullets: a^q mod n = 1: inconclusive · Some value = n - 1: inconclusive · Otherwise: composite

So the test computes a^q mod n. If it is 1, the answer is inconclusive: n may be prime. Otherwise it squares repeatedly, j = 0 to k minus 1, and if any a^(2^j q) mod n equals n minus 1, the answer is again inconclusive. If none does, n is certainly composite.

**3. Miller-Rabin for n = 1729, a = 671** _(anim_explainer:miller_rabin ['1729', '671'])_  
Bullets: 1728 = 2^6 x 27 · Sequence: 1084, 1065, 1, 1, 1, 1 · Verdict: composite

For n = 1729: n minus 1 = 1728 = 2^6 times 27. With a = 671, a^q mod n = 1084, and squaring gives the sequence 1084, 1065, 1, 1, 1, 1. The verdict is: composite.

**4. Repeating the test** _(none)_  
Bullets: Composite passes: < 1/4 · t tests: < 4^(-t)

A composite n passes the test for a random a with probability less than 1 over 4. So repeating it t times with different random values of a, a composite passes all t tests with probability less than 4^(minus t): with t = 10, less than 10^(minus 6). A number that passes many tests is accepted as prime.

**5. Summary: Miller-Rabin** _(none)_  
Bullets: 

Miller-Rabin writes n minus 1 as 2^k q and follows a^q, squaring k times. If the sequence never starts at 1 and never reaches n minus 1, n is composite; otherwise n is probably prime, and repeated tests with new values of a make a mistake vanishingly unlikely.

_Predict (before scene 3):_ Miller-Rabin says 'inconclusive'. Does that prove n is prime? → No: n is only probably prime; a composite passes one test with probability below 1/4.  
_Pause and think:_ For Miller-Rabin, how is n - 1 written? → As 2^k times q, with q odd.

## The Chinese remainder theorem  (chinese_remainder, section 2.6)

**1. The Chinese remainder theorem** _(none)_  
Bullets: Pairwise relatively prime moduli · One solution mod M = product

The Chinese remainder theorem says that if the moduli m_1 to m_k are pairwise relatively prime, then the system x ≡ a_i (mod m_i) has exactly one solution modulo M, the product of all the moduli. It lets us work with large numbers through their small residues.

**2. The method** _(none)_  
Bullets: M_i = M / m_i · Inverse of M_i mod m_i · x = sum a_i M_i inv mod M

To find x, compute M, and for each modulus M_i = M divided by m_i. Then find the inverse of M_i modulo m_i. The solution is x = the sum of a_i times M_i times that inverse, all mod M.

**3. Remainders 2, 3, 2 mod 3, 5, 7** _(anim_explainer:chinese_remainder ['2, 3, 2', '3, 5, 7'])_  
Bullets: M = 105 · M_i: 35, 21, 15 · x = 23

The table solves x with remainders 2, 3, 2 for the moduli 3, 5, 7. M = 105, the M_i are 35, 21, 15, and their inverses are 2, 1, 1. Adding the products and reducing mod 105 gives x = 23.

**4. Summary: the Chinese remainder theorem** _(none)_  
Bullets: 

With pairwise relatively prime moduli, a set of remainders fixes exactly one number modulo their product. We find it from each M_i, its inverse, and one sum mod M.

_Predict (before scene 2):_ By the Chinese remainder theorem, how many solutions does x have between 0 and 105? → Exactly one.  
_Pause and think:_ What must be true of the moduli for the Chinese remainder theorem? → They must be pairwise relatively prime.

## Primitive roots and discrete logarithms  (discrete_logarithms, section 2.7)

**1. Powers modulo n** _(none)_  
Bullets: Powers of a repeat · Order: least m with a^m ≡ 1

Consider the powers of an integer a modulo n, where a and n are relatively prime. By Euler's theorem, a^phi(n) ≡ 1 (mod n), so the powers repeat. The order of a is the least positive m with a^m ≡ 1 (mod n), and it always divides phi(n).

**2. Primitive roots** _(none)_  
Bullets: Order = phi(n): primitive root · Powers give every residue · 2 is a primitive root of 19

If the order of a is phi(n), then a is a primitive root of n. For a prime p, the powers of a primitive root, a, a^2, up to a^(p minus 1), are distinct and give every residue from 1 to p minus 1. For example, 2 is a primitive root of 19: its powers mod 19 are 2, 4, 8, 16, 13, 7, 14, 9, 18, 17, 15, 11, 3, 6, 12, 5, 10 and 1.

**3. Discrete logarithms** _(none)_  
Bullets: b ≡ a^i (mod p) · i = dlog_a,p(b) · dlog of 3, base 2, mod 19 = 13

Because the powers of a primitive root a reach every residue, for any b there is a unique exponent i with b ≡ a^i (mod p), between 0 and p minus 1. This exponent is the discrete logarithm, dlog_a,p(b). For example, dlog of 3 to base 2 modulo 19 is 13, because 2^13 = 8192, which is 3 mod 19.

**4. A one-way function** _(none)_  
Bullets: Exponentiation: easy · Discrete logarithm: infeasible · Basis of Diffie-Hellman

Computing a^i mod p is easy with fast exponentiation. But for a large prime p, finding i from a^i mod p, the discrete logarithm, is considered infeasible: no efficient algorithm is known. This one-way property is the basis of Diffie-Hellman key exchange and of the ElGamal and DSA schemes.

**5. Summary: primitive roots and discrete logarithms** _(none)_  
Bullets: 

A primitive root's powers run through every residue modulo a prime, so every residue has a discrete logarithm. Raising to a power is easy, but taking a discrete logarithm is hard, and public-key schemes such as Diffie-Hellman build on that gap.

_Predict (before scene 3):_ Given the primitive root 2 modulo 19, which power of 2 gives 3? Try a guess before the discrete logarithm scene. → 13: 2^13 = 8192 ≡ 3 (mod 19).  
_Pause and think:_ Why are discrete logarithms useful in cryptography? → Exponentiation mod p is easy, but the discrete logarithm is infeasible for large p.

## The symmetric cipher model  (symmetric_cipher_model, section 3.1)

**1. Five ingredients** _(none)_  
Bullets: Plaintext, ciphertext · Encryption and decryption algorithms · One secret key

A symmetric encryption scheme has five ingredients: the plaintext, the original message; the encryption algorithm, which substitutes and transforms it; the secret key, which decides the exact substitutions and transformations; the ciphertext, the scrambled message; and the decryption algorithm, which runs the encryption in reverse with the same key. We write Y = E(K, X) and X = D(K, Y).

**2. Two requirements** _(none)_  
Bullets: A strong algorithm · Key shared and kept securely · The algorithm is not secret

Secure use of symmetric encryption has two requirements. A strong encryption algorithm: an opponent who knows the algorithm and has some ciphertexts, with their plaintexts, cannot decrypt other ciphertext or find the key. And the sender and receiver must obtain copies of the secret key in a secure fashion, and keep it secure. We keep the key secret, not the algorithm.

**3. Cryptanalysis and brute force** _(none)_  
Bullets: Cryptanalysis: use the algorithm · Brute force: half the keys on average · Ciphertext only to chosen text

There are two general approaches to attacking a cipher. Cryptanalysis exploits the nature of the algorithm, plus some knowledge of the plaintext or some plaintext-ciphertext pairs. Brute force tries every possible key on a piece of ciphertext; on average, half of all keys must be tried. By what the attacker knows, the attacks are ciphertext only, known plaintext, chosen plaintext, chosen ciphertext and chosen text.

**4. Unconditional and computational security** _(none)_  
Bullets: Unconditional: one-time pad only · Computational: too costly or too slow

A scheme is unconditionally secure if the ciphertext does not contain enough information to determine the plaintext, no matter how much ciphertext is available; only the one-time pad achieves this. A scheme is computationally secure if the cost of breaking it exceeds the value of the information, or the time to break it exceeds its useful lifetime.

**5. Summary: the symmetric cipher model** _(none)_  
Bullets: 

Symmetric encryption uses one secret key for both encryption and decryption: Y = E(K, X). The algorithm is public; the key must be shared securely. Attackers use cryptanalysis or brute force, and practical ciphers aim to be computationally secure.

_Predict (before scene 2):_ In the symmetric cipher model, should the encryption algorithm be kept secret? → No: only the key must be secret.  
_Pause and think:_ In a brute-force attack on a symmetric cipher, what fraction of the keys must be tried on average? → Half of them.

## The Caesar cipher  (caesar_cipher, section 3.2)

**1. The Caesar cipher** _(none)_  
Bullets: Shift each letter by k · C = (p + k) mod 26 · p = (C - k) mod 26

The earliest known substitution cipher, used by Julius Caesar, replaces each letter with the letter standing three places further down the alphabet, wrapping from z back to a. With numbers a = 0 to z = 25, encryption is C = (p + k) mod 26, and decryption is p = (C minus k) mod 26, where the shift k can be any value from 1 to 25.

**2. Encrypting with shift 3** _(anim_explainer:caesar ['meet me after the toga party', '3'])_  
Bullets: m = 12 -> 15 = P · Ciphertext: PHHWPHDIWHUWKHWRJDSDUWB

The figure shows the plain alphabet over the cipher alphabet shifted by 3, then each letter of "meet me after the toga party". The first letter, m, is number 12; adding 3 gives 15, which is P. Letter by letter, the ciphertext is PHHWPHDIWHUWKHWRJDSDUWB.

**3. Breaking the Caesar cipher** _(none)_  
Bullets: Known algorithm · Only 25 keys · Recognizable plaintext

A brute-force attack breaks the Caesar cipher easily, for three reasons: the encryption and decryption algorithms are known, there are only 25 keys to try, and the language of the plaintext is known and easily recognized. The attacker simply tries every shift and reads off the one that makes sense.

**4. Summary: the Caesar cipher** _(none)_  
Bullets: 

The Caesar cipher shifts every letter by the same key, C = (p + k) mod 26. With so few keys and a recognizable language, a brute-force search breaks it at once.

_Predict (before scene 3):_ How many keys must a brute-force attack try to break the Caesar cipher? → At most 25.  
_Pause and think:_ What is the Caesar cipher's encryption formula? → C = (p + k) mod 26.

## Monoalphabetic ciphers and frequency analysis  (monoalphabetic_cipher, section 3.2)

**1. Arbitrary substitution** _(none)_  
Bullets: Any permutation of 26 letters · 26! > 4 x 10^26 keys

Instead of a shift, a monoalphabetic cipher may map the plain alphabet to any permutation of the 26 letters. There are 26 factorial such keys, more than 4 times 10^26: far too many for a brute-force attack, many orders of magnitude more than DES's key space.

**2. Frequency analysis** _(none)_  
Bullets: e: about 12.7% · Then t, a, o, i, n · Digrams such as th

But a monoalphabetic cipher keeps the frequencies of the language. In English, e is the most common letter, at about 12.7 percent, followed by t, a, o, i and n, and common digrams such as th. The cryptanalyst counts the ciphertext letters, matches the most frequent with e and t, and uses digrams and trigrams to fill in the rest, so the cipher falls even with this huge key space.

**3. Homophones** _(none)_  
Bullets: Several symbols per letter · Flattens letter counts · Digram patterns survive

One countermeasure gives each plaintext letter several substitutes, called homophones, in proportion to its frequency: e might be assigned 17 different cipher symbols. This flattens the single-letter frequencies, but the multiletter patterns such as digram frequencies survive, so the cipher can still be broken. Monoalphabetic ciphers are easy to break because they reflect the frequency data of the original alphabet.

**4. Summary: monoalphabetic ciphers** _(none)_  
Bullets: 

A monoalphabetic cipher has an enormous key space, 26 factorial keys, but it maps each plaintext letter to the same cipher letter every time. That preserves the language's letter and digram frequencies, which frequency analysis exploits.

_Predict (before scene 2):_ A monoalphabetic cipher has more than 4 x 10^26 keys. Is it secure? → No: frequency analysis breaks it, because letter frequencies survive.  
_Pause and think:_ Which English letter does frequency analysis of a monoalphabetic cipher look for first? → e, the most common letter.

## The Playfair cipher  (playfair_cipher, section 3.2)

**1. The Playfair matrix** _(none)_  
Bullets: Encrypt pairs of letters · 5 x 5 matrix from a keyword · I and J share a cell

The Playfair cipher is the best-known multiple-letter cipher: it treats digrams, pairs of letters, as single units. It uses a 5 by 5 matrix built from a keyword, here monarchy: the keyword's letters first, without duplicates, then the rest of the alphabet in order, with I and J sharing one cell.

**2. The rules** _(none)_  
Bullets: Repeated letter: filler x · Same row: letter to the right · Same column: letter below · Else: own row, other's column

The plaintext is split into pairs. A repeated letter in a pair is separated by a filler letter such as x, so balloon becomes ba lx lo on. Two letters in the same row are each replaced by the letter to their right, wrapping around. Two letters in the same column are each replaced by the letter below. Otherwise, each letter is replaced by the letter in its own row and the other letter's column.

**3. Playfair encryption with monarchy** _(anim_explainer:playfair ['ar mu hs ea', 'monarchy'])_  
Bullets: ar -> RM: same row · mu -> CM: same column · hs -> BP, ea -> IM

The figure draws the monarchy matrix, then each pair with its rule. ar is in one row, so it becomes RM. mu is in one column, so it becomes CM. hs forms a rectangle, so it becomes BP, and ea becomes IM.

**4. Strength of Playfair** _(none)_  
Bullets: 676 digrams · British Army, World War I · Few hundred letters break it

With 26 times 26 = 676 digrams, identifying individual digrams is harder than letters, and frequency analysis needs much more ciphertext. Playfair was used as the standard field system by the British Army in World War I. Still, it leaves much of the structure of the plaintext intact, and a few hundred letters of ciphertext are generally enough to break it.

**5. Summary: the Playfair cipher** _(none)_  
Bullets: 

Playfair encrypts letter pairs with a 5 by 5 keyword matrix, using the row, column and rectangle rules. Working on digrams hides single-letter frequencies, but enough ciphertext still reveals the plaintext's structure.

_Predict (before scene 3):_ In the Playfair monarchy matrix, a and r are in the same row. What does the pair ar become? → RM: each letter is replaced by the one to its right.  
_Pause and think:_ How does the Playfair cipher handle a pair with a repeated letter, as in balloon? → It inserts a filler letter such as x: ba lx lo on.

## The Hill cipher  (hill_cipher, section 3.2)

**1. The Hill cipher** _(none)_  
Bullets: Encrypt m letters at once · C = P K mod 26 · K: m x m key matrix

The Hill cipher, developed by the mathematician Lester Hill in 1929, encrypts m successive plaintext letters at once, replacing them with m ciphertext letters by a linear transformation. With the letters as numbers 0 to 25, C = P K mod 26, where P and C are row vectors of length m and K is an m by m key matrix.

**2. A worked block** _(none)_  
Bullets: pay = 15 0 24 · x K = 303 303 531 · mod 26 = 17 17 11: RRL

The textbook's 3 by 3 key K is 17 17 5, 21 18 21, 2 2 19, taken in order across the matrix. The plaintext paymoremoney is split into pay, mor, emo and ney. The first block, pay, is 15 0 24. Multiplying by K gives 303, 303 and 531, and mod 26 these are 17, 17 and 11: R R L. The whole ciphertext is RRLMWBKASPDH.

**3. Decryption and strength** _(none)_  
Bullets: P = C K^-1 mod 26 · Hides letter frequencies · Falls to known plaintext

Decryption needs the inverse matrix: P = C K^(minus 1) mod 26, so K must be invertible modulo 26. The Hill cipher completely hides single-letter frequencies, and a larger matrix hides more frequency information. But it is easily broken with a known plaintext attack: with m plaintext-ciphertext pairs of length m, the attacker can solve for K.

**4. Summary: the Hill cipher** _(none)_  
Bullets: 

The Hill cipher multiplies blocks of m letters by an invertible m by m key matrix mod 26, and decrypts with the inverse matrix. It hides letter frequencies well, but its linearity makes it easy to break with known plaintext.

_Predict (before scene 2):_ In the Hill cipher, which operation turns the plaintext block pay into ciphertext? → Multiplying the plaintext vector by the key matrix K, mod 26.  
_Pause and think:_ Which attack breaks the Hill cipher easily? → A known plaintext attack on the Hill cipher: solve for the key matrix K.

## Polyalphabetic ciphers: Vigenere  (vigenere_cipher, section 3.2)

**1. Polyalphabetic ciphers** _(none)_  
Bullets: Many substitutions · Each key letter: a Caesar shift · C_i = (p_i + k_(i mod m)) mod 26

Polyalphabetic substitution ciphers use different monoalphabetic substitutions as they proceed through the plaintext, and a key decides which one is used for each letter. The best known is the Vigenere cipher: each key letter is a Caesar shift, so with the letters as 0 to 25, C_i = (p_i + k_(i mod m)) mod 26, where m is the keyword length.

**2. Encrypting with keyword deceptive** _(anim_explainer:vigenere ['we are discovered save yourself', 'deceptive'])_  
Bullets: w + d = Z · Ciphertext: ZICVTWQNGRZGVTWAVZHCQYGLMGJ

The figure writes the plaintext, the keyword repeated beneath it, and the ciphertext, all with their numbers. The first plaintext letter, w = 22, is under the key letter d = 3, so it becomes 25, which is Z. Repeating keyword deceptive along the message gives the ciphertext ZICVTWQNGRZGVTWAVZHCQYGLMGJ.

**3. Weaknesses and the autokey** _(none)_  
Bullets: Repeats reveal the keyword length · Then each position is Caesar · Autokey: plaintext extends the key

Each plaintext letter has several ciphertext letters, so letter frequencies are obscured. But the key repeats: if two identical plaintext sequences sit a multiple of the keyword length apart, they encrypt the same, and the distance between repeats reveals the keyword length. Then each position is just a Caesar cipher. The autokey system removes the repetition: the keyword is followed by the plaintext itself as the key, though frequencies of the plaintext and key still leak.

**4. Summary: the Vigenere cipher** _(none)_  
Bullets: 

Vigenere shifts each letter by the matching letter of a repeating keyword. That flattens letter frequencies, but the periodic key lets a cryptanalyst find the keyword length and break each position as a Caesar cipher. The autokey and one-time pad push further.

_Predict (before scene 2):_ Using the Vigenere keyword deceptive, will the same plaintext letter always become the same ciphertext letter? → No: it depends on which key letter is above it.  
_Pause and think:_ How does a cryptanalyst find the Vigenere keyword length? → From the distance between repeated ciphertext sequences.

## Vernam cipher and the one-time pad  (one_time_pad, section 3.2)

**1. The Vernam cipher** _(none)_  
Bullets: c_i = p_i XOR k_i · Decrypt: XOR again · Repeating key: breakable

In 1918, Gilbert Vernam designed a cipher that works on binary data: c_i = p_i XOR k_i, the i-th ciphertext bit is the i-th plaintext bit XOR the i-th key bit. Decryption is the same operation, p_i = c_i XOR k_i, because XOR with the same bit twice gives back the original. Vernam's key was a long but repeating tape, so it could still be broken with enough ciphertext.

**2. The one-time pad** _(none)_  
Bullets: Random key as long as the message · Used once, then discarded · Unconditionally secure

Joseph Mauborgne improved it into the one-time pad: a random key as long as the message, used to encrypt and decrypt a single message and then discarded. Each new message needs a new key of the same length. The result is unbreakable: the ciphertext has no statistical relationship to the plaintext, and for any ciphertext, every plaintext of that length is equally possible under some key. It is unconditionally secure.

**3. Practical difficulties** _(none)_  
Bullets: Making random keys · Distributing equal-length keys · Only for low-bandwidth, high-security links

The one-time pad has two fundamental difficulties. Making large quantities of truly random keys is a practical problem: a heavily used system may need millions of random characters. And key distribution and protection is mammoth: for every message, the sender and receiver need a key of equal length. So the one-time pad is useful only for low-bandwidth channels that need very high security.

**4. Summary: the one-time pad** _(none)_  
Bullets: 

Vernam's cipher XORs the data with a key, and the one-time pad makes that key truly random, as long as the message, and never reused. That gives perfect, unconditional security, at the price of generating and distributing enormous amounts of key.

_Predict (before scene 2):_ If a one-time pad key is reused for a second message, is the system still unconditionally secure? → No: the one-time pad key must never be reused.  
_Pause and think:_ What are the two practical difficulties of the one-time pad? → Making large quantities of random keys, and distributing and protecting them.

## Transposition: rail fence and row transposition  (transposition_ciphers, section 3.3)

**1. Transposition** _(none)_  
Bullets: Permute, do not substitute · Same letter frequencies

A transposition cipher does not substitute letters: it permutes them, performing a permutation on the plaintext letters. The ciphertext has exactly the same letter frequencies as the plaintext, which tells a cryptanalyst that a transposition was used.

**2. Rail fence with 2 rails** _(anim_explainer:rail_fence ['meet me after the toga party', '2'])_  
Bullets: Write in a zigzag · Read rail by rail · Ciphertext: MEMATRHTGPRYETEFETEOAAT

The rail fence technique writes the plaintext down as a sequence of diagonals across 2 rails, then reads it off rail by rail. The figure writes "meet me after the toga party" in a zigzag. Reading the top rail gives MEMATRHTGPRY, and the full ciphertext is MEMATRHTGPRYETEFETEOAAT.

**3. Row transposition** _(none)_  
Bullets: Write in rows · Read columns in key order · Two rounds: much stronger

A more complex scheme writes the message in a rectangle, row by row, and reads the message off column by column, with the order of the columns as the key. With key 4312567, attack postponed until two am is written in rows of 7 letters, padded with x y z; reading column 1 first, then 2 and so on, gives TTNAAPTMTSUOAODWCOIXKNLYPETZ. Applying the transposition a second time makes it much harder to break.

**4. Summary: transposition ciphers** _(none)_  
Bullets: 

Transposition ciphers rearrange the letters instead of replacing them: the rail fence writes a zigzag and reads rail by rail, and row transposition reads columns in the key's order. Letter frequencies survive, so modern ciphers combine transposition with substitution.

_Predict (before scene 1):_ Will a transposition cipher change the letter frequencies of the plaintext? → No: it only rearranges the letters.  
_Pause and think:_ In a row transposition cipher, what does the key decide? → The order in which the columns are read.

## Block ciphers and stream ciphers  (block_vs_stream, section 4.1)

**1. Stream ciphers** _(explainer:stream_cipher)_  
Bullets: One bit or byte at a time · Keystream XOR plaintext

A stream cipher encrypts a digital data stream one bit or one byte at a time. The figure shows the key feeding a keystream generator, and the keystream XORed bit by bit with the plaintext to give the ciphertext. The autokeyed Vigenere and the Vernam cipher are examples; with a truly random keystream as long as the message, it becomes a one-time pad.

**2. Block ciphers** _(none)_  
Bullets: A whole block at once · Typically 64 or 128 bits · Most network applications

A block cipher treats a block of plaintext as a whole and produces a ciphertext block of equal length, typically 64 or 128 bits. Block ciphers apply to a broader range of applications than stream ciphers, and most network-based symmetric cryptographic applications use them.

**3. The ideal block cipher** _(none)_  
Bullets: Reversible: 2^n unique blocks · Key: n x 2^n bits · Feistel: a product cipher

An n-bit block cipher must be reversible: each of the 2^n plaintext blocks maps to a unique ciphertext block. The ideal block cipher allows the arbitrary reversible substitution, the largest number of mappings. But its key is the mapping table itself: n times 2^n bits. For n = 4, that is 64 bits; for n = 64, it is about 10^21 bits, which is impractical. Feistel proposed an approximation: a product cipher, executing two or more simple ciphers in sequence.

**4. Summary: block and stream ciphers** _(none)_  
Bullets: 

A stream cipher XORs data with a keystream, a bit or byte at a time; a block cipher transforms whole blocks of 64 or 128 bits. The ideal block cipher's key would be impractically large, so real block ciphers approximate it with product ciphers such as Feistel's.

_Predict (before scene 3):_ How long would the key of an ideal 64-bit block cipher be? → 64 x 2^64 bits, about 10^21 bits.  
_Pause and think:_ What does a stream cipher combine with the plaintext? → A keystream, using XOR.

## The Feistel cipher structure  (feistel_structure, section 4.1)

**1. Confusion and diffusion** _(none)_  
Bullets: Diffusion: spread the plaintext's structure · Confusion: hide the key's relationship

Claude Shannon introduced two techniques for thwarting statistical cryptanalysis. Diffusion dissipates the statistical structure of the plaintext into long-range statistics of the ciphertext: each plaintext bit affects many ciphertext bits. Confusion makes the relationship between the statistics of the ciphertext and the value of the key as complex as possible. Feistel's structure alternates substitutions and permutations to provide both.

**2. A Feistel round** _(explainer:feistel)_  
Bullets: Halves L and R · L XOR F(R, K) · Then swap

The figure draws one Feistel round. The block is split into two halves, the left half L and the right half R. The round function F is applied to the right half with the round's subkey K, and the output is XORed with the left half. Then the halves swap: L_i = R_(i minus 1), and R_i = L_(i minus 1) XOR F(R_(i minus 1), K_i).

**3. Design parameters** _(none)_  
Bullets: Block size, key size, rounds · Subkey generation, round function · Speed, ease of analysis

A Feistel cipher's design choices are the block size, the key size and the number of rounds, where larger values mean more security but slower operation; a typical size is 16 rounds. Then the subkey generation algorithm and the round function F, where more complexity means more resistance to cryptanalysis. Fast software encryption and ease of analysis matter too.

**4. Decryption** _(none)_  
Bullets: Same algorithm · Subkeys in reverse order · F need not be invertible

Feistel decryption is essentially the same process as encryption: the ciphertext is the input, and the subkeys are used in reverse order, K_n first and K_1 last. The round function F never needs to be inverted, because each round only XORs F's output into one half, and XORing it again undoes it.

**5. Summary: the Feistel structure** _(none)_  
Bullets: 

A Feistel cipher splits each block into halves and, round after round, XORs F of the right half into the left half and swaps them. This provides confusion and diffusion, and the same algorithm decrypts with the subkeys reversed, even when F cannot be inverted.

_Predict (before scene 4):_ Must the Feistel round function F be invertible for decryption to work? → No: decryption XORs the same F output again, with the subkeys in reverse order.  
_Pause and think:_ In a Feistel round, which half goes through the round function F? → The right half, R; its output is XORed into the left half.

## The Data Encryption Standard (DES)  (des, section 4.2)

**1. The Data Encryption Standard** _(none)_  
Bullets: 1977, FIPS PUB 46 · 64-bit blocks · 56-bit key

The Data Encryption Standard, DES, was adopted in 1977 by the National Bureau of Standards, now NIST, as FIPS PUB 46. Data are encrypted in 64-bit blocks using a 56-bit key, and the algorithm transforms 64-bit input in a series of steps into a 64-bit output. The same steps, with the same key, reverse the encryption.

**2. DES encryption** _(none)_  
Bullets: Initial permutation IP · 16 Feistel rounds, 48-bit subkeys · Swap, then IP^-1

DES encryption has three phases. First, the 64-bit plaintext passes through an initial permutation, IP. Then come 16 rounds of the same Feistel function, each with its own 48-bit subkey produced from the key by a combination of a left circular shift and a permutation. The output of the last round has its halves swapped, and the inverse initial permutation, IP^(minus 1), produces the 64-bit ciphertext.

**3. The round function** _(none)_  
Bullets: Expand 32 to 48 bits · XOR the subkey · Eight S-boxes: 6 bits to 4 · Permutation P

Inside each round, the function F takes the 32-bit right half. An expansion permutation E expands it to 48 bits, which are XORed with the 48-bit subkey. The result passes through eight S-boxes, each mapping 6 input bits to 4 output bits, giving 32 bits, which are then permuted by the permutation P. The S-boxes are the nonlinear heart of DES.

**4. DES decryption** _(none)_  
Bullets: Same algorithm · Subkeys K_16 to K_1

As with any Feistel cipher, DES decryption uses the same algorithm as encryption, except that the subkeys are applied in reverse order: K_16 in the first round, and K_1 in the last.

**5. Summary: DES** _(none)_  
Bullets: 

DES encrypts 64-bit blocks with a 56-bit key: an initial permutation, 16 Feistel rounds with 48-bit subkeys and eight S-boxes, a swap, and the inverse permutation. Decryption runs the same steps with the subkeys reversed.

_Predict (before scene 2):_ DES works on 64-bit blocks. How long do you think its effective key is? → 56 bits.  
_Pause and think:_ How many rounds does DES have, and how big is each round's subkey? → 16 rounds, each with a 48-bit subkey.

## The avalanche effect and the strength of DES  (avalanche_and_strength, section 4.3)

**1. The avalanche effect** _(none)_  
Bullets: One bit changed · Many ciphertext bits change

A desirable property of any encryption algorithm is the avalanche effect: a small change in either the plaintext or the key should produce a significant change in the ciphertext. In particular, a change in one bit of the plaintext or one bit of the key should change many bits of the ciphertext. If the change were small, it would reduce the size of the plaintext or key space to be searched.

**2. Avalanche in DES** _(none)_  
Bullets: One plaintext bit changed · About half the bits differ · Same for one key bit

DES shows a strong avalanche effect. Encrypting two plaintexts that differ in one bit, the textbook traces the difference through the rounds: after just a few rounds, about half of the 64 bits differ, and the difference stays around half to the end. Changing one bit of the key has the same effect.

**3. The strength of DES** _(none)_  
Bullets: 2^56 ≈ 7.2 x 10^16 keys · EFF cracker, 1998: under 3 days · Use 3DES or AES

DES's weak point is its key length. With a 56-bit key, there are 2^56 possible keys, about 7.2 times 10^16. In July 1998, the Electronic Frontier Foundation announced that it had broken a DES encryption using a special-purpose DES cracker machine built for less than 250 thousand dollars, in less than three days. Today's hardware is far faster, so DES is no longer secure, and longer keys, as in triple DES and AES, are used instead.

**4. Other attacks** _(none)_  
Bullets: S-boxes: no fatal weakness · Timing attacks: DES fairly resistant

Beyond brute force, cryptanalysis looks at the nature of the algorithm, especially the S-boxes; despite much study, no fatal weakness in them has been found. Timing attacks gain information about the key or the plaintext by observing how long an implementation takes to decrypt various ciphertexts; DES appears fairly resistant to a successful timing attack.

**5. Summary: avalanche and the strength of DES** _(none)_  
Bullets: 

DES has a strong avalanche effect: one changed bit flips about half the ciphertext bits. Its design has resisted cryptanalysis, but its 56-bit key fell to brute force in 1998, which is why triple DES and AES replaced it.

_Predict (before scene 3):_ Which part of DES has proved its weak point: the S-boxes or the key length? → The 56-bit key length.  
_Pause and think:_ What does the avalanche effect require of a cipher like DES? → One changed plaintext or key bit must change many ciphertext bits.

## Groups, rings and fields  (groups_rings_fields, section 5.1)

**1. Groups** _(none)_  
Bullets: Closure, associativity · Identity, inverse · Abelian: commutative

A group is a set of elements with a binary operation, written as addition here, that obeys four axioms: closure, so a plus b is in the set; associativity; an identity element e, with a plus e = a; and an inverse a prime for every a, with a plus a prime = e. A group is abelian if the operation is also commutative. The integers under addition form an abelian group.

**2. Rings** _(none)_  
Bullets: Abelian group under addition · Multiplication closed, associative, distributive · Integral domain: 1, no zero divisors

A ring has two operations, addition and multiplication. It is an abelian group under addition; multiplication is closed and associative; and multiplication distributes over addition. A ring is commutative if multiplication commutes, and a commutative ring is an integral domain if it has a multiplicative identity 1 and no zero divisors: a b = 0 only when a or b is 0. The integers form an integral domain.

**3. Fields** _(none)_  
Bullets: Every nonzero element has an inverse · Add, subtract, multiply, divide · Integers: not a field

A field is an integral domain in which every element except 0 has a multiplicative inverse. In a field we can add, subtract, multiply and divide without leaving the set, because a divided by b is a times the inverse of b. The rational, real and complex numbers are fields; the integers are not, because only 1 and minus 1 have integer inverses.

**4. Summary: groups, rings and fields** _(none)_  
Bullets: 

A group has one operation with closure, associativity, an identity and inverses. A ring adds multiplication, and an integral domain has 1 and no zero divisors. A field also gives every nonzero element a multiplicative inverse, so division works: the structure ciphers like AES compute in.

_Predict (before scene 3):_ Are the integers a field? → No: most integers, such as 2, have no integer multiplicative inverse.  
_Pause and think:_ What does a field add to an integral domain? → A multiplicative inverse for every nonzero element.

## Finite fields of the form GF(p)  (finite_fields_gf_p, section 5.2)

**1. Finite fields** _(none)_  
Bullets: Order must be p^n · GF(p) and GF(2^n)

The order of a finite field, its number of elements, must be a power of a prime, p^n. The finite field of order p^n is written GF(p^n), GF for Galois field. Two cases matter in cryptography: GF(p), with n = 1, and GF(2^n).

**2. GF(p)** _(none)_  
Bullets: Z_p with arithmetic mod p · GF(2): addition is XOR · Z_8: not a field

For a prime p, GF(p) is the set Z_p of integers 0 to p minus 1, with addition and multiplication modulo p. It is a field because every nonzero w in Z_p is relatively prime to p, so it has a multiplicative inverse. The simplest is GF(2): addition is XOR, and multiplication is AND. By contrast, Z_8 is not a field: 2, 4 and 6 have no inverses mod 8.

**3. The inverse of 3 in GF(7)** _(anim_explainer:modular_inverse ['3', '7'])_  
Bullets: Extended Euclid · 3^-1 = 5 · 3 x 5 = 15 ≡ 1

In GF(7), the inverse of 3 comes from the extended Euclidean algorithm, and the figure shows its table, with the columns q, r1, r2, r, t1, t2 and t. The table ends with gcd 1 and the inverse 5. Check: 3 times 5 = 15, which is 1 mod 7.

**4. Summary: finite fields GF(p)** _(none)_  
Bullets: 

Every finite field has p^n elements. GF(p) is just arithmetic mod a prime p, where every nonzero element has an inverse found with the extended Euclidean algorithm. A composite modulus such as 8 does not give a field.

_Predict (before scene 2):_ Is Z_8, the integers mod 8, a finite field? → No: 2, 4 and 6 have no multiplicative inverse mod 8.  
_Pause and think:_ Why does every nonzero element of GF(p) have an inverse? → Because p is prime, every nonzero element is relatively prime to p.

## Polynomial arithmetic  (polynomial_arithmetic, section 5.3)

**1. Three kinds of polynomial arithmetic** _(none)_  
Bullets: Ordinary · Coefficients mod p · Modulo a polynomial m(x)

Polynomial arithmetic comes in three kinds: ordinary polynomial arithmetic; polynomial arithmetic with coefficients computed modulo p, that is, coefficients in GF(p); and modular polynomial arithmetic, where the coefficients are in GF(p) and the polynomials are reduced modulo a polynomial m(x) whose highest power is some n.

**2. Coefficients in GF(2)** _(none)_  
Bullets: Add = XOR · Subtract = add · One bit per power

With coefficients in GF(2), adding is XOR on the coefficients, and subtraction is the same as addition. For example, (x^7 + x^5 + x^4 + x^3 + x + 1) plus (x^3 + x + 1) = x^7 + x^5 + x^4: the x^3, x and 1 terms cancel. A polynomial over GF(2) can be written as bits, one per power of x.

**3. Irreducible polynomials and gcd** _(none)_  
Bullets: Irreducible: like a prime · x^3 + x + 1 irreducible · Polynomial gcd by Euclid

A polynomial is irreducible if it cannot be written as a product of two polynomials of lower degree over the same field: it plays the role of a prime number. For example, x^3 + x + 1 is irreducible over GF(2), while x^4 + 1 = (x + 1)^4 is not. Division gives a quotient and a remainder, and the Euclidean algorithm finds the gcd of two polynomials.

**4. Multiplying (x^5 + x^2 + x) by (x^7 + x^4 + x^3 + x^2 + x)** _(anim_explainer:gf2n_multiply ['x^5 + x^2 + x', 'x^7 + x^4 + x^3 + x^2 + x'])_  
Bullets: Shift left, XOR the modulus · 26 x 9E = 2F

The figure multiplies x^5 + x^2 + x by x^7 + x^4 + x^3 + x^2 + x modulo AES's irreducible polynomial x^8 + x^4 + x^3 + x + 1. It multiplies by x one step at a time, shifting left and XORing with the modulus when the degree reaches 8, and adds the terms the second polynomial selects. In hexadecimal, 26 times 9E = 2F: the product is x^5 + x^3 + x^2 + x + 1.

**5. Summary: polynomial arithmetic** _(none)_  
Bullets: 

Polynomial arithmetic can work with coefficients mod p and with polynomials reduced modulo an irreducible m(x). Over GF(2), addition is XOR, and multiplication is shifting and XORing, which is how AES computes on bytes.

_Predict (before scene 2):_ In polynomial arithmetic over GF(2), what is x^3 + x^3? → 0: the coefficients add with XOR, so equal terms cancel.  
_Pause and think:_ What plays the role of a prime number in polynomial arithmetic? → An irreducible polynomial.

## Finite fields of the form GF(2^n)  (finite_fields_gf_2n, section 5.4)

**1. Why GF(2^n)** _(none)_  
Bullets: n-bit values · Mod 2^n: no inverses for evens · GF(2^n): all invertible

Encryption algorithms work on bytes or words of n bits, so we want arithmetic on all 2^n values with every nonzero value invertible. Integers mod 2^n do not work: mod 8, for example, 2 has no inverse, and the products are unevenly distributed. GF(2^n) gives exactly 2^n elements, and every nonzero one has an inverse.

**2. Building GF(2^n)** _(none)_  
Bullets: Polynomials of degree < n · Mod an irreducible m(x) · AES: x^8 + x^4 + x^3 + x + 1

GF(2^n) is the set of polynomials of degree less than n with coefficients in GF(2), with arithmetic modulo an irreducible polynomial m(x) of degree n. Each element is an n-bit number. AES uses GF(2^8) with m(x) = x^8 + x^4 + x^3 + x + 1. Addition is bitwise XOR.

**3. Multiplication by x** _(none)_  
Bullets: Shift left · If the top bit was 1: XOR 00011011 · Products: shifts and XORs

Multiplying by x is a left shift of the bits. If the leftmost bit was 0, the result is already reduced. If it was 1, the result has an x^8 term, so we XOR it with the binary form of x^4 + x^3 + x + 1, which is 00011011, 1B in hexadecimal. Any product is built from repeated multiplications by x and XORs.

**4. (x^5 + x^2 + x) times (x^7 + x^4 + x^3 + x^2 + x) in GF(2^8)** _(anim_explainer:gf2n_multiply ['x^5 + x^2 + x', 'x^7 + x^4 + x^3 + x^2 + x'])_  
Bullets: 26 x 9E · = 2F

In GF(2^8), the figure multiplies x^5 + x^2 + x, hexadecimal 26, by x^7 + x^4 + x^3 + x^2 + x, hexadecimal 9E. Each step multiplies by x with a shift, XORing with the modulus whenever the top bit falls out, and the terms selected by the second polynomial are XORed together. The result is x^5 + x^3 + x^2 + x + 1, which is 2F.

**5. Summary: finite fields GF(2^n)** _(none)_  
Bullets: 

GF(2^n) holds the n-bit values as polynomials over GF(2), reduced modulo an irreducible polynomial. Addition is XOR, multiplication by x is a shift with a conditional XOR, and every nonzero byte has an inverse, which AES's S-box uses.

_Predict (before scene 3):_ In GF(2^8), what must happen when multiplying a byte by x pushes a 1 out of the top bit? → XOR the shifted byte with 00011011 (1B).  
_Pause and think:_ Which irreducible polynomial does AES use for GF(2^8)? → x^8 + x^4 + x^3 + x + 1.
