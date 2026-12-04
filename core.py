import re
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

CITE = re.compile(r"\[(S\d+)\]")
WORD = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")
STOP = set("""a an the and or but if of to in on at by for with from as is are was were be been being it its this that these those which who whom whose what when where why how than then so such not no nor only also very can could may might must shall should will would do does did has have had having into over under about after before between during through their there they them his her he she we our you your i more most other some any each all both few many much one two three per via up down out off""".split())

class BudgetExceeded(Exception):
    def __init__(self, scope, agent):
        super().__init__(f"{scope} budget exceeded ({agent})")
        self.scope = scope
        self.agent = agent

class Budget:
    def __init__(self, total_tokens, per_role=None, max_calls=None):
        self.total = total_tokens
        self.per_role = dict(per_role or {})
        self.max_calls = max_calls
        self.used = {}
        self.used_total = 0
        self.calls = 0

    def check(self, agent):
        if self.used_total >= self.total:
            raise BudgetExceeded("total", agent)
        if self.max_calls is not None and self.calls >= self.max_calls:
            raise BudgetExceeded("calls", agent)
        role = agent.split(":")[0]
        cap = self.per_role.get(role)
        if cap is not None and self.used.get(agent, 0) >= cap:
            raise BudgetExceeded("agent", agent)

    def charge(self, agent, tokens):
        if isinstance(tokens, bool) or not isinstance(tokens, int) or tokens < 0:
            raise ValueError("tokens must be a non-negative integer")
        self.used[agent] = self.used.get(agent, 0) + tokens
        self.used_total += tokens
        self.calls += 1

    def remaining(self, agent):
        total_left = self.total - self.used_total
        role = agent.split(":")[0]
        cap = self.per_role.get(role)
        if cap is None:
            return max(0, total_left)
        agent_left = cap - self.used.get(agent, 0)
        return max(0, min(total_left, agent_left))

    def summary(self):
        return {"tokens": self.used_total, "calls": self.calls,
                "by_agent": {a: self.used[a] for a in sorted(self.used)}}

def canonical_url(url):
    p = urlsplit(url.strip())
    scheme = p.scheme.lower()
    host = (p.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    if scheme == "http":
        scheme = "https"
    port = f":{p.port}" if p.port else ""
    netloc = host + port
    path = p.path or "/"
    if path != "/":
        path = path.rstrip("/") or "/"
    blocked = {"fbclid", "gclid", "ref", "mc_cid", "mc_eid"}
    query = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
             if not k.lower().startswith("utm_") and k.lower() not in blocked]
    query.sort(key=lambda item: (item[0], item[1]))
    return urlunsplit((scheme, netloc, path, urlencode(query), ""))

def norm_quote(text):
    return " ".join(text.split()).casefold()

class Memory:
    def __init__(self):
        self.sources = {}
        self.notes = []

    def add(self, note):
        claim, quote, url = note.get("claim"), note.get("quote"), note.get("url")
        if not all(isinstance(x, str) and x.strip() for x in (claim, quote, url)):
            return None
        key = canonical_url(url)
        if key not in self.sources:
            sid = f"S{len(self.sources) + 1}"
            self.sources[key] = {"id": sid, "url": url,
                                 "title": note.get("title") or url}
        sid = self.sources[key]["id"]
        qnorm = norm_quote(quote)
        if any(n["source"] == sid and norm_quote(n["quote"]) == qnorm for n in self.notes):
            return None
        saved = dict(note)
        saved["id"] = f"N{len(self.notes) + 1}"
        saved["source"] = sid
        self.notes.append(saved)
        return saved["id"]

    def source_list(self):
        return sorted(self.sources.values(), key=lambda s: int(s["id"][1:]))

def content_words(text):
    return {w for w in WORD.findall(CITE.sub(" ", text).lower())
            if w not in STOP and len(w) > 1}

def overlap(sentence, quote):
    words = content_words(sentence)
    return len(words & content_words(quote)) / len(words) if words else 0.0

def split_sentences(text):
    out = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        line = re.sub(r"^[-*]\s+", "", line)
        for part in re.split(r'(?<=[.!?])\s+(?=[A-Z0-9"\'(])', line):
            if part.strip():
                out.append(part.strip())
    return out

def check_report(report, sources, min_overlap=0.3):
    results = []
    counts = {"ok": 0, "uncited": 0, "unknown_id": 0, "unsupported": 0}
    for sentence in split_sentences(report):
        ids = list(dict.fromkeys(CITE.findall(sentence)))
        support = 0.0
        if not ids:
            status = "uncited"
        elif any(sid not in sources for sid in ids):
            status = "unknown_id"
        else:
            scores = [overlap(sentence, quote)
                      for sid in ids
                      for quote in sources[sid].get("quotes", [])]
            support = max(scores, default=0.0)
            status = "unsupported" if support < min_overlap else "ok"
        counts[status] += 1
        results.append({"text": sentence, "ids": ids, "status": status,
                        "support": round(support, 2)})
    return {"ok": bool(results) and all(x["status"] == "ok" for x in results),
            "sentences": results, "counts": counts}

def build_demo_report(topic, notes, sources):
    # Select evidence notes and cite the source IDs stored in Memory.
    chosen = []
    seen = set()
    for note in notes:
        sid = note["source"]
        if sid not in seen:
            chosen.append((note["claim"], sid))
            seen.add(sid)
    if not chosen:
        return f"# {topic}\n\nNo evidence notes were available."
    lines = [f"# {topic}", ""]
    for claim, sid in chosen:
        claim = claim.strip()
        if claim and claim[-1] not in ".!?":
            claim += "."
        lines.append(f"{claim} [{sid}]")
    return "\n".join(lines)

def evaluate_report(check_result, threshold=0.7):
    sentences = check_result["sentences"]
    total = len(sentences)
    passed = check_result["counts"]["ok"]
    rate = passed / total if total else 0.0
    return {"pass_rate": round(rate, 3), "threshold": threshold,
            "passed": total > 0 and rate >= threshold and check_result["ok"]}
