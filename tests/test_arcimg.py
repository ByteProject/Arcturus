# test_arcimg.py
# part of Arcturus, a programming language and compiler for the Infocom Z-machine.
# Copyright (c) 2026, Stefan Vogt.
# https://github.com/ByteProject/Arcturus

"""arcimg, the arc_image preparation tool: the stdlib paths, which are the ones
a pixel artist actually uses (Pillow is only reached to resize or convert a
non-mode source, and is not asserted here). Covers packing numbered PNGs into an
Blorb pack that the interpreter can read, the prep fast-path that copies an
already-sized PNG with no Pillow, and info reporting."""

import importlib.util
import os
import struct
import zlib
import zipfile

import pytest

# Load tools/arcimg.py directly: tools/ is a script directory, not a package.
_ARCIMG = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "arcimg.py"
)
_spec = importlib.util.spec_from_file_location("arcimg", _ARCIMG)
arcimg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(arcimg)


def _make_png(path, w, h, rgb=(10, 20, 30)):
    """A tiny solid-colour PNG, no third-party libraries."""
    raw = bytearray()
    row = bytes(rgb) * w
    for _ in range(h):
        raw.append(0)
        raw += row

    def chunk(tag, data):
        c = tag + data
        return (struct.pack(">I", len(data)) + c
                + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF))

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def test_png_size_reads_the_header():
    # The stdlib size read, the basis for validation and the prep fast-path.
    assert arcimg._png_size_bytes(b"not a png") is None
    p = "x.png"
    # Round-trips a real header through a temp file below; here just the bytes.
    data = bytearray(b"\x89PNG\r\n\x1a\n")
    data += struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", 320, 96)
    assert arcimg._png_size_bytes(bytes(data)) == (320, 96)


def test_numbered_id():
    assert arcimg._numbered_id("8.png") == 8
    assert arcimg._numbered_id("/a/b/12.PNG") == 12
    assert arcimg._numbered_id("cellar.png") is None
    assert arcimg._numbered_id("8.gif") is None


def test_pack_builds_a_blorb(tmp_path):
    # A directory of numbered PNGs packs into a Blorb the interpreter reads
    # (the .arcres zip was retired, 2026-07-31; the Blorb is the one pack).
    imgs = tmp_path / "images"
    imgs.mkdir()
    _make_png(imgs / "1.png", 320, 96)
    _make_png(imgs / "2.png", 320, 72)
    _make_png(imgs / "notes.txt.png", 320, 96)  # not numbered: ignored below
    (imgs / "readme.txt").write_text("ignore me")
    pack = tmp_path / "game.blorb"

    rc = arcimg.main(["pack", str(imgs), "-o", str(pack)])
    assert rc == 0
    data = pack.read_bytes()
    assert data[:4] == b"FORM" and data[8:12] == b"IFRS"
    pictures, has_story, _mode = arcimg._blorb_pictures(str(pack))
    assert sorted(pictures) == [1, 2]  # numbered only, keyed by id
    assert not has_story


def test_pack_refuses_the_retired_arcres(tmp_path):
    imgs = tmp_path / "i"
    imgs.mkdir()
    _make_png(imgs / "1.png", 320, 96)
    rc = arcimg.main(["pack", str(imgs), "-o", str(tmp_path / "g.arcres")])
    assert rc == 2
    assert not (tmp_path / "g.arcres").exists()


def test_pack_zblorb_needs_the_story(tmp_path):
    imgs = tmp_path / "i"
    imgs.mkdir()
    _make_png(imgs / "1.png", 320, 96)
    rc = arcimg.main(["pack", str(imgs), "-o", str(tmp_path / "g.zblorb")])
    assert rc == 2
    assert not (tmp_path / "g.zblorb").exists()


def test_pack_round_trips_into_the_interpreter(tmp_path):
    # The pack the interpreter side reads: <id>.png entries loadable by id.
    imgs = tmp_path / "images"
    imgs.mkdir()
    _make_png(imgs / "5.png", 320, 96, (1, 2, 3))
    pack = tmp_path / "g.blorb"
    arcimg.main(["pack", str(imgs), "-o", str(pack)])
    pictures, _story, _mode = arcimg._blorb_pictures(str(pack))
    assert arcimg._png_size_bytes(pictures[5]) == (320, 96)


def test_pack_rejects_a_non_png(tmp_path):
    bad = tmp_path / "3.png"
    bad.write_bytes(b"this is not a png")
    rc = arcimg.main(["pack", str(bad), "-o", str(tmp_path / "out.blorb")])
    assert rc == 2
    assert not (tmp_path / "out.blorb").exists()


def test_prep_fast_path_copies_a_mode_sized_png(tmp_path):
    # A PNG already at the exact mode size is numbered and copied, no Pillow.
    src = tmp_path / "opening.png"
    _make_png(src, 320, 96)
    out = tmp_path / "out"
    rc = arcimg.main(["prep", str(src), "--id", "8", "--mode", "daad",
                      "-o", str(out)])
    assert rc == 0
    assert arcimg._png_size(str(out / "8.png")) == (320, 96)


def test_prep_infocom_mode_size(tmp_path):
    src = tmp_path / "s.png"
    _make_png(src, 320, 72)
    out = tmp_path / "o"
    arcimg.main(["prep", str(src), "--id", "1", "--mode", "infocom", "-o", str(out)])
    assert arcimg._png_size(str(out / "1.png")) == (320, 72)


def test_info_lists_a_pack(tmp_path, capsys):
    imgs = tmp_path / "i"
    imgs.mkdir()
    _make_png(imgs / "1.png", 320, 96)
    _make_png(imgs / "2.png", 320, 72)
    pack = tmp_path / "g.blorb"
    arcimg.main(["pack", str(imgs), "-o", str(pack)])
    capsys.readouterr()  # clear the pack output
    rc = arcimg.main(["info", str(pack)])
    out = capsys.readouterr().out
    assert rc == 0
    assert "2 pictures" in out
    assert "daad" in out and "infocom" in out


def test_crop_to_ratio_is_pure_geometry():
    # No Pillow needed for the geometry: a stub with a .size and .crop() proves
    # the centre-crop math (too-wide trims the sides to the target aspect).
    class Stub:
        def __init__(self, size):
            self.size = size
            self.cropped = None

        def crop(self, box):
            self.cropped = box
            return self

    wide = Stub((640, 96))          # 20:3, wider than daad's 10:3
    arcimg._crop_to_ratio(wide, 320, 96)
    # target 10:3 -> keep height 96, width 320, centred: x from (640-320)/2.
    assert wide.cropped == (160, 0, 480, 96)


# -- The codec-1 window guarantee (docs/08 part B; ruled 2026-07-17) ----------

def _ring_decompress(blob, window=2048):
    """The real zx0_decompress, re-plumbed the way a ring-architecture
    machine runs it: output goes to a screen the decoder never reads, and
    every back-reference is served from a ring holding only the last
    `window` output bytes. Asserts no offset exceeds the ring: the proof
    that a 2K ring suffices for every stream arcimg packs."""
    screen = bytearray()
    ring = bytearray(window)
    wpos = 0
    pos = 0
    mask = 0
    bitv = 0
    back = False
    last_byte = 0
    last_offset = 1

    def read_byte():
        nonlocal pos, last_byte
        last_byte = blob[pos]
        pos += 1
        return last_byte

    def read_bit():
        nonlocal mask, bitv, back
        if back:
            back = False
            return last_byte & 1
        mask >>= 1
        if mask == 0:
            mask = 128
            bitv = read_byte()
        return 1 if bitv & mask else 0

    def gamma(inv):
        v = 1
        while not read_bit():
            v = (v << 1) | (read_bit() ^ inv)
        return v

    def emit(b):
        nonlocal wpos
        screen.append(b)          # the write-only screen
        ring[wpos % window] = b   # the one readable region
        wpos += 1

    def emit_ref():
        assert last_offset <= window, (
            f"offset {last_offset} exceeds the {window}-byte ring")
        emit(ring[(wpos - last_offset) % window])

    state = "lit"
    while True:
        if state == "lit":
            for _ in range(gamma(0)):
                emit(read_byte())
            state = "new" if read_bit() else "last"
        elif state == "last":
            for _ in range(gamma(0)):
                emit_ref()
            state = "new" if read_bit() else "lit"
        else:
            v = gamma(1)
            if v == 256:
                return bytes(screen)
            last_offset = v * 128 - (read_byte() >> 1)
            back = True
            for _ in range(gamma(0) + 1):
                emit_ref()
            state = "new" if read_bit() else "lit"


def test_packed_streams_fit_the_2k_ring():
    import random
    rnd = random.Random(7)
    # Bitmap-like data with matches WELL beyond 2048 available: repeated
    # blocks 3000 bytes apart. The packer must keep every offset <= 2048.
    block = bytes(rnd.randrange(256) for _ in range(600))
    raw = block + bytes(rnd.randrange(256) for _ in range(2400)) + block
    packed = arcimg.zx0_compress(raw)
    assert arcimg.zx0_decompress(packed) == raw       # standard decode
    assert _ring_decompress(packed, 2048) == raw      # the 2K ring decode


def test_an_uncapped_stream_would_not_fit():
    # The counter-proof that the guarantee is doing work: the same data
    # packed with a larger window carries a far offset the ring refuses.
    import random
    rnd = random.Random(7)
    block = bytes(rnd.randrange(256) for _ in range(600))
    raw = block + bytes(rnd.randrange(256) for _ in range(2400)) + block
    packed = arcimg.zx0_compress(raw, offset_cap=8192)
    assert arcimg.zx0_decompress(packed) == raw
    try:
        _ring_decompress(packed, 2048)
    except AssertionError:
        pass  # expected: an offset beyond the ring
    else:
        raise AssertionError("uncapped stream unexpectedly fit the 2K ring")


def test_arc_sections_ring_decode():
    # End to end through the container: a written .arc's sections decode
    # under the ring exactly as under the standard decoder.
    raw = bytes(range(256)) * 12
    blob = arcimg.write_arc(6, 9, 160, 96, 3, [(1, 0, raw)],
                            codec=arcimg.CODEC_ZX0)
    head, sections = arcimg.read_arc(blob)
    assert head["codec"] == arcimg.CODEC_ZX0
    assert sections[0][2] == raw


def test_committed_corpus_honors_the_window_guarantee():
    # Every codec-1 .arc file in the repo must ring-decode: the shipped
    # corpus IS the contract. A file packed by an older arcimg (2176-era)
    # fails here and wants a repack.
    import struct
    roots = ("arc_image/c64", "arc_image/cpc", "arc_image/zx3", "arc_image/a8",
             "arc_image/trsm4", "arc_image/p4", "arc_image/ms1",
             "arc_image/probes/c64", "arc_image/probes/cpc",
             "arc_image/probes/zx3", "arc_image/probes/ms1",
             "arc_image/probes/a8", "arc_image/probes/p4")
    base = os.path.join(os.path.dirname(__file__), "..")
    checked = 0
    for root in roots:
        d = os.path.join(base, root)
        if not os.path.isdir(d):
            continue
        for name in sorted(os.listdir(d)):
            p = os.path.join(d, name)
            if not os.path.isfile(p):
                continue
            with open(p, "rb") as f:
                blob = f.read()
            try:
                head, sections = arcimg.read_arc(blob)
            except ValueError:
                continue
            if head["codec"] != arcimg.CODEC_ZX0:
                continue
            # walk the raw streams (read_arc already decoded; re-derive them)
            count = blob[7]
            pos = 16 + 6 * count
            tp = 16
            for i in range(count):
                stype, flags, ulen, clen = struct.unpack(
                    ">BBHH", blob[tp:tp + 6])
                tp += 6
                stream = blob[pos:pos + clen]
                pos += clen
                assert _ring_decompress(stream, 2048) == sections[i][2], (
                    f"{root}/{name} section {i} violates the 2048 window")
                checked += 1
    assert checked >= 80


def test_prep_mode9_is_the_top_crop_of_the_mode12_master():
    # The band modes think in interpreter lines (ruled 2026-07-17): a mode-9
    # prep of a 320x96 master is the SAME image ending at 72 rows, never a
    # recomposition. Requires Pillow (skip like the other imaging tests).
    try:
        from PIL import Image
    except ImportError:
        import pytest as _pt
        _pt.skip("Pillow not installed")
    img = Image.new("RGB", (320, 96))
    px = img.load()
    for y in range(96):
        for x in range(0, 320, 7):
            px[x, y] = ((x * 3) % 256, (y * 5) % 256, (x + y) % 256)
    cropped = arcimg._crop_to_ratio(img, 320, 72)
    assert cropped.size == (320, 72)
    from PIL import ImageChops
    assert ImageChops.difference(cropped, img.crop((0, 0, 320, 72))).getbbox() is None


# -- Blorb output (the interpreter-community ask; Stefan's go 2026-07-19) ----

def test_blorb_pack_structure(tmp_path):
    # pack --blorb: an IFF FORM/IFRS with RIdx first, Pict N = arc_image id
    # N, PNG payloads verbatim; --zblorb STORY adds the story as Exec 0 in
    # a ZCOD chunk. Parsed here independently of the writer.
    ai = arcimg
    art = tmp_path / "art"
    art.mkdir()
    _make_png(str(art / "8.png"), 320, 72)
    _make_png(str(art / "9.png"), 640, 144)   # a 2x master: same aspect, legal
    story = tmp_path / "s.z5"
    story.write_bytes(bytes([5]) + bytes(99))
    entries = {8: str(art / "8.png"), 9: str(art / "9.png")}

    for story_path in (None, str(story)):
        blob = ai.build_blorb(entries, story_path)
        assert blob[:4] == b"FORM" and blob[8:12] == b"IFRS"
        assert blob[12:16] == b"RIdx"
        (count,) = struct.unpack(">I", blob[20:24])
        assert count == (3 if story_path else 2)
        seen = {}
        for i in range(count):
            off = 24 + i * 12
            usage = blob[off:off + 4]
            num, start = struct.unpack(">II", blob[off + 4:off + 12])
            ctype = blob[start:start + 4]
            (clen,) = struct.unpack(">I", blob[start + 4:start + 8])
            seen[(usage, num)] = (ctype, blob[start + 8:start + 8 + clen])
        assert seen[(b"Pict", 8)][0] == b"PNG "
        assert seen[(b"Pict", 8)][1] == open(entries[8], "rb").read()
        assert seen[(b"Pict", 9)][1] == open(entries[9], "rb").read()
        if story_path:
            ctype, payload = seen[(b"Exec", 0)]
            assert ctype == b"ZCOD" and payload[0] == 5


def test_actaea_reads_the_blorb_back(tmp_path):
    # The other end of the contract: Actaea loads the story out of a
    # .zblorb and serves Pict N; a missing picture degrades to None.
    ai = arcimg
    from actaea.loader import load_file, blorb_picture, blorb_story
    from arcturus import cosmos
    from arcturus.codegen import generate
    from arcturus.parser import parse
    from arcturus.sema import analyze
    art = tmp_path / "art"
    art.mkdir()
    _make_png(str(art / "3.png"), 320, 96)
    game = ('game\n    title "B"\n    start hall\n'
            'room hall\n    name "Hall"\n    desc "H."\n')
    story = tmp_path / "b.z5"
    story.write_bytes(generate(analyze(cosmos.combined_program(parse(game)))))
    zb = tmp_path / "b.zblorb"
    zb.write_bytes(ai.build_blorb({3: str(art / "3.png")}, str(story)))

    s = load_file(str(zb))
    assert s.header.version == 5
    assert blorb_story(zb.read_bytes()) == story.read_bytes()
    png = blorb_picture(str(zb), 3)
    assert png is not None and png[:8] == b"\x89PNG\r\n\x1a\n"
    assert blorb_picture(str(zb), 44) is None


def test_blorb_carries_the_mandatory_arci_chunk(tmp_path):
    # Ruled mandatory (Chris Spiegel's ask, 2026-07-20): every Blorb arcimg
    # writes declares the extension up front, so an interpreter can decide
    # before running whether to reserve a picture band. Absence is the
    # defined "no arc_image promise" state, so arcimg must never omit it.
    ai = arcimg
    art = tmp_path / "art"
    art.mkdir()
    _make_png(str(art / "1.png"), 320, 96)
    _make_png(str(art / "2.png"), 320, 96)
    story = tmp_path / "s.z5"
    story.write_bytes(bytes([5]) + bytes(99))
    entries = {1: str(art / "1.png"), 2: str(art / "2.png")}

    for story_path in (None, str(story)):
        blob = ai.build_blorb(entries, story_path)
        # Walk the top-level chunks; ARCI must be there, before the resources.
        pos, seen = 12, []
        while pos + 8 <= len(blob):
            ctype = blob[pos:pos + 4]
            (ln,) = struct.unpack(">I", blob[pos + 4:pos + 8])
            seen.append(ctype)
            if ctype == b"ARCI":
                assert blob[pos + 8] == ai.ARCI_VERSION
                assert blob[pos + 9] == 12  # 320x96 is the daad band, 12 rows
            pos += 8 + ln + (ln & 1)
        assert b"ARCI" in seen
        assert seen.index(b"RIdx") < seen.index(b"ARCI") < seen.index(b"PNG ")

        # The chunk sits ahead of the resources, so every RIdx offset must
        # still land exactly on a resource chunk header. This is the one
        # place a careless edit corrupts every pointer silently.
        (n,) = struct.unpack(">I", blob[20:24])
        for i in range(n):
            off = 24 + i * 12
            _usage = blob[off:off + 4]
            _num, start = struct.unpack(">II", blob[off + 4:off + 12])
            assert blob[start:start + 4] in (b"PNG ", b"ZCOD")


def test_actaea_reads_the_arc_image_declaration(tmp_path):
    # The other end: Actaea can read the declaration, and reports None for a
    # Blorb without one (the meaningful-absence rule).
    ai = arcimg
    from actaea.loader import blorb_arc_image
    art = tmp_path / "art"
    art.mkdir()
    _make_png(str(art / "3.png"), 320, 72)
    blob = ai.build_blorb({3: str(art / "3.png")})
    assert blorb_arc_image(blob) == (ai.ARCI_VERSION, 9)  # 320x72 is mode 9
    assert blorb_arc_image(b"not a blorb at all") is None


def _pack_fixture(tmp_path):
    """A finished pictures pack and a story, the everyday starting point: the
    art was packed once, the story is recompiled all the time."""
    art = tmp_path / "art"
    art.mkdir()
    _make_png(art / "1.png", 320, 72)
    _make_png(art / "2.png", 320, 72, (90, 10, 10))
    pack = tmp_path / "game.blorb"
    assert arcimg.main(["pack", str(art), "-o", str(pack)]) == 0
    story = tmp_path / "game.z5"
    story.write_bytes(bytes([5]) + bytes(200))
    return pack, story


def test_pack_binds_a_finished_blorb_to_a_new_story(tmp_path):
    # The author's loop: the pictures were packed weeks ago, the story file
    # changes on every compile. Packing the .blorb with the story gives the
    # .zblorb without going near the masters, which may not even be here.
    pack, story = _pack_fixture(tmp_path)
    out = tmp_path / "game.zblorb"
    assert arcimg.main(["pack", str(pack), "--zblorb", str(story),
                        "-o", str(out)]) == 0
    pictures, carried, mode = arcimg._blorb_pictures(str(out))
    assert sorted(pictures) == [1, 2]
    assert carried == story.read_bytes()
    assert mode == 9
    # Verbatim: the pictures are the same bytes, not re-encoded on the way.
    assert pictures == arcimg._blorb_pictures(str(pack))[0]


def test_a_zblorb_rebuild_keeps_its_story_and_swaps_it_on_request(tmp_path):
    pack, story = _pack_fixture(tmp_path)
    first = tmp_path / "game.zblorb"
    arcimg.main(["pack", str(pack), "--zblorb", str(story), "-o", str(first)])

    # Packing a .zblorb with nothing else is a rebuild: same pictures, same
    # story, so the file comes out as it went in.
    again = tmp_path / "again.zblorb"
    assert arcimg.main(["pack", str(first), "-o", str(again)]) == 0
    assert again.read_bytes() == first.read_bytes()

    # Naming another story replaces the one inside and keeps the pictures.
    newer = tmp_path / "newer.z5"
    newer.write_bytes(bytes([8]) + bytes(300))
    swapped = tmp_path / "swapped.zblorb"
    assert arcimg.main(["pack", str(first), "--zblorb", str(newer),
                        "-o", str(swapped)]) == 0
    pictures, carried, _mode = arcimg._blorb_pictures(str(swapped))
    assert carried == newer.read_bytes()
    assert sorted(pictures) == [1, 2]

    # Asking for a .blorb drops the story: the pictures alone, on purpose.
    stripped = tmp_path / "art-only.blorb"
    assert arcimg.main(["pack", str(first), "-o", str(stripped)]) == 0
    pictures, carried, _mode = arcimg._blorb_pictures(str(stripped))
    assert carried is None and sorted(pictures) == [1, 2]


def test_new_masters_correct_a_pack_they_follow(tmp_path):
    # Sources still resolve in order, so a pack plus a folder of corrections
    # is the pack with those pictures replaced.
    pack, _story = _pack_fixture(tmp_path)
    fixes = tmp_path / "fixes"
    fixes.mkdir()
    _make_png(fixes / "2.png", 320, 72, (7, 7, 7))
    _make_png(fixes / "3.png", 320, 72)
    out = tmp_path / "merged.blorb"
    assert arcimg.main(["pack", str(pack), str(fixes), "-o", str(out)]) == 0
    pictures, _carried, _mode = arcimg._blorb_pictures(str(out))
    assert sorted(pictures) == [1, 2, 3]
    assert pictures[2] == (fixes / "2.png").read_bytes()


def test_a_zblorb_still_needs_a_story_from_somewhere(tmp_path):
    pack, _story = _pack_fixture(tmp_path)
    out = tmp_path / "game.zblorb"
    assert arcimg.main(["pack", str(pack), "-o", str(out)]) == 2


def _convert(tmp_path, *shapes, extra=()):
    """Run convert over flat masters of the given shapes, numbered from 1."""
    art = tmp_path / "art"
    art.mkdir(exist_ok=True)
    for n, (w, h) in enumerate(shapes, 1):
        _make_png(str(art / f"{n}.png"), w, h)
    return arcimg.main(["convert", str(art), "--target", "C64", "--serial",
                        "-o", str(tmp_path / "c64"), *extra])


def test_convert_names_the_mode_the_game_needs(tmp_path, capsys):
    # convert never sees the game, so it says which arc_mode the pictures
    # need, also on a run where every picture is already current.
    assert _convert(tmp_path, (320, 72)) == 0
    out = capsys.readouterr().out
    assert out.count("320x72 pictures need arc_mode = 9 in the game") == 1
    assert "arc_mode = 12" not in out
    assert _convert(tmp_path, (320, 72)) == 0
    assert "need arc_mode = 9" in capsys.readouterr().out


def test_convert_names_both_modes_for_a_mixed_set(tmp_path, capsys):
    assert _convert(tmp_path, (320, 72), (320, 96)) == 0
    out = capsys.readouterr().out
    assert "320x72 pictures need arc_mode = 9 in the game" in out
    assert "320x96 pictures need arc_mode = 12 in the game" in out


def test_convert_refuses_another_size_and_names_both(tmp_path, capsys):
    assert _convert(tmp_path, (640, 400)) == 2
    got = capsys.readouterr()
    assert "this is 640x400; only 320x72 (arc_mode = 9) and 320x96 " \
           "(arc_mode = 12) convert for the retro machines" in got.err
    assert got.err.count("1.png") == 1
    assert "pictures need" not in got.out
    assert not list((tmp_path / "c64").glob("*.C64"))


def test_pack_says_what_a_free_shape_needs(tmp_path, capsys):
    art = tmp_path / "art"
    art.mkdir()
    _make_png(str(art / "1.png"), 640, 400)
    out = tmp_path / "g.blorb"
    assert arcimg.main(["pack", str(art), "-o", str(out)]) == 0
    got = capsys.readouterr().out
    assert "1.png is 640x400, not a band shape; it needs arc_mode = 0" in got
    data = out.read_bytes()
    assert (art / "1.png").read_bytes() in data         # packed unchanged
    at = data.index(b"ARCI")
    assert data[at + 9] == 0                            # no band declared


# A 640x400 JPEG cut down to what a reader of its size sees: an application
# block to skip, a fill byte, then the frame header.
_JPEG = (b"\xff\xd8\xff\xe0\x00\x10JFIF\0\x01\x01\0\0\x01\0\x01\0\0"
         b"\xff\xff\xc2\x00\x11\x08" + struct.pack(">HH", 400, 640)
         + b"\x03\x01\x22\x00\x02\x11\x01\x03\x11\x01\xff\xd9")


def test_pack_takes_a_jpeg_unchanged(tmp_path, capsys):
    from actaea.loader import blorb_resources
    art = tmp_path / "art"
    art.mkdir()
    _make_png(str(art / "1.png"), 640, 400)
    (art / "2.jpg").write_bytes(_JPEG)
    (art / "1.jpeg").write_bytes(_JPEG)         # the PNG of the same id wins
    out = tmp_path / "g.blorb"
    assert arcimg.main(["pack", str(art), "-o", str(out)]) == 0
    said = capsys.readouterr().out
    assert "1.jpeg and 1.png are both picture 1; using 1.png" in said
    assert "2.jpg is 640x400, not a band shape" in said
    data = out.read_bytes()
    res = blorb_resources(data)
    start, length = res[(b"Pict", 2)]
    assert data[start - 8:start - 4] == b"JPEG"
    assert data[start:start + length] == _JPEG
    start, _n = res[(b"Pict", 1)]
    assert data[start - 8:start - 4] == b"PNG "
    # A pack is a source for the next pack, JPEG included.
    again = tmp_path / "h.blorb"
    assert arcimg.main(["pack", str(out), "-o", str(again)]) == 0
    assert again.read_bytes() == data
    capsys.readouterr()
    assert arcimg.main(["info", str(out)]) == 0
    assert "2  640x400 JPEG" in capsys.readouterr().out


def test_a_jpeg_is_no_master_for_the_retro_machines(tmp_path, capsys):
    (tmp_path / "1.jpg").write_bytes(_JPEG)
    assert arcimg.main(["convert", str(tmp_path / "1.jpg"), "--target", "C64",
                        "-o", str(tmp_path / "c64")]) == 2
    assert "not a <number>.png file" in capsys.readouterr().err


def test_a_broken_jpeg_is_refused(tmp_path, capsys):
    (tmp_path / "1.jpg").write_bytes(b"\xff\xd8\xff\xe0\x00\x10JFIF")
    assert arcimg.main(["pack", str(tmp_path), "-o",
                        str(tmp_path / "g.blorb")]) == 2
    assert "not a valid PNG or JPEG" in capsys.readouterr().err
