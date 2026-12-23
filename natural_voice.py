"""The natural voice: speech made on this computer by Kokoro, a small open model (82 million
numbers, Apache 2.0). No internet, no key, nothing leaves the computer.

    install(progress)                    downloads its two files once (about 190 MB)
    speak("RTT = 30 ms")              -> sound, 24000, [(Word, start_s, end_s)]
    synthesize(text, "out.mp3", words)-> the MP3, and the time of every written word

What makes it sound like a teacher and not like a machine:
- spoken.py turns the text into what a person would say (numbers, symbols, abbreviations);
- every word is pronounced from a dictionary of 180,000 words (assets/voice/words_us.json.gz,
  from misaki, Apache 2.0: the one the model was trained with), plus COURSE_WORDS below;
- the pace changes with the content: slower for numbers and for the last sentence of a
  thought, a breath after a question so the listener can think (_pace, PAUSES).
"""
import gzip
import json
import re
import subprocess
import threading
import urllib.request
from functools import lru_cache
from pathlib import Path

import numpy as np

import spoken
from app_paths import CODE_DIR, DATA_DIR

RATE = 24000
FOLDER = DATA_DIR / "voice"
WORDS = CODE_DIR / "assets" / "voice" / "words_us.json.gz"
_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/"
# file here -> (file there, size in bytes)
FILES = {"kokoro.onnx": ("kokoro-v1.0.fp16.onnx", 163527961), "voices.bin": ("voices-v1.0.bin", 28214398)}
VOICE = "af_heart"                      # the teacher's voice (see VOICES)
VOICES = {"af_heart": "Heart (warm, the default)", "af_bella": "Bella (lively)", "am_michael": "Michael (calm)",
          "am_fenrir": "Fenrir (clear)", "bf_emma": "Emma (British)"}
SPEED = 0.95                            # a little slower than a conversation: students listen in their second language
PAUSES = {".": 0.34, "!": 0.34, "?": 0.62, "…": 0.5, ":": 0.24, "\n": 0.6}      # silence after a sentence, in seconds

# Words of the two courses that the dictionary does not know, or that it says in another way.
COURSE_WORDS = {
    "café": "kæfˈA", "ases": "ˌAˈɛsᵻz", "as's": "ˌAˈɛsᵻz", "fulfil": "fʊlfˈɪl",
    "ack": "ˈæk", "acks": "ˈæks", "acked": "ˈækt", "acking": "ˈækɪŋ", "nack": "nˈæk", "nacks": "nˈæks", "unacked": "ʌnˈækt",
    "sin": "sˈɪn", "fin": "fˈɪn", "arp": "ˈɑɹp", "nat": "nˈæt", "lan": "lˈæn", "lans": "lˈænz", "wan": "wˈæn", "mack": "mˈæk", "mib": "mˈɪb",
    "ex": "ˈɛks", "ored": "ˈɔɹd", "oring": "ˈɔɹɪŋ", "roo": "ɹˈu", "dev": "dˈɛv", "umass": "jˈumˌæs", "config": "kˈɑnfɪɡ", "fie": "fˈI", "foe": "fˌO",
    "datagram": "dˈATəɡɹˌæm", "datagrams": "dˈATəɡɹˌæmz", "keystream": "kˈistɹˌim", "traceroute": "tɹˈAsɹˌut", "hostname": "hˈOstnˌAm",
    "hostnames": "hˈOstnˌAmz", "netmask": "nˈɛtmˌæsk", "loopback": "lˈupbˌæk", "middlebox": "mˈɪdᵊlbˌɑks", "middleboxes": "mˈɪdᵊlbˌɑksᵻz",
    "playout": "plˈAˌWt", "wireshark": "wˈIəɹʃˌɑɹk", "arpanet": "ˈɑɹpənˌɛt", "tuple": "tˈupᵊl", "tuples": "tˈupᵊlz", "gzip": "ʤˈizˌɪp",
    "multicast": "mˈʌltikˌæst", "unicast": "jˈunəkˌæst", "anycast": "ˈɛnikˌæst", "piggyback": "pˈɪɡibˌæk", "piggybacked": "pˈɪɡibˌækt",
    "retransmit": "ɹˌitɹænzmˈɪt", "retransmits": "ɹˌitɹænzmˈɪts", "retransmitted": "ɹˌitɹænzmˈɪɾᵻd", "retransmission": "ɹˌitɹænzmˈɪʃən",
    "retransmissions": "ɹˌitɹænzmˈɪʃənz", "demultiplexing": "dˌimˈʌltəplˌɛksɪŋ", "demultiplex": "dˌimˈʌltəplˌɛks",
    "ciphertext": "sˈIfəɹtˌɛkst", "plaintext": "plˈAntˌɛkst", "cleartext": "klˈɪɹtˌɛkst", "autokey": "ˈɔɾOkˌi", "codebook": "kˈOdbˌʊk",
    "cryptosystem": "kɹˈɪptOsˌɪstəm", "cryptosystems": "kɹˈɪptOsˌɪstəmz", "coprime": "kOpɹˈIm", "totient": "tˈOʃᵊnt", "primality": "pɹImˈælᵻɾi",
    "digram": "dˈIɡɹˌæm", "digrams": "dˈIɡɹˌæmz", "xor": "ˈɛksˌɔɹ", "mod": "mˈɑd", "modulo": "mˈɑʤəlˌO", "subbytes": "sˈʌbbˌIts",
    "shiftrows": "ʃˈɪftɹˌOz", "mixcolumns": "mˈɪkskˌɑləmz", "addroundkey": "ˌædɹˈWndkˌi",
    "dijkstra": "dˈIkstɹə", "dijkstra's": "dˈIkstɹəz", "bellman": "bˈɛlmən", "kurose": "kəɹˈOsA", "ross": "ɹˈɔs", "san": "sˈɑn",
    "tahoe": "tˈɑhO", "reno": "ɹˈinO", "vegas": "vˈAɡəs", "euler": "ˈYləɹ", "euler's": "ˈYləɹz", "fermat": "fɛɹmˈɑ", "fermat's": "fɛɹmˈɑz",
    "rabin": "ɹˈAbɪn", "feistel": "fˈIstᵊl", "vernam": "vˈɜɹnəm", "vigenere": "vˌiʒənˈɛɹ", "vigenère": "vˌiʒənˈɛɹ", "playfair": "plˈAfˌɛɹ",
    "rijndael": "ɹˈIndˌɑl", "galois": "ɡælwˈɑ", "diffie": "dˈɪfi", "hellman": "hˈɛlmən", "rivest": "ɹɪvˈɛst", "shamir": "ʃəmˈɪɹ",
    "kerckhoffs": "kˈɜɹkhˌɔfs", "metcalfe": "mˈɛtkˌæf", "akamai": "ˈækəmˌI", "gnutella": "nutˈɛlə", "bittorrent": "bˈɪttˌɔɹənt",
    "ethernet": "ˈiθəɹnˌɛt", "aloha": "əlˈOhɑ", "cider": "sˈIdəɹ", "aka": "ˌAkˌAˈA", "app": "ˈæp", "apps": "ˈæps", "wifi": "wˈIfˌI",
    "behaviour": "bəhˈAvjəɹ", "colour": "kˈʌləɹ", "recognise": "ɹˈɛkəɡnˌIz", "acknowledgement": "əknˈɑlᵻʤmənt",
    "acknowledgements": "əknˈɑlᵻʤmənts", "subnet": "sˈʌbnˌɛt", "subnets": "sˈʌbnˌɛts", "subnetting": "sˈʌbnˌɛɾɪŋ", "inbox": "ˈɪnbˌɑks",
    "queueing": "kjˈuɪŋ", "queued": "kjˈud", "tradeoff": "tɹˈAdˌɔf", "timeout": "tˈImˌWt", "timeouts": "tˈImˌWts", "webpage": "wˈɛbpˌAʤ",
    "non": "nˈɑn", "intra": "ˈɪntɹə", "ann": "ˈæn", "ann's": "ˈænz", "gamal": "ɡəmˈɑl", "cerf": "sˈɜɹf", "kahn": "kˈɑn", "blum": "blˈʌm",
    "congruential": "kənɡɹuˈɛnʃᵊl", "organised": "ˈɔɹɡənˌIzd", "novell": "nOvˈɛl", "comcast": "kˈɑmkˌæst", "servent": "sˈɜɹvənt",
    "chmod": "sˌiˌAʧmˈɑd", "chown": "sˌiˌAʧˈOn", "stunnel": "ˈɛstˌʌnᵊl", "iptables": "ˌIpˈitˌAbᵊlz", "scapy": "skˈApi", "genpkey": "ʤˈɛnpˌikˌi", "shellshock": "ʃˈɛlʃˌɑk",
    "sudo": "sˈudu", "nslookup": "ˌɛnˌɛslˈʊkˌʌp", "localhost": "lˈOkᵊlhˌOst", "omar": "ˈOmɑɹ", "sara": "sˈɑɹə", "samy": "sˈæmi", "elgg": "ˈɛlɡ", "honeypot": "hˈʌnipˌɑt",
    "wildcard": "wˈIldkˌɑɹd", "notarization": "nˌOɾəɹəzˈAʃən", "diff": "dˈɪf", "classful": "klˈæsfᵊl", "favour": "fˈAvəɹ",
}

_VOCAB = {";": 1, ":": 2, ",": 3, ".": 4, "!": 5, "?": 6, "—": 9, "…": 10, '"': 11, "(": 12, ")": 13, "“": 14, "”": 15, " ": 16, "A": 24, "I": 25,
          "O": 31, "Q": 33, "T": 36, "W": 39, "Y": 41, "ᵊ": 42, "a": 43, "b": 44, "d": 46, "e": 47, "f": 48, "h": 50, "i": 51, "j": 52, "k": 53,
          "l": 54, "m": 55, "n": 56, "o": 57, "p": 58, "s": 61, "t": 62, "u": 63, "v": 64, "w": 65, "z": 68, "ɑ": 69, "ɐ": 70, "æ": 72, "ɔ": 76,
          "ð": 81, "ʤ": 82, "ə": 83, "ɛ": 86, "ɜ": 87, "ɡ": 92, "ɪ": 102, "ŋ": 112, "θ": 119, "ɹ": 123, "ɾ": 125, "ʃ": 131, "ʧ": 133, "ʊ": 135,
          "ʌ": 138, "ʒ": 147, "ˈ": 156, "ˌ": 157, "ᵻ": 177}
_VOWELS = "AIOQWYaeiouæɑɐɔəɛɜɪʊʌᵻ"
_TAUS = "AIOWYiuæɑəɛɪɹʊʌ"
_lock = threading.Lock()


# ---------- the files ----------
def available():
    """True when the voice is on this computer."""
    return all((FOLDER / name).is_file() and (FOLDER / name).stat().st_size == size for name, (_, size) in FILES.items()) and WORDS.is_file()


def megabytes():
    return round(sum(size for _, size in FILES.values()) / 1e6)


def install(progress=None):
    """Download the voice's files into the data folder. progress(done 0..1) is called while it
    runs. A half file is never used: it gets its name when it is complete."""
    FOLDER.mkdir(parents=True, exist_ok=True)
    total, done = sum(size for _, size in FILES.values()), 0
    for name, (there, size) in FILES.items():
        target = FOLDER / name
        if target.is_file() and target.stat().st_size == size:
            done += size
            continue
        part = target.with_suffix(".part")
        with urllib.request.urlopen(_URL + there, timeout=30) as web, open(part, "wb") as out:
            while chunk := web.read(1 << 18):
                out.write(chunk)
                done += len(chunk)
                if progress:
                    progress(done / total)
        if part.stat().st_size != size:
            part.unlink()
            raise RuntimeError("The voice could not be downloaded completely. Please try again.")
        part.replace(target)
    _model.cache_clear()


@lru_cache(maxsize=1)
def _model():
    import onnxruntime
    options = onnxruntime.SessionOptions()
    options.log_severity_level = 3
    session = onnxruntime.InferenceSession(str(FOLDER / "kokoro.onnx"), options, providers=["CPUExecutionProvider"])
    return session, np.load(FOLDER / "voices.bin")


# ---------- words -> sounds ----------
@lru_cache(maxsize=1)
def _dictionary():
    return json.loads(gzip.decompress(WORDS.read_bytes()).decode("utf-8"))


def _known(word):
    d = _dictionary()
    return COURSE_WORDS.get(word.lower()) or d.get(word) or d.get(word.lower()) or d.get(word.capitalize())


_VERB_BEFORE = {"to", "can", "will", "must", "may", "could", "should", "would", "might", "don't", "doesn't", "didn't", "not", "never", "can't",
                "won't", "we", "you", "they", "i", "who", "let", "let's", "that", "which", "always", "then", "we'll", "you'll", "they'll", "it'll"}
_NOUN_BEFORE = {"the", "a", "an", "this", "that", "each", "every", "its", "their", "his", "her", "my", "your", "our", "no", "one", "first", "last",
                "of", "in", "for", "with", "by", "any", "some", "new", "same", "duplicate", "two", "three", "other", "another"}


def _tagged(entry, word, before, after, at_end):
    """The pronunciation that fits: "to use" / "the use", "duplicate ACKs" / "duplicates it"."""
    if isinstance(entry, str):
        return entry
    if at_end and "None" in entry:
        return entry["None"]
    last, nxt = before.lower(), after.lower()
    if word.lower() == "used" and nxt == "to":
        return entry.get("VBD", entry["DEFAULT"])
    if word.lower() == "live" and last not in _VERB_BEFORE:
        return entry["DEFAULT"]
    if last in _NOUN_BEFORE and not (last == "that" and "VERB" in entry and nxt in ("the", "a", "it", "this")):
        return entry.get("NOUN") or entry["DEFAULT"]
    if last in _VERB_BEFORE or nxt in ("the", "a", "an", "it", "them", "this", "all", "every", "each", "its", "their", "your"):
        return entry.get("VERB") or entry["DEFAULT"]
    return entry["DEFAULT"]


def _with_s(ps):
    return ps + ("s" if ps[-1] in "ptkfθ" else "ᵻz" if ps[-1] in "szʃʒʧʤ" else "z")


def _with_ed(ps):
    if ps[-1] in "pkfθʃsʧ":
        return ps + "t"
    if ps[-1] == "d":
        return ps + "ᵻd"
    if ps[-1] == "t":
        return ps[:-1] + "ɾᵻd" if len(ps) > 1 and ps[-2] in _TAUS else ps + "ᵻd"
    return ps + "d"


def _with_ing(ps):
    return ps[:-1] + "ɾɪŋ" if len(ps) > 1 and ps[-1] == "t" and ps[-2] in _TAUS else ps + "ɪŋ"


def letters(word):
    """TCP -> "tee cee PEE": letter by letter, the last one strongest."""
    ps = ""
    for c in word:
        ps += (_dictionary().get(c.upper()) or "").replace("ˈ", "ˌ")
    head, mark, tail = ps.rpartition("ˌ")
    return head + "ˈ" + tail if mark else ps


# A last resort for a word nobody has listed: simple spelling rules, better than silence.
_SPELL = [("tion", "ʃən"), ("sion", "ʒən"), ("ture", "ʧəɹ"), ("ough", "O"), ("igh", "I"), ("eigh", "A"), ("sch", "sk"), ("tch", "ʧ"), ("dge", "ʤ"),
          ("ch", "ʧ"), ("sh", "ʃ"), ("th", "θ"), ("ph", "f"), ("wh", "w"), ("ck", "k"), ("qu", "kw"), ("ng", "ŋ"), ("kn", "n"), ("wr", "ɹ"),
          ("ee", "i"), ("ea", "i"), ("oo", "u"), ("oa", "O"), ("ai", "A"), ("ay", "A"), ("ou", "W"), ("ow", "W"), ("oi", "Y"), ("oy", "Y"), ("au", "ɔ"),
          ("aw", "ɔ"), ("er", "əɹ"), ("ir", "ɜɹ"), ("ur", "ɜɹ"), ("ar", "ɑɹ"), ("or", "ɔɹ"), ("a", "æ"), ("b", "b"), ("c", "k"), ("d", "d"), ("e", "ɛ"),
          ("f", "f"), ("g", "ɡ"), ("h", "h"), ("i", "ɪ"), ("j", "ʤ"), ("k", "k"), ("l", "l"), ("m", "m"), ("n", "n"), ("o", "ɑ"), ("p", "p"), ("r", "ɹ"),
          ("s", "s"), ("t", "t"), ("u", "ʌ"), ("v", "v"), ("w", "w"), ("x", "ks"), ("y", "i"), ("z", "z")]


def _spelled(word):
    word = re.sub(r"[^a-z]", "", word.lower())
    if not re.search(r"[aeiouy]", word) or len(word) <= 2:        # "dns", "rc": letters
        return letters(word)
    word = re.sub(r"([bcdfglmnprstz])\1", r"\1", word)
    if len(word) > 3 and word.endswith("e") and word[-2] not in "aeiou":
        word = word[:-1]
    out, k = "", 0
    while k < len(word):
        for spelling, sound in _SPELL:
            if word.startswith(spelling, k):
                out += sound
                k += len(spelling)
                break
        else:
            k += 1
    first = next((i for i, c in enumerate(out) if c in _VOWELS), None)
    return out if first is None else out[:first] + "ˈ" + out[first:]


def sounds(word, before="", after="", at_end=False, vowel_next=None):
    """The sounds of one spoken word, in the model's own alphabet."""
    low = word.lower()
    if low == "a" and word != "A":
        return "ɐ"
    if low == "an":
        return "ɐn"
    if low == "the":
        return "ði" if vowel_next else "ðə"
    if low == "to":
        return "tu" if at_end else "tʊ" if vowel_next else "tə"
    if len(word) > 1 and word.isupper() and word.isalpha():
        return letters(word)
    if (m := re.match(r"^([A-Z]{2,})('?s)$", word)):
        return _with_s(letters(m.group(1)))
    if len(word) == 1 and word.isalpha():
        return letters(word) if word != "I" else "ˌI"
    if (hit := _known(word)):
        return _tagged(hit, word, before, after, at_end)
    if low.endswith("'s") and (hit := _known(low[:-2])):
        return _with_s(_tagged(hit, low, before, after, at_end))
    for ending, repairs, join in (("ies", ("y",), _with_s), ("es", ("",), _with_s), ("s", ("",), _with_s), ("ied", ("y",), _with_ed),
                                  ("ed", ("", "e"), _with_ed), ("d", ("",), _with_ed), ("ing", ("", "e"), _with_ing)):
        if low.endswith(ending) and len(low) > len(ending) + 1:
            stem = low[:-len(ending)]
            for option in [stem + r for r in repairs] + ([stem[:-1]] if len(stem) > 2 and stem[-1] == stem[-2] else []):
                if (hit := _known(option)):
                    return join(_tagged(hit, option, before, after, at_end))
    for start, said in (("un", "ʌn"), ("non", "nˌɑn"), ("re", "ɹˌi"), ("de", "dˌi"), ("sub", "sˌʌb"), ("multi", "mˌʌlti"), ("inter", "ˌɪntəɹ"),
                        ("pre", "pɹˌi"), ("mis", "mˌɪs"), ("super", "sˌupəɹ"), ("over", "ˌOvəɹ"), ("under", "ˌʌndəɹ"), ("pseudo", "sˌudO")):
        if low.startswith(start) and len(low) > len(start) + 3 and (rest := sounds(low[len(start):], "", after)) and _known(low[len(start):]):
            return said + rest
    for cut in range(len(low) - 3, 2, -1):                       # two words written as one: "bufferbloat"
        if _known(low[:cut]) and _known(low[cut:]):
            one, two = _tagged(_known(low[:cut]), "", "", "", False), _tagged(_known(low[cut:]), "", "", "", False)
            return one + two.replace("ˈ", "ˌ")
    return _spelled(low)


_TOKENS = re.compile(r"[A-Za-zÀ-ÿ]+(?:['’][A-Za-z]+)?|[.,!?;:…]")


def phonemes(words):
    """The sounds of a list of spoken.Word: (string, [the index of the Word of each character])."""
    flat = []                                       # (index of the Word, token)
    for k, w in enumerate(words):
        for t in _TOKENS.findall(w.spoken.replace("-", " ")):
            flat.append((k, t.replace("’", "'")))
    out, owner = "", []
    said = [None] * len(flat)
    for j in range(len(flat) - 1, -1, -1):          # from the end: "the" depends on the sound after it
        k, t = flat[j]
        if t in ".,!?;:…":
            said[j] = t
            continue
        nxt = flat[j + 1][1] if j + 1 < len(flat) else "."
        prev = flat[j - 1][1] if j else ""
        following = (said[j + 1] or "").lstrip("ˈˌ") if nxt not in ".,!?;:…" and j + 1 < len(flat) else ""
        said[j] = sounds(t, prev if prev not in ".,!?;:…" else "", nxt if following else "", at_end=not following,
                         vowel_next=following[:1] in _VOWELS if following else None)
    for (k, t), ps in zip(flat, said):
        gap = "" if not out or t in ".,!?;:…" else " "
        clean = "".join(c for c in ps if c in _VOCAB)
        out += gap + clean
        owner += [k] * (len(gap) + len(clean))
    return out, owner


# ---------- sounds -> speech ----------
# A second, smaller model with livelier voices: Kitten TTS Mini 0.8 (KittenML, Apache 2.0). It reads the sounds in the
# alphabet of eSpeak, so the letters that stand for two sounds are written out for it.
KITTEN = {"Bella": "2-f", "Jasper": "2-m", "Luna": "3-f", "Bruno": "3-m", "Rosie": "4-f", "Hugo": "4-m", "Kiki": "5-f", "Leo": "5-m"}
_ESPEAK = {"A": "eɪ", "I": "aɪ", "O": "oʊ", "W": "aʊ", "Y": "ɔɪ", "ʤ": "dʒ", "ʧ": "tʃ", "ᵊ": "ə", "T": "ɾ", "Q": "əʊ"}
_KITTEN_IDS = {c: i for i, c in enumerate('$;:,.!?¡¿—…"«»“” ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'
                                          "ɑɐɒæɓʙβɔɕçɗɖðʤəɘɚɛɜɝɞɟʄɡɠɢʛɦɧħɥʜɨɪʝɭɬɫɮʟɱɯɰŋɳɲɴøɵɸθœɶʘɹɺɾɻʀʁɽʂʃʈʧʉʊʋⱱʌɣɤʍχʎʏʑʐʒʔʡʕʢǀǁǂǃˈˌːˑʼʴʰʱʲʷˠˤ˞↓↑→↗↘'̩'ᵻ")}


@lru_cache(maxsize=1)
def _kitten():
    import onnxruntime
    options = onnxruntime.SessionOptions()
    options.log_severity_level = 3
    return onnxruntime.InferenceSession(str(FOLDER / "kitten.onnx"), options, providers=["CPUExecutionProvider"]), np.load(FOLDER / "kitten.npz")


def _infer_kitten(ps, voice, speed):
    session, voices = _kitten()
    ids, first = [], []                                      # first: where the sound of each character of ps begins in ids
    for c in ps:
        first.append(len(ids))
        ids += [_KITTEN_IDS[x] for x in _ESPEAK.get(c, c) if x in _KITTEN_IDS]
    style = voices[f"expr-voice-{KITTEN[voice]}"]
    with _lock:
        sound, lengths = session.run(None, {"input_ids": np.array([[0, *ids, 10, 0]], dtype=np.int64), "speed": np.array([speed], np.float32),
                                            "style": np.asarray(style[min(len(ps), len(style) - 1)], np.float32).reshape(1, -1)})
    sound, lengths = np.asarray(sound, np.float32).ravel(), np.asarray(lengths, np.float64).ravel()
    edges = np.concatenate([[0], np.cumsum(lengths)]) * (len(sound) / max(lengths.sum(), 1)) / RATE
    return sound, edges[1:][np.array([*first, len(ids)])]


def _infer(ps, voice, speed):
    """One run of the model: (sound, the time where each character of ps starts, plus the end)."""
    if voice in KITTEN:
        return _infer_kitten(ps, voice, speed)
    session, voices = _model()
    ids = [_VOCAB[c] for c in ps][:509]
    names = {i.name: i.type for i in session.get_inputs()}
    tokens = "input_ids" if "input_ids" in names else "tokens"
    style = np.asarray(_style(voices, voice)[min(len(ids), 510) - 1], dtype=np.float32).reshape(1, -1)
    kind = np.float32 if "float" in names["speed"] else np.int32
    with _lock:
        out = session.run(None, {tokens: np.array([[0, *ids, 0]], dtype=np.int64), "style": style, "speed": np.array([speed], dtype=kind)})
    sound = np.asarray(out[0], dtype=np.float32).ravel()
    lengths = np.asarray(out[1], dtype=np.float64).ravel()
    edges = np.concatenate([[0], np.cumsum(lengths)]) * (len(sound) / max(lengths.sum(), 1))
    return sound, edges[1:-1] / RATE                         # without the silent mark before and after


@lru_cache(maxsize=8)
def _blend(name):
    voices = _model()[1]
    parts = [p.split("*") if "*" in p else ("1", p) for p in name.split("+")]
    total = sum(float(w) for w, _ in parts)
    return sum(voices[v] * (float(w) / total) for w, v in parts)


def _style(voices, name):
    """A voice by name, or a mix: "0.7*af_heart+0.3*af_bella"."""
    return _blend(name) if "+" in name else voices[name]


# Voices with a character: (a voice or a mix, how fast, how much smaller the speaker is: 1.1 sounds ten percent higher)
CHARACTERS = {}


def _smaller(sound, starts, by):
    """The same words from a smaller body: higher, and with a smaller mouth. (Played faster; the model spoke slower before.)"""
    if by == 1 or len(sound) < 2:
        return sound, starts
    return np.interp(np.arange(0, len(sound) - 1, by), np.arange(len(sound)), sound).astype(np.float32), [s / by for s in starts]


def _loud(sound, level=0.012):
    """Where the speech starts and ends (without the silence around it)."""
    frame = 240
    if len(sound) < frame:
        return 0, len(sound)
    rms = np.sqrt((sound[: len(sound) // frame * frame].reshape(-1, frame) ** 2).mean(axis=1))
    on = np.flatnonzero(rms > level * max(1e-6, float(rms.max()) / 0.25) * 0.5)
    if not on.size:
        return 0, len(sound)
    return max(0, on[0] * frame - 480), min(len(sound), (on[-1] + 1) * frame + 1200)


def _sentences(words):
    """Lists of Word, one for each sentence; a line break of the text also ends one."""
    out, now = [], []
    for w in words:
        now.append(w)
        if re.search(r"[.!?…][\"”')]*$", w.spoken):
            out.append(now)
            now = []
    if any(w.spoken for w in now):
        out.append(now)
    elif now and out:
        out[-1] += now
    return out


def _pace(sentence, last, count):
    """How fast a sentence is said: slower with many numbers and at the end of a thought."""
    said = " ".join(w.spoken for w in sentence)
    numbers = len(re.findall(r"\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|\w+teen|\w+ty|hundred|thousand|million|point)\b", said))
    share = numbers / max(1, len(said.split()))
    pace = 1.0 - min(0.1, share * 0.25)
    if last and count > 2:
        pace -= 0.03
    if len(said.split()) <= 5:                       # a short one is said with weight
        pace -= 0.03
    return pace


def speak(text, voice=None, speed=1.0, known=(), contract=True, words=None, mouth=None):
    """Say a text. Returns (sound as float32, RATE, [(Word, start_s, end_s)] for every written
    word that is said). mouth: a list that is filled with (sound of speech, start_s), for a
    mascot whose lips move with the words (mouth_track)."""
    voice, tempo, small = CHARACTERS.get(voice or VOICE, (voice or VOICE, 1, 1))
    words = words if words is not None else spoken.read(text, contract, known)
    sounds_out, times, at = [], [], 0.0
    lines = {i for i, w in enumerate(words) if text and "\n" in text[w.end:words[i + 1].start if i + 1 < len(words) else len(text)]}
    sentences = _sentences(words)
    index = {id(w): i for i, w in enumerate(words)}
    for n, sentence in enumerate(sentences):
        pace = SPEED * speed * tempo / small * _pace(sentence, n == len(sentences) - 1, len(sentences))
        for part in _parts(sentence):
            ps, owner = phonemes(part)
            if not ps.strip(" .,!?;:…"):
                continue
            sound, starts = _smaller(*_infer(ps, voice, pace), small)
            a, b = _loud(sound)
            sound = sound[a:b].copy()
            fade = min(240, len(sound) // 4)
            sound[:fade] *= np.linspace(0, 1, fade)
            sound[-fade:] *= np.linspace(1, 0, fade)
            length, off = len(sound) / RATE, a / RATE
            for k in sorted(set(owner)):
                mine = [i for i, o in enumerate(owner) if o == k and ps[i] not in " .,!?;:…"]
                if mine:
                    s = starts[mine[0]] if mine[0] < len(starts) else length
                    e = starts[mine[-1] + 1] if mine[-1] + 1 < len(starts) else length + off
                    times.append((part[k], round(float(at + min(max(s - off, 0), length)), 3),
                                  round(float(at + min(max(e - off, 0), length)), 3)))
            if mouth is not None:
                mouth += [(c, round(float(at + min(max(starts[i] - off, 0), length)), 3)) for i, c in enumerate(ps) if i < len(starts)]
            sounds_out.append(sound)
            at += length
        end = next((c for c in reversed(" ".join(w.spoken for w in sentence).strip()) if c in PAUSES), ".")
        rest = PAUSES["\n"] if index[id(sentence[-1])] in lines else PAUSES[end]
        if n < len(sentences) - 1:
            sounds_out.append(np.zeros(int(rest / speed * RATE), dtype=np.float32))
            at += int(rest / speed * RATE) / RATE
    sound = np.concatenate(sounds_out) if sounds_out else np.zeros(1, dtype=np.float32)
    top = float(np.abs(sound).max()) or 1.0
    return sound * min(1.4, 0.89 / top), RATE, times


# how a mouth looks for each sound: (how open, how round), 0 to 1
_LIPS = {**dict.fromkeys("ɑæʌa", (.95, .1)), "I": (.85, .1), "W": (.85, .5), "A": (.6, 0), "ɛ": (.65, 0), **dict.fromkeys("iɪᵻ", (.36, 0)),
         **dict.fromkeys("Oɔo", (.7, .85)), **dict.fromkeys("uʊ", (.42, 1)), "Y": (.7, .7), **dict.fromkeys("əɜᵊɐ", (.42, .2)),
         **dict.fromkeys("mbp", (0, .1)), **dict.fromkeys("fv", (.13, 0)), **dict.fromkeys("wɹ", (.26, .8)),
         **dict.fromkeys("ʃʒʧʤ", (.28, .6)), **dict.fromkeys(".,!?;:…", (0, 0))}


def mouth_track(sounds_of_speech):
    """The mouth over time, from speak(..., mouth=[...]): [[t, open, round]], only where it changes."""
    out = [[0.0, 0, 0]]
    for c, t in sounds_of_speech:
        if c in "ˈˌ" or (c == " " and out[-1][1] <= .3):
            continue
        shape = _LIPS.get(c, (.22, .1)) if c != " " else (.1, .1)
        if [shape[0], shape[1]] != out[-1][1:]:
            out.append([round(t, 2), shape[0], shape[1]])
    return out


def _parts(sentence):
    """A very long sentence in pieces the model can take, cut at commas."""
    if len(" ".join(w.spoken for w in sentence)) < 380:
        return [sentence]
    out, now = [], []
    for w in sentence:
        now.append(w)
        if sum(len(x.spoken) + 1 for x in now) > 200 and re.search(r"[,;:]$", w.spoken) or sum(len(x.spoken) + 1 for x in now) > 360:
            out.append(now)
            now = []
    return out + ([now] if now else [])


def synthesize(text, out_path, words=None, voice=None, speed=1.0, known=(), contract=True, quality="48k"):
    """Say a text into an MP3 (or .ogg, .wav) file. words: a list that is filled with
    (written word, start_s, end_s)."""
    import binaries
    sound, rate, times = speak(text, voice, speed, known, contract)
    codec = ["-c:a", "libopus", "-b:a", "28k", "-application", "voip"] if str(out_path).endswith((".ogg", ".opus")) else \
        ["-c:a", "pcm_s16le"] if str(out_path).endswith(".wav") else ["-c:a", "libmp3lame", "-b:a", quality]
    run = subprocess.run([binaries.require_tool("ffmpeg"), "-y", "-loglevel", "error", "-f", "f32le", "-ar", str(rate), "-ac", "1", "-i", "-",
                          *codec, str(out_path)], input=sound.astype("<f4").tobytes(), capture_output=True, timeout=300, **binaries.NO_WINDOW)
    if run.returncode or not Path(out_path).exists():
        raise RuntimeError("the voice could not be saved: " + run.stderr.decode(errors="replace")[-200:])
    if words is not None:
        words[:] = [(re.sub(r"^[(\[{\"“'‘*_`]+|[)\]}\"”’*_`.,!?;:…]+$", "", w.written) or w.written, s, e) for w, s, e in times]
    return voice or VOICE
