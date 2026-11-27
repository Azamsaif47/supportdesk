# text-chunk-kit

A dependency-free Python CLI for splitting text into overlapping word chunks.

## Usage

Requires Python 3.9+; no third-party packages.

```sh
python3 main.py examples/sample.txt --size 8 --overlap 2
```

Uses whitespace-separated words, not model tokens. Whitespace is normalized in output. Input is read into memory. Offsets refer to the word sequence, not bytes or characters.

## Tests

```sh
python3 -m unittest discover -v
```

## History disclosure

This project was created on November 27, 2026. Its earlier calendar commits are synthetic and backdated for a contribution-calendar experiment; they do not represent development performed on those dates. Actual project implementation is committed with its creation date.
