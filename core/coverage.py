"""Coverage check: catch bidder obligations the model skipped. Pure Python, no LLM.

The extractor can silently drop a clause (a warranty term, a bid-validity period, one
attachment in a lettered list). A dropped mandatory clause is the worst failure this tool
can have, because the user never sees it. So after extraction we scan the document ourselves
for sentences that oblige the bidder, and every one that no extracted quote covers comes back
as a "Needs Review" row marked as added by the coverage check.

It is deliberately biased towards flagging too much: a false alarm costs the reviewer a
click; a miss can cost the bid.
"""
import re
from typing import List

from core.ingest import Page
from core.schemas import Requirement
from core.verify import norm

OBLIGATION = re.compile(r"\b(shall|must|required|is mandatory|are mandatory|mandatory)\b", re.I)
BIDDER_WORDS = re.compile(r"\b(bidder|bidders|bid|bids|tenderer|tenderers|contractor|supplier|firm|"
                          r"vendor|consultant|applicant|equipment|goods|warranty|proposal)\b", re.I)
# Rules aimed at the procuring agency or at evaluation, not things the bidder must do.
AGENCY_ONLY = re.compile(r"(procuring agency|will be evaluated|shall be evaluated|non-responsive|"
                         r"may reject|shall be rejected|reserves the right|shall be opened|"
                         r"will be opened|shall not affect)", re.I)
ATTACH_INTRO = re.compile(r"(documents?|following).{0,60}\b(attach|attached|submit|submitted|enclose|provide)", re.I)
CLAUSE_START = re.compile(r"(?=(?:^|\s)\d{1,2}\.\d{1,2}(?:\.\d{1,2})?\s)")
LETTERED = re.compile(r"\(\s*([a-z]|[ivx]{1,4})\s*\)\s*", re.I)

MIN_WORDS = 5


def _clauses(text: str) -> List[str]:
    """Split a page into numbered clauses, then sentences. PDF line breaks are joined first."""
    flat = " ".join(text.split())
    out = []
    for block in CLAUSE_START.split(flat):
        block = block.strip()
        if block:
            out.append(block)
    return out


def _sentences(clause: str) -> List[str]:
    parts = re.split(r"(?<=[.;:])\s+(?=[A-Z(])", clause)
    return [p.strip() for p in parts if p.strip()]


def _covered(candidate: str, quotes: List[str]) -> bool:
    """True if an extracted quote already covers this sentence (either contains the other,
    or most of the sentence's words appear in one quote)."""
    c = norm(candidate)
    c_tokens = c.split()
    if not c_tokens:
        return True
    for q in quotes:
        if not q:
            continue
        if q in c or c in q:
            return True
        q_tokens = set(q.split())
        shared = sum(1 for t in c_tokens if t in q_tokens)
        if shared / len(c_tokens) >= 0.6 and shared >= MIN_WORDS:
            return True
    return False


def _strip_number(s: str) -> str:
    return re.sub(r"^\d{1,2}\.\d{1,2}(?:\.\d{1,2})?\s+", "", s).strip()


def find_obligations(pages: List[Page]) -> List[dict]:
    """Every sentence or listed attachment in the document that obliges the bidder."""
    found = []
    for page_no, text in pages:
        for clause in _clauses(text):
            # Lettered attachment lists: "(a) Copy of NTN certificate (b) ..."
            if ATTACH_INTRO.search(clause) and LETTERED.search(clause):
                pieces = LETTERED.split(clause)
                # pieces = [intro, label, item, label, item, ...]
                for i in range(2, len(pieces), 2):
                    item = pieces[i].strip(" .;,")
                    if len(item.split()) >= 2:
                        found.append({"page": page_no, "text": item, "kind": "attachment"})
                continue
            for sent in _sentences(clause):
                s = _strip_number(sent)
                if len(s.split()) < MIN_WORDS:
                    continue
                if OBLIGATION.search(s) and BIDDER_WORDS.search(s) and not AGENCY_ONLY.search(s):
                    found.append({"page": page_no, "text": s, "kind": "obligation"})
    return found


def add_missed(reqs: List[Requirement], pages: List[Page]) -> List[Requirement]:
    """Append a Needs Review row for every bidder obligation no extracted quote covers.

    Rows already added by an earlier run are not added twice.
    """
    quotes = [norm(r.quote) for r in reqs] + [norm(r.text) for r in reqs]
    out = list(reqs)
    n = len(out)
    for ob in find_obligations(pages):
        if _covered(ob["text"], quotes):
            continue
        n += 1
        is_doc = ob["kind"] == "attachment"
        text = ob["text"]
        out.append(Requirement(
            id=f"R-{n:03d}",
            category="document" if is_doc else "eligibility",
            text=(f"Attach: {text}" if is_doc else text)[:300],
            quote=text[:1200],
            page=ob["page"],
            mandatory=True,
            profile_field="documents_on_hand" if is_doc else "other",
            threshold=None,
            verified=True,   # the text comes from the document itself, not from the model
            verify_note="added by coverage check: the AI did not extract this - review it",
        ))
        quotes.append(norm(text))
    return out


def missed_count(reqs: List[Requirement]) -> int:
    return sum(1 for r in reqs if r.verify_note.startswith("added by coverage check"))
