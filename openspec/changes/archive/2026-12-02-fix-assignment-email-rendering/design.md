# Assignment email rendering

## Context

`make_email_content` in `santa_common/email.py` renders two bodies from the same giver and recipient. All roster values in the HTML body appear between tags. The existing Syrupy snapshot records both complete bodies, including the stray dollar sign on the plain-text name line.

## Goals / Non-Goals

Keep formatting decisions inside `make_email_content`. Its callers supply ordinary roster strings, including strings read from a saved draw. MIME assembly, message headers, and SMTP delivery sit outside this change. The four reader-facing scenarios are in the [assignment-email spec](specs/assignment-email/spec.md).

## Decisions

- **Plain-text label.** Remove the literal dollar sign immediately before the surname in the plain-text template. Use the original first name, surname, and address strings on the existing three lines. A message-wide replacement would also affect the intentional `$30` gift limit.
- **HTML text.** Import `escape` from Python’s standard-library `html` module and apply it to each roster value where the HTML body is built. Reuse the escaped recipient first name in the assignment sentence and mailing label. Escape the giver’s first name, recipient surname and displayed email, both address lines, and the supplied note. The default quote handling preserves visible apostrophes and quotation marks as well as angle brackets and ampersands. Escaping a completed body would turn the template’s formatting tags into visible characters.
- **Optional notes.** Keep the existing `notes is not None` condition. Append a supplied note verbatim to the plain body and escape the same original string once for the HTML list item. With `None`, the plain body ends at its holiday greeting and the HTML list closes after the ordinary gift instructions.

## Risks / Trade-offs

An updated snapshot could approve a second spelling mistake or a missing escape. Use one fictional assignment with punctuation at every HTML insertion point. Check the three label lines and the expected escaped fragments independently before accepting the snapshot. For example, `Use <porch> & ring` must appear verbatim in plain text and as `Use &lt;porch&gt; &amp; ring` in HTML source. This catches both missing and repeated escaping. Verify the absent-note branch separately.
