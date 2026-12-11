"""Prompt construction and citation parsing for grounded answers (Phase 5).

The model sees numbered passages [P1]..[Pn] and must cite one after every
sentence. The parser then checks every sentence: which passages it cites,
whether those numbers exist, and which sentences carry no citation at all.
Whether a cited passage actually supports its sentence is Phase 6
(claim verification), not checked here.
"""
import re
from dataclasses import dataclass, field

INSUFFICIENT = "INSUFFICIENT_EVIDENCE"
MAX_PASSAGE_CHARS = 1500

SYSTEM_PROMPT = f"""You are a research assistant that answers ONLY from the numbered evidence passages you are given.
Rules:
1. Use only facts stated in the passages. Do not use outside knowledge.
2. End every sentence with the passage number(s) that support it, written like [P1] or [P1][P3], placed before the full stop.
3. Never cite a passage number that was not given. Never invent papers, authors, results, DOIs or quotations.
4. If the passages disagree, say so and cite both sides.
5. If the passages do not contain enough information to answer, reply with exactly {INSUFFICIENT} and nothing else.
6. Write 3 to 8 sentences of plain prose. No headings, no bullet points, no reference list."""


def _passage_header(index: int, passage: dict) -> str:
    paper = passage.get("paper", {})
    bits = [paper.get("title") or "Untitled"]
    if paper.get("year"):
        bits.append(str(paper["year"]))
    if passage.get("page"):
        bits.append(f"page {passage['page']}")
    bits.append("full text" if paper.get("content_level") == "full_text" else "abstract")
    return f"[P{index}] (" + "; ".join(bits) + ")"


def build_messages(question: str, passages: list[dict]) -> list[dict]:
    blocks = []
    for i, passage in enumerate(passages, start=1):
        text = " ".join((passage.get("text") or "").split())
        if len(text) > MAX_PASSAGE_CHARS:
            text = text[:MAX_PASSAGE_CHARS].rsplit(" ", 1)[0] + " …"
        blocks.append(f"{_passage_header(i, passage)}\n{text}")
    user = "Evidence passages:\n\n" + "\n\n".join(blocks) + f"\n\nQuestion: {question}\n\nAnswer:"
    return [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}]


@dataclass
class ParsedAnswer:
    text: str
    abstained: bool
    sentences: list[dict] = field(default_factory=list)
    invalid_citations: list[int] = field(default_factory=list)
    cited_passages: list[int] = field(default_factory=list)

    @property
    def uncited_count(self) -> int:
        return sum(1 for s in self.sentences if not s["citations"])

    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "abstained": self.abstained,
            "sentences": self.sentences,
            "invalid_citations": self.invalid_citations,
            "cited_passages": self.cited_passages,
            "uncited_sentences": self.uncited_count,
        }


_CITE = re.compile(r"\[\s*P\s*(\d+)\s*\]", re.IGNORECASE)


def _normalise_citations(text: str) -> str:
    # [P1, P2] / [P1; 2] / [1, 2] style groups -> [P1][P2]
    def group(match):
        numbers = re.findall(r"\d+", match.group(0))
        return "".join(f"[P{n}]" for n in numbers)
    text = re.sub(r"\[\s*P?\s*\d+(?:\s*[,;]\s*P?\s*\d+)+\s*\]", group, text, flags=re.IGNORECASE)
    text = _CITE.sub(lambda m: f"[P{int(m.group(1))}]", text)
    # move citations written after the full stop to before it: "claim. [P1]" -> "claim [P1]."
    return re.sub(r"([.!?])((?:\s*\[P\d+\])+)", lambda m: " " + m.group(2).strip() + m.group(1), text)


def parse_answer(raw: str, passage_count: int) -> ParsedAnswer:
    text = re.sub(r"(?is)<think>.*?</think>", "", raw or "").strip()   # reasoning models may include their thinking
    if not text or text.strip(" .").upper() == INSUFFICIENT or text.upper().startswith(INSUFFICIENT):
        return ParsedAnswer(text="", abstained=True)
    text = re.sub(r"(?m)^\s*(?:[-*•]|\d+[.)])\s+", "", text)      # drop list markers if any
    text = _normalise_citations(" ".join(text.split()))
    pieces = [p.strip() for p in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9(\"'])", text) if p.strip()]

    sentences, invalid, cited = [], [], []
    for piece in pieces:
        numbers = [int(n) for n in re.findall(r"\[P(\d+)\]", piece)]
        valid = []
        for n in numbers:
            if 1 <= n <= passage_count:
                if n not in valid:
                    valid.append(n)
            elif n not in invalid:
                invalid.append(n)
        clean = re.sub(r"\s*\[P\d+\]", "", piece).strip()
        clean = re.sub(r"\s+([.,;:!?])", r"\1", clean)
        if not clean:
            continue
        sentences.append({"index": len(sentences), "text": clean, "citations": valid})
        cited.extend(n for n in valid if n not in cited)
    return ParsedAnswer(text=text, abstained=False, sentences=sentences,
                        invalid_citations=sorted(invalid), cited_passages=sorted(cited))
