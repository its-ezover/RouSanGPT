# Cryptography Chapter 1: Information and Network Security Concepts (study notes)

RouSanGPT's own study notes for Chapter 1 of the Cryptography and Network Security
course (Stallings; Forouzan). Written in our own words; follow the lecture slides for
the professor's exact notation.

## What security is about

- Security is about protecting **assets** (information, systems, services) against
  **threats**, by means of **controls** (countermeasures), at an acceptable cost.
- **Cybersecurity:** the protection of information that is stored, transmitted and
  processed in a networked system of computers, other digital devices, and network
  devices and transmission lines, including the Internet. Protection encompasses
  confidentiality, integrity, availability, authenticity and accountability.
- **Information security:** preservation of the confidentiality, integrity and
  availability of information; in addition, other properties such as authenticity,
  accountability, non-repudiation and reliability can also be involved.
- **Network security:** protection of networks and their service from unauthorized
  modification, destruction or disclosure, and provision of assurance that the network
  performs its critical functions correctly and there are no harmful side effects.
- Security spans measures to **prevent, detect and correct** security violations that
  involve the transmission of information.

## Security objectives: the CIA triad (FIPS 199)

- **Confidentiality:** preserving authorized restrictions on information access and
  disclosure, including means for protecting personal privacy and proprietary
  information. A loss of confidentiality is the **unauthorized disclosure** of
  information. Two related concepts:
  - **Data confidentiality:** assures that private or confidential information is not
    made available or disclosed to unauthorized individuals.
  - **Privacy:** assures that individuals control or influence what information related
    to them may be collected and stored, and by whom and to whom that information may be
    disclosed.
- **Integrity:** guarding against improper information modification or destruction,
  including ensuring information non-repudiation and authenticity. A loss of integrity is
  the **unauthorized modification or destruction** of information. Two related concepts:
  - **Data integrity:** assures that data (both stored and in transmitted packets) and
    programs are changed only in a specified and authorized manner.
  - **System integrity:** assures that a system performs its intended function in an
    unimpaired manner, free from deliberate or inadvertent unauthorized manipulation.
- **Availability:** ensuring timely and reliable access to and use of information. A
  loss of availability is the **disruption of access** to or use of information or an
  information system.
- **Additional concepts (beyond the triad):**
  - **Authenticity:** the property of being genuine and being able to be verified and
    trusted; confidence in the validity of a transmission, a message or a message
    originator: verifying that users are who they say they are and that each input
    arriving at the system came from a trusted source.
  - **Accountability:** the security goal that generates the requirement for actions of
    an entity to be traced uniquely to that entity (supports non-repudiation, deterrence,
    fault isolation, intrusion detection and prevention, after-action recovery and legal
    action). Systems must keep records of their activities to permit later forensic
    analysis.

## Levels of impact of a security breach

- **Low:** the loss could be expected to have a limited adverse effect on organizational
  operations, organizational assets or individuals.
- **Moderate:** a serious adverse effect (significant degradation in mission capability,
  significant damage to assets, significant financial loss, significant harm to
  individuals that does not involve loss of life or serious life-threatening injuries).
- **High:** a severe or catastrophic adverse effect (severe degradation in or loss of
  mission capability, major damage to assets, major financial loss, severe or
  catastrophic harm to individuals involving loss of life or serious life-threatening
  injuries).

## The challenges of computer security

1. Security is not as simple as it might first appear to the novice.
2. In developing a particular security mechanism or algorithm, one must always consider
   potential attacks on those security features.
3. Procedures used to provide particular services are often counterintuitive.
4. Physical and logical placement of security mechanisms must be determined (at what
   points in a network, at what layer).
5. Security mechanisms typically involve more than a particular algorithm or protocol;
   they also require that participants be in possession of some secret information
   (keys), which raises questions about creation, distribution and protection.
6. Attackers only need to find a single weakness, while the designer must find and
   eliminate all weaknesses to achieve perfect security.
7. Security is still too often an afterthought, incorporated after the design is
   complete.
8. Security requires regular and constant monitoring.
9. There is a natural tendency to perceive little benefit from security investment until
   a security failure occurs.
10. Many users and even security administrators view strong security as an impediment to
    efficient and user-friendly operation.

## The OSI security architecture (ITU-T X.800)

- A systematic way for managers to define the requirements for security and to
  characterize the approaches to satisfying them. It focuses on:
  - **Security attack:** any action that compromises the security of information owned
    by an organization.
  - **Security mechanism:** a process (or a device incorporating such a process) that is
    designed to detect, prevent or recover from a security attack.
  - **Security service:** a processing or communication service that enhances the
    security of the data processing systems and the information transfers of an
    organization; intended to counter security attacks, making use of one or more
    security mechanisms.
- **Threat:** a potential for violation of security, which exists when there is a
  circumstance, capability, action or event that could breach security and cause harm (a
  possible danger that might exploit a vulnerability). **Attack:** an assault on system
  security that derives from an intelligent threat (a deliberate attempt to evade
  security services and violate the security policy of a system).

## Security attacks: passive and active

- A means of classifying security attacks, used both in X.800 and RFC 4949, is in terms
  of **passive attacks** and **active attacks**.
- A **passive attack** attempts to learn or make use of information from the system but
  does not affect system resources. An **active attack** attempts to alter system
  resources or affect their operation.

## Passive attacks

- Are in the nature of **eavesdropping on, or monitoring of, transmissions**. The goal of
  the opponent is to obtain information that is being transmitted.
- Two types:
  - **Release of message contents:** a telephone conversation, an email message or a
    transferred file may contain sensitive or confidential information.
  - **Traffic analysis:** even if the contents are masked by encryption, the opponent
    could determine the location and identity of communicating hosts and observe the
    frequency and length of messages being exchanged, which could be useful in guessing
    the nature of the communication.
- **Passive attacks are very difficult to detect** (they do not involve any alteration of
  the data); the emphasis in dealing with passive attacks is on **prevention rather than
  detection** (typically by encryption).

## Active attacks

- Involve **some modification of the data stream or the creation of a false stream**.
  Four categories:
  - **Masquerade:** takes place when one entity pretends to be a different entity;
    usually includes one of the other forms of active attack (for example capturing
    authentication sequences and replaying them).
  - **Replay:** involves the passive capture of a data unit and its subsequent
    retransmission to produce an unauthorized effect.
  - **Modification of messages:** some portion of a legitimate message is altered, or
    messages are delayed or reordered, to produce an unauthorized effect (for example
    "Allow John Smith to read confidential file accounts" becomes "Allow Fred Brown to
    read confidential file accounts").
  - **Denial of service:** prevents or inhibits the normal use or management of
    communications facilities (suppressing all messages to a destination, or disrupting
    an entire network by disabling it or overloading it with messages).
- Active attacks are **difficult to prevent absolutely**; the goal is to **detect** them
  and recover from any disruption or delays (detection may also have a deterrent effect).

## Security services (X.800)

- X.800 defines a security service as a service provided by a protocol layer of
  communicating open systems that ensures adequate security of the systems or of data
  transfers. RFC 4949: a processing or communication service provided by a system to
  give a specific kind of protection to system resources.
- X.800 divides the services into five categories and fourteen specific services:
  1. **Authentication**
  2. **Access control**
  3. **Data confidentiality**
  4. **Data integrity**
  5. **Nonrepudiation**
  (and, as a related property, **availability**).

## Authentication service

- Concerned with assuring that a communication is **authentic**: the recipient is assured
  that the message is from the source it claims to be from.
- Two specific authentication services are defined in X.800:
  - **Peer entity authentication:** provides confirmation of the identity of a peer
    entity in an association (two entities considered peers if they implement the same
    protocol in different systems); used at establishment or during the data transfer
    phase of a connection; attempts to provide confidence that an entity is not
    performing a masquerade or an unauthorized replay.
  - **Data origin authentication:** provides for the corroboration of the source of a
    data unit; does not provide protection against the duplication or modification of
    data units; supports applications like email where there are no ongoing interactions
    between the communicating entities.

## Access control service

- The ability to **limit and control the access** to host systems and applications via
  communications links.
- To achieve this, each entity trying to gain access must first be **identified, or
  authenticated**, so that access rights can be tailored to the individual.

## Data confidentiality service

- The protection of transmitted data from **passive attacks**.
- Broadest service: protects all user data transmitted between two users over a period
  of time. Narrower forms: protection of a single message or even specific fields within a
  message.
- The other aspect of confidentiality is the protection of traffic flow from analysis:
  the attacker should not be able to observe the source and destination, frequency,
  length or other characteristics of the traffic on a communications facility.

## Data integrity service

- Can apply to a stream of messages, a single message, or selected fields within a
  message.
- **Connection-oriented integrity service:** deals with a stream of messages; assures
  that messages are received as sent, with **no duplication, insertion, modification,
  reordering or replays**; also covers destruction of data. It addresses both message
  stream modification and denial of service.
- **Connectionless integrity service:** deals with individual messages without regard to
  any larger context; generally provides protection against message modification only.
- We can distinguish between the service with and without **recovery**: because the
  integrity service relates to active attacks, we are concerned with detection rather
  than prevention; if a violation of integrity is detected, the service may simply report
  it, or recover (automated recovery mechanisms are typically more attractive).

## Nonrepudiation service

- Prevents either sender or receiver from **denying a transmitted message**.
- When a message is sent, the receiver can prove that the alleged sender in fact sent the
  message (**nonrepudiation of origin**). When a message is received, the sender can prove
  that the alleged receiver in fact received the message (**nonrepudiation of
  destination**).

## Availability service

- X.800 and RFC 4949 define availability as the property of a system or a system resource
  being **accessible and usable upon demand** by an authorized system entity, according
  to performance specifications for the system.
- **Availability service:** one that protects a system to ensure its availability;
  addresses the security concerns raised by **denial-of-service attacks**. It depends on
  proper management and control of system resources, and thus depends on the access
  control service and other security services.

## Security mechanisms (X.800)

- **Specific security mechanisms** (may be incorporated into the appropriate protocol
  layer to provide some of the OSI security services):
  - **Encipherment:** the use of mathematical algorithms to transform data into a form
    that is not readily intelligible (depends on an algorithm and zero or more keys).
  - **Digital signature:** data appended to, or a cryptographic transformation of, a data
    unit that allows a recipient to prove the source and integrity of the data unit and
    protect against forgery.
  - **Access control:** a variety of mechanisms that enforce access rights to resources.
  - **Data integrity:** a variety of mechanisms used to assure the integrity of a data
    unit or stream of data units.
  - **Authentication exchange:** a mechanism intended to ensure the identity of an entity
    by means of information exchange.
  - **Traffic padding:** the insertion of bits into gaps in a data stream to frustrate
    traffic analysis attempts.
  - **Routing control:** enables selection of particular physically secure routes for
    certain data and allows routing changes, especially when a breach of security is
    suspected.
  - **Notarization:** the use of a trusted third party to assure certain properties of a
    data exchange.
- **Pervasive security mechanisms** (not specific to any particular OSI security service
  or protocol layer): trusted functionality, security label, event detection, security
  audit trail, security recovery.

## Relationship between security services and mechanisms

| Service | Mechanisms that provide it |
|---|---|
| Peer entity authentication | encipherment, digital signature, authentication exchange |
| Data origin authentication | encipherment, digital signature |
| Access control | access control |
| Confidentiality | encipherment, routing control |
| Traffic flow confidentiality | encipherment, traffic padding, routing control |
| Data integrity | encipherment, digital signature, data integrity |
| Nonrepudiation | digital signature, data integrity, notarization |
| Availability | data integrity, authentication exchange |

## Cryptography: definitions

- **Cryptography** is the practice and study of techniques for secure communication in
  the presence of third parties (adversaries); the study of mathematical techniques
  related to aspects of information security such as confidentiality, data integrity,
  entity authentication and data origin authentication.
- Cryptography is about: **constructing and analyzing protocols** that prevent third
  parties or the public from reading private messages; the design of algorithms for
  **encryption, hashing, digital signatures** and key exchange.
- **Cryptanalysis:** the study of techniques for deciphering a message without any
  knowledge of the enciphering details ("breaking the code").
- **Cryptology:** the areas of cryptography and cryptanalysis together.

## Cryptography terminology

- **Plaintext:** the original message (intelligible). **Ciphertext:** the coded message
  (unintelligible).
- **Encryption (enciphering):** the process of converting from plaintext to ciphertext.
  **Decryption (deciphering):** restoring the plaintext from the ciphertext.
- **Encryption algorithm (cipher):** performs various substitutions and transformations
  on the plaintext. **Secret key:** an input to the encryption algorithm; the exact
  substitutions and transformations performed depend on the key.
- **Decryption algorithm:** essentially the encryption algorithm run in reverse; it takes
  the ciphertext and the secret key and produces the original plaintext.
- **Cryptographic system (cryptosystem):** the scheme as a whole (algorithms + keys).

## Cryptographic algorithms: three categories

- **Keyless algorithms:** do not use any key during cryptographic transformations.
  - **Cryptographic hash function:** turns a variable amount of text into a small,
    fixed-length value called a hash value, hash code or digest; used for message
    integrity and digital signatures. A hash function is one-way and collision resistant.
  - **Pseudorandom number generator (PRNG):** produces a deterministic sequence of
    numbers or bits that has the appearance of being a truly random sequence.
- **Single-key algorithms:** depend on the use of a **secret key** shared between the
  communicating parties.
  - **Symmetric encryption:** the same key is used for encryption and decryption.
    **Block cipher:** operates on data as a sequence of blocks (for example DES, AES).
    **Stream cipher:** operates on data as a sequence of bits (or bytes), encrypting one
    unit at a time.
  - **Message authentication code (MAC):** a data element associated with a data block
    or message; generated by a cryptographic transformation involving a secret key and,
    typically, a cryptographic hash function of the message; designed so that someone in
    possession of the secret key can verify the integrity of the message.
- **Two-key algorithms (asymmetric, public-key):** involve the use of two different but
  related keys: a **private key** known only to one user and a **public key** made
  available to others.
  - **Asymmetric encryption** (works in two ways: the public key encrypts and the private
    key decrypts for confidentiality; or the private key encrypts and the public key
    decrypts, as in signatures).
  - **Digital signature algorithm:** a value computed with a cryptographic algorithm and
    associated with a data object so that any recipient of the data can use the signature
    to verify the data's origin and integrity.
  - **Key exchange:** the process of securely distributing a symmetric key to two or
    more parties.
  - **User authentication:** the process of authenticating that a user attempting to
    access an application or service is genuine and, similarly, that the application or
    service is genuine.

## Standardization organizations

- **National Institute of Standards and Technology (NIST):** a US federal agency that
  deals with measurement science, standards and technology related to US government use
  and to the promotion of US private-sector innovation; its Federal Information
  Processing Standards (FIPS) and Special Publications (SP) have a worldwide impact (for
  example AES, SHA).
- **Internet Society (ISOC):** a professional membership society with worldwide
  organizational and individual membership; the organization home for the groups
  responsible for Internet infrastructure standards, including the **Internet
  Engineering Task Force (IETF)** and the **Internet Architecture Board (IAB)**; these
  organizations develop Internet standards and related specifications, published as
  **Requests for Comments (RFCs)**.
- **ITU-T (International Telecommunication Union, Telecommunication Standardization
  Sector):** the ITU is a United Nations agency in which governments and the private
  sector coordinate global telecom networks and services; ITU-T produces standards
  covering all fields of telecommunications, known as **Recommendations** (for example
  X.800).
- **ISO (International Organization for Standardization):** a worldwide federation of
  national standards bodies from more than 140 countries; a nongovernmental organization
  that promotes the development of standardization and related activities to facilitate
  the international exchange of goods and services.

## Key points of Chapter 1 (summary)

| Concept | Remember |
|---|---|
| CIA | confidentiality (no disclosure), integrity (no improper change), availability (timely access) |
| Passive attacks | release of message contents, traffic analysis; hard to detect, so prevent (encrypt) |
| Active attacks | masquerade, replay, modification, denial of service; hard to prevent, so detect and recover |
| X.800 services | authentication, access control, confidentiality, integrity, nonrepudiation (+ availability) |
| X.800 mechanisms | encipherment, digital signature, access control, data integrity, authentication exchange, traffic padding, routing control, notarization |
| Keyless algorithms | hash functions, PRNGs |
| Single-key | symmetric block/stream ciphers, MACs |
| Two-key | public-key encryption, digital signatures, key exchange, user authentication |
