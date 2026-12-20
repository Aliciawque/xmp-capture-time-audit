# XMP Capture Time Audit

An XMP sidecar can carry capture-date metadata that disagrees with a photo's
approved time. Check the actual sidecar before you hand it off or import it.
The tool requires an independent expected instant; it does not guess which
tag source, timezone or sorting policy an application should use.

    python3 xmp_capture_time_audit.py examples/match.xmp --expected 2026-07-05T04:30:00Z
    python3 xmp_capture_time_audit.py examples/conflict.xmp --expected 2026-07-05T04:30:00Z
    python3 -B -m unittest discover -s tests -v

Python 3.10+, standard library, offline/read-only. Use `-` to read UTF-8 XML
from stdin. The JSON report exposes the expected UTC time, each supported
field's UTC and signed difference (sidecar minus expected), and whether
supported fields disagree. It does not echo filenames or unrelated metadata.

It checks simple attributes and elements of top-level RDF Description in one
single-subject UTF-8 XMP packet: Adobe `exif:DateTimeOriginal` and
`photoshop:DateCreated` namespaces, irrespective of prefix. Non-date XMP is
ignored. The supported date subset is `YYYY-MM-DDTHH:MM:SS[.ffffff][Z|±HH:MM]`.
A missing offset or `-00:00` is not accepted as a qualified capture time.
Other values (partial dates, EXIF's colon-delimited date, leap seconds) are
reported unsupported rather than converted. A known offset may move a
timestamp onto a different date in UTC without creating a mismatch.

Exit 0 means at least one supported field and all supported values match.
Exit 1 means one or more values mismatch, lack a known offset, are unsupported,
or no supported field exists. Exit 2 is invalid input/container or expected
argument. The two fields can serve different purposes; run this policy only
when both are intended to represent the same approved instant.

This is not a full XMP validator, an embedded-EXIF or filename matcher, an
Immich integration or a metadata writer. It ignores application fallback
rules, file times, guessed time zones and GPS. The [Immich XMP sidecar
documentation](https://docs.immich.app/features/xmp-sidecars/) gives the wider
import context. [Adobe EXIF namespace](https://developer.adobe.com/xmp/docs/xmp-namespaces/exif/).
