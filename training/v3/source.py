import csv
import io
import re
import urllib.request

url = "https://huggingface.co/datasets/abhip1710/twcs/resolve/fd9caf0d5e4b7851b93d21b24cfed06df477a4b3/twcs.csv"


def clean(s):
    s = re.sub(r"@\w+|https?://\S+", " ", s)
    if re.search(r"\d{4}|@|\b(?:street|avenue|email|phone|address|postcode)\b", s, re.I):
        return ""
    return " ".join(s.split())


patterns = {
    "policy": r"\b(?:return policy|refund policy|warranty|returns policy|return window|shipping policy|how long (?:do|does|can|will).*?(?:refund|return|shipping|delivery)|how many days.*return)\b",
    "handoff": r"\b(?:speak (?:to|with)|talk to|human|real person|representative|charged twice|double charged|cancel my order|customer service (?:number|phone)|call me)\b",
    "track": r"\b(?:where is my|where.s my|track my|when will my|status of my|where my) (?:parcel|order|package|delivery|shipment)\b",
    "return": r"\b(?:need to return|want to return|can i return|return my|return this|send (?:it|this) back)\b",
    "greeting": r"^(?:thanks|thank you|hi|hello|good morning|thanks so much|thank you so much)[.! ]*$",
    "unsupported": r"\b(?:wifi|flight|boarding pass|spotify|itunes|ios update|broadband|flights|airport|mobile data)\b",
}


def fetch():
    with urllib.request.urlopen(url, timeout=90) as resp:
        for i, r in enumerate(csv.DictReader(io.TextIOWrapper(resp, encoding="utf-8-sig"))):
            if i >= 400000:
                break
            if r["inbound"].lower() != "true" or r["in_response_to_tweet_id"]:
                continue
            s = clean(r["text"])
            if not 4 <= len(s) <= 170:
                continue
            hits = [k for k, p in patterns.items() if re.search(p, s, re.I)]
            if len(hits) == 1:
                yield i, r["tweet_id"], r["author_id"], s, hits[0]


def thanks():
    with urllib.request.urlopen(url, timeout=90) as resp:
        for i, r in enumerate(csv.DictReader(io.TextIOWrapper(resp, encoding="utf-8-sig"))):
            if i >= 400000:
                break
            if r["inbound"] != "True":
                continue
            text = clean(r["text"])
            if re.fullmatch(
                r"(thanks|thank you|cheers|much appreciated|many thanks|hi there|hello there|good afternoon|good evening).{4,40}",
                text,
                re.I,
            ):
                yield i, r["tweet_id"], r["author_id"], text, "greeting"
