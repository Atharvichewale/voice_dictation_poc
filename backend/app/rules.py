"""Rule parser: question number, marks, option letters, answer and spoken question type.

Matching is done on whole words, because regex \\b and \\w break on Devanagari vowel signs.
"""
import re
import unicodedata

def normalise(text):
    """Lower-case, unify digits and nasal signs, turn punctuation into spaces."""
    text = unicodedata.normalize("NFC", text or "").replace("\u200d", "").replace("\u200c", "").replace("ँ", "ं").lower()
    out = []
    for ch in text:
        cat = unicodedata.category(ch)
        out.append(str(unicodedata.digit(ch)) if cat == "Nd" else ch if cat[0] in "LMN" else " ")
    return " ".join("".join(out).split())

def tokenise(text):
    """[(normalised word, start, end)] with positions in the original text."""
    toks, start = [], None
    for i, ch in enumerate(text + " "):
        wordy = unicodedata.category(ch)[0] in "LMN" or ch in "\u200c\u200d"
        if wordy and start is None: start = i
        if not wordy and start is not None:
            toks.append((normalise(text[start:i]), start, i)); start = None
    return toks

_num = """1 one एक वन|2 two दो दोन टू|3 three तीन थ्री|4 four चार फोर|5 five पांच पाच फाइव|6 six छह छः छ छे सहा सिक्स
7 seven सात सेवन|8 eight आठ एट|9 nine नौ नऊ नाइन|10 ten दस दहा टेन|11 eleven ग्यारह अकरा|12 twelve बारह बारा
13 thirteen तेरह तेरा|14 fourteen चौदह चौदा|15 fifteen पंद्रह पन्द्रह पंधरा|16 sixteen सोलह सोळा|17 seventeen सत्रह सतरा
18 eighteen अठारह अठरा|19 nineteen उन्नीस एकोणीस|20 twenty बीस वीस|25 पच्चीस पंचवीस|30 thirty तीस|40 forty चालीस चाळीस|50 fifty पचास पन्नास"""
NUM = {}
for row in re.split(r"[|\n]", _num):
    n, *words = row.split()
    for w in words: NUM[normalise(w)] = int(n)
def to_int(w): return int(w) if w.isdigit() else NUM.get(w)
def alt(words): return "(?:" + "|".join(sorted({normalise(w) for w in words}, key=len, reverse=True)) + ")"
N = r"(\d{1,3}|" + alt(NUM)[3:]

LETTERS = {"A": "a ए अ", "B": "b be bee बी ब", "C": "c see sea सी स", "D": "d dee डी ड द", "E": "e ई इ", "F": "f एफ फ"}
def letter_map(lang):
    m = {normalise(w): L for L, ws in LETTERS.items() for w in ws.split()}
    m.update({w: "ABCDEF"[n - 1] for w, n in NUM.items() if 1 <= n <= 6})
    m.update({str(i): "ABCDEF"[i - 1] for i in range(1, 7)})
    # The same letter means different things: Marathi lists run अ ब क ड, Hindi lists run क ख ग घ.
    m.update({"क": "C"} if lang == "mr" else {"क": "A", "ख": "B", "ग": "C", "घ": "D"})
    return m

OPT  = alt("option options विकल्प ऑप्शन ऑप्शंस पर्याय".split())
TRUE_WORDS, FALSE_WORDS = [{normalise(w) for w in s.split()} for s in ("true सही सत्य बरोबर ट्रू", "false गलत ग़लत असत्य चूक चुकीचे फॉल्स")]
ANSWER = (r"(?:(?:the )?(?:correct|right) (?:answer|option)|" + alt(["सही उत्तर","सही जवाब","सही विकल्प","सही ऑप्शन","योग्य उत्तर","बरोबर उत्तर","अचूक उत्तर","योग्य पर्याय"])
          + r")(?: (?:is|है|आहे))?(?! (?:चुनिए|चुनें|चुनो|निवडा|लिखिए|लिहा|दीजिए|द्या))"
          + r"|(?:the )?answer is|answer(?= option )|(?:उत्तर|जवाब) (?:है|आहे)|(?:उत्तर|जवाब)(?= " + alt("विकल्प ऑप्शन पर्याय option".split()) + " )"
          + r"|(?:answer|उत्तर|जवाब)(?= " + alt(TRUE_WORDS | FALSE_WORDS) + r"(?: (?:है|आहे))? $)")
TYPES = [   # (type, spoken phrases, is it an announcement to remove from the question text?)
    ("true_false", ["true or false","true false","सही या गलत","सत्य या असत्य","चूक की बरोबर","बरोबर की चूक","चूक किंवा बरोबर","सत्य की असत्य","ट्रू और फॉल्स"], True),
    ("fill_blank", ["fill in the blanks","fill in the blank","fill the blank","रिक्त स्थान भरिए","रिक्त स्थान भरो","रिक्त स्थान","खाली जगह भरो","रिकाम्या जागा भरा","रिकामी जागा भरा","फिल इन द ब्लैंक"], True),
    ("match",      ["match the following","match the pairs","match the columns","जोड़ी मिलाइए","जोड़ी मिलाओ","मिलान कीजिए","मिलान करो","जोड्या लावा","जोड्या जुळवा","मैच द फॉलोइंग"], False),
    ("short_answer", ["short answer question","short answer","लघु उत्तरीय प्रश्न","लघु उत्तरीय","लघुत्तरी प्रश्न","लघुत्तरी"], True),
    ("long_answer",  ["long answer question","long answer","दीर्घ उत्तरीय प्रश्न","दीर्घ उत्तरीय","दीर्घोत्तरी प्रश्न","दीर्घोत्तरी"], True),
    ("mcq",          ["multiple choice question","multiple choice","बहुविकल्पीय प्रश्न","बहुविकल्पीय","बहुपर्यायी प्रश्न","बहुपर्यायी"], True),
    ("short_answer", ["in one sentence","in short","briefly","एक वाक्य में","संक्षेप में","एका वाक्यात","थोडक्यात"], False),
    ("long_answer",  ["in detail","विस्तार से","सविस्तर"], False),
]
BLANK = r" (?:dash|blank|डैश|डॅश|ब्लैंक|रिक्त स्थान|खाली जगह|रिकामी जागा)(?=[ .,।?])"

def parse_rules(text, lang="en"):
    """Returns the fields the rules are sure about, plus `stem`: what is left as the question itself."""
    toks = tokenise(text); words = [t[0] for t in toks]
    joined = " " + " ".join(words) + " "
    used = [False] * len(toks)
    def span(m, g=0):
        s = m.start(g) + (joined[m.start(g)] == " "); body = joined[s:m.end(g)].strip()
        i = joined[:s].count(" ") - 1
        return i, i + len(body.split())
    def free(i, j): return not any(used[i:j])
    def claim(i, j): used[i:j] = [True] * (j - i)
    def piece(i, j):
        return text[toks[i][1]:toks[j - 1][2]].strip() if j > i else ""
    out = {"number": None, "marks": None, "type": None, "options": [], "answer": None}

    # Question number: only near the start, so "प्रश्न एक ..." later in a sentence is ignored.
    m = re.search(r" (?:question|सवाल|प्रश्न|क्वेश्चन)(?: (?:number|no|संख्या|क्रमांक|नंबर|नं))? " + N + r"(?= )", joined)
    if m and span(m)[0] <= 5:
        i, j = span(m); out["number"] = to_int(m.group(1)); claim(i, j)

    # Marks: near the start or at the very end, so "scored 40 marks" inside a sum is ignored.
    unit = alt("marks mark अंक अंकों अंकांचा अंकांसाठी नंबर गुण गुणांचा गुणांसाठी मार्क मार्क्स".split())
    hits = [(m, 1) for m in re.finditer(r"(?: for)?(?: carries)? " + N + " " + unit + r"(?: (?:का|के लिए|के|की|साठी|चा|question))?(?= )", joined)]
    hits += [(m, 1) for m in re.finditer(r" (?:marks|मार्क्स) " + N + r"(?= )", joined)]
    for m, g in hits:
        i, j = span(m)
        if free(i, j) and (i <= 8 or j >= len(toks) - 1):
            out["marks"] = to_int(m.group(g)); claim(i, j); break

    for kind, phrases, announce in TYPES:
        m = re.search(" " + alt(phrases) + r"(?= )", joined)
        if m:
            out["type"] = kind; i, j = span(m)
            if announce and i <= 12 and free(i, j): claim(i, j)
            break

    letters = letter_map(lang)
    marks_at = [(span(m), letters[m.group(1)]) for m in re.finditer(" " + OPT + r"(?: (?:number|नंबर))? (" + "|".join(sorted(letters, key=len, reverse=True)) + r")(?= )", joined)]
    answers = [span(m) for m in re.finditer(" (?:" + ANSWER + r")(?= )", joined)]
    first_opt = marks_at[0][0][0] if marks_at else None
    answers = [a for a in answers if (a[0] > first_opt if first_opt is not None and not any(a[0] <= s[0][0] <= a[1] + 1 for s in marks_at[:1]) else a[0] > 1)]
    end = len(toks)
    while end and used[end - 1]: end -= 1
    ans_start = end
    if answers:
        ans_start, j = answers[-1]
        i = j
        if i < end and re.fullmatch(OPT, words[i]): i += 1; marked = True
        else: marked = False
        k = end
        while k > i and words[k - 1] in {"है", "आहे"}: k -= 1
        if i < k and words[i] in letters and (marked or k - i == 1) and (marks_at or marked): out["answer"] = letters[words[i]]
        elif i < k: out["answer"] = piece(i, k)
        claim(ans_start, end)
    marks_at = [x for x in marks_at if x[0][0] < ans_start]
    if len(marks_at) >= 2:
        for n, ((i, j), L) in enumerate(marks_at):
            stop = marks_at[n + 1][0][0] if n + 1 < len(marks_at) else ans_start
            k = next((q for q in range(j, stop) if used[q]), stop)
            while k > j and words[k - 1] in {"and", "और", "आणि"}: k -= 1
            out["options"].append({"label": L, "text": piece(j, k)})
        claim(marks_at[0][0][0], ans_start)
        out["type"] = "mcq"
    if out["type"] == "true_false" and out["answer"]:
        w = normalise(out["answer"])
        out["answer"] = "True" if w in TRUE_WORDS else "False" if w in FALSE_WORDS else out["answer"]

    # Stem = unclaimed stretches of the original text, original punctuation kept.
    parts, i = [], 0
    while i < len(toks):
        if used[i]: i += 1; continue
        j = i
        while j < len(toks) and not used[j]: j += 1
        parts.append(text[toks[i][1]:(toks[j][1] if j < len(toks) else len(text))].strip(" ,;:-–")); i = j
    out["stem"] = clean_stem(" ".join(p for p in parts if p), out["type"])
    return out

def clean_stem(s, kind):
    if kind == "fill_blank" and "__" not in s:
        s = re.sub(BLANK, " _____", " " + s + " ")
    s = re.sub(r"\s+", " ", s).strip(" ,;:-–")
    s = re.sub(r"^(?:[.।?!]\s*)+", "", s)
    s = re.sub(r"[\s,]+(?:the )?options are[\s.:]*$|[\s,]+(?:and )?the$", "", s, flags=re.I)
    return s[:1].upper() + s[1:]
