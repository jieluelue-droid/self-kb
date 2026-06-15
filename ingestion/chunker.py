import re


SENTENCE_PATTERN = re.compile(r".+?(?:[。！？!?]|$)", re.S)


def _sentences(text: str) -> list[tuple[str, int]]:
    sentences: list[tuple[str, int]] = []
    for match in SENTENCE_PATTERN.finditer(text):
        sentence = match.group(0).strip()
        if sentence:
            sentences.append((sentence, match.start()))
    return sentences


def chunk(text: str, chunk_size: int = 400, overlap: int = 50) -> list[dict[str, int | str]]:
    if not text:
        return []

    chunks: list[dict[str, int | str]] = []
    current_parts: list[str] = []
    current_start: int | None = None

    for sentence, start in _sentences(text):
        current_text = "".join(current_parts)
        would_exceed = current_parts and len(current_text) + len(sentence) > chunk_size
        if would_exceed:
            chunks.append(
                {
                    "text": current_text,
                    "chunk_index": len(chunks),
                    "char_start": current_start or 0,
                }
            )
            if overlap > 0:
                overlap_text = current_text[-overlap:]
                current_parts = [overlap_text, sentence]
                current_start = max((current_start or 0) + len(current_text) - overlap, 0)
            else:
                current_parts = [sentence]
                current_start = start
            continue

        if not current_parts:
            current_start = start
        current_parts.append(sentence)

    if current_parts:
        chunks.append(
            {
                "text": "".join(current_parts),
                "chunk_index": len(chunks),
                "char_start": current_start or 0,
            }
        )

    return chunks
