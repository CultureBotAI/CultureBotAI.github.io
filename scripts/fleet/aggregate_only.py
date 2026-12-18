"""Decide which source records may contribute only anonymous census counts."""
import hashlib
import html
import json
from functools import lru_cache
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote, unquote_plus

# One commitment to the complete allocation of immutable numeric IDs. Its
# width and digest suffice to verify membership without a published ID list.
WIDTH = 26
ALLOCATION = "d247548dc017d28d6fa072b8b09043ec4f33048aa589f56e4501b220b85f341a"
INTRODUCTION = "7c33c1960a538f0ba0d0025eefd14fc9f026a67887b591a61346b68127cd4784"
OWNER = re.compile(r"""^(?:['"]?(?:identifier|id)['"]?)[ \t]*:[ \t]*([^\n]+)""", re.M)
NATIVE = re.compile(r"traitmech:(\d+)", re.I)
REFERENCE = re.compile(r"(?<![a-z0-9])traitmech(?:[:_/-]|\s+)(\d+)(?![a-z0-9])", re.I)
SEPARATOR = re.compile(r"[-_\u2010-\u2015\u2212\s]+")
_aliases = None


def _normalize(value):
    return SEPARATOR.sub(" ", value.casefold()).strip()


def _decode(value, decode_url):
    while "%" in value or "&" in value or (decode_url is unquote_plus and "+" in value):
        decoded = decode_url(html.unescape(value))
        if decoded == value:
            break
        value = decoded
    return value


def digest(value):
    return hashlib.sha256(value.encode("ascii")).hexdigest()


@lru_cache(maxsize=8192)
def block_digest(start):
    return digest(",".join(str(n) for n in range(start, start + WIDTH)))


@lru_cache(maxsize=8192)
def protected_number(number):
    return any(block_digest(start) == ALLOCATION
               for start in range(max(0, number - WIDTH + 1), number + 1))


def read_owner(text):
    """Only an unambiguous top-level identity may determine record visibility."""
    if text.lstrip().startswith("{"):
        # Preserve duplicate top-level keys when JSON is stored as YAML.
        fields = json.loads(text, object_pairs_hook=lambda pairs: pairs)
        ids = [value for key, value in fields if key in {"identifier", "id"}]
    else:
        ids = [m.split(" #", 1)[0].strip().strip("'\"") for m in OWNER.findall(text)]
    if len(ids) != 1 or not isinstance(ids[0], str) or not re.fullmatch(r"[\w.-]+:[\w.-]+", ids[0]):
        raise ValueError("TraitMech record has a missing or ambiguous top-level identity")
    return ids[0]


def owner_number(text):
    match = NATIVE.fullmatch(read_owner(text))
    if match:
        n = int(match[1])
        if protected_number(n):
            return n
    return None


def counts_only(mech, text):
    return mech == "TraitMech" and owner_number(text) is not None


def introduced(root):
    """Differentiate a complete older checkout from removal of the entire cohort."""
    def git(*args):
        return subprocess.check_output(["git", "-C", root, *args], text=True).strip()
    if Path(git("rev-parse", "--show-toplevel")).resolve() != Path(root).resolve():
        raise ValueError("Aggregate-only membership requires the source checkout's own history")
    if any(digest(sha) == INTRODUCTION for sha in git("rev-list", "HEAD").splitlines()):
        return True
    if git("rev-parse", "--is-shallow-repository") == "true":
        raise ValueError("Cannot establish aggregate-only membership from incomplete source history")
    return False


def prepare(root, documents, display_identity):
    """Check membership once per build. Source filenames stay in memory."""
    global _aliases
    members, aliases = set(), set()
    directory = Path(root) / "data/traits"
    for path, text in documents:
        number = owner_number(text)
        if number is None:
            continue
        if number in members:
            raise ValueError("Duplicate aggregate-only record identity")
        members.add(number)
        stem = Path(path).relative_to(directory).with_suffix("").as_posix()
        _, label, _ = display_identity(path, text, "TraitMech")
        for candidate in (stem, Path(path).stem, label):
            folded = _normalize(candidate)
            if folded:
                aliases.add(folded)
    if len(members) != WIDTH and (members or introduced(root)):
        raise ValueError(f"Aggregate-only source membership is incomplete ({len(members)} of {WIDTH})")
    # Aliases exist only for outgoing-field checks in this process. Match whole
    # names or routes, including references embedded in another record's label.
    spellings = "|".join(re.escape(x) for x in sorted(aliases, key=len, reverse=True) if x)
    _aliases = re.compile(r"(?<![a-z0-9])(?:" + spellings + r")(?![a-z0-9])") if spellings else None


def public_text(value):
    """Screen just the fields which might reach a public detail or a label vote."""
    if not value:
        return True
    candidates = [_decode(value, unquote)]
    if "+" in value or "%" in value or "&" in value:
        plus = _decode(value, unquote_plus)
        if plus != candidates[0]:
            candidates.append(plus)
    for text in candidates:
        folded = _normalize(text)
        if _aliases and _aliases.search(folded):
            return False
        for variant in (" ".join(text.casefold().split()), folded):
            if "traitmech" in variant and any(
                protected_number(int(match[1])) for match in REFERENCE.finditer(variant)
            ):
                return False
    return True


def check_public_text(value):
    if not public_text(value):
        raise ValueError("Public output refers to an aggregate-only record")
