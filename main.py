import argparse
import json
from pathlib import Path


def chunk_text(text, size=200, overlap=30):
    """Return overlapping word chunks; offsets are zero-based, end-exclusive."""
    if size <= 0 or not 0 <= overlap < size:
        raise ValueError("size must be positive and overlap must be between 0 and size - 1")
    words = text.split()
    chunks = []
    start = 0
    while start < len(words):
        end = min(start + size, len(words))
        chunks.append({"id": len(chunks), "start_word": start, "end_word": end,
                       "text": " ".join(words[start:end])})
        if end == len(words):
            break
        start = end - overlap
    return chunks


def main():
    parser = argparse.ArgumentParser(description="Split UTF-8 text into overlapping word chunks as JSON.")
    parser.add_argument("path", type=Path)
    parser.add_argument("--size", type=int, default=200)
    parser.add_argument("--overlap", type=int, default=30)
    args = parser.parse_args()
    try:
        result = chunk_text(args.path.read_text(encoding="utf-8"), args.size, args.overlap)
    except (OSError, UnicodeError, ValueError) as error:
        parser.exit(2, f"error: {error}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
