import re


MAX_SENTENCES = 4

TECH = {
    "startup-config": "startup config",
    "running-config": "running config",
    "rommon": "ROM monitor mode",
    "ios": "eye oh ess",
    "cli": "command line",
    "nvram": "en vee ram",
    "setup register": "setup register",
}


def spokenize(text: str) -> str:

    # remove command dumps
    text = re.sub(r"[>#].*", "", text)

    # remove versions / bootloader junk
    text = re.sub(r"system bootstrap.*", "", text, flags=re.I)

    # remove parentheses
    text = re.sub(r"\([^)]*\)", "", text)

    # normalize whitespace
    text = re.sub(r"\s+", " ", text)

    t = text.lower()

    for k, v in TECH.items():
        t = t.replace(k, v)

    sentences = re.split(r"\.|\n", t)

    clean = []

    for s in sentences:
        s = s.strip()
        if len(s.split()) < 3:
            continue
        clean.append(s)

    clean = clean[:MAX_SENTENCES]

    spoken = ". ".join(clean)

    return spoken.capitalize() + "."