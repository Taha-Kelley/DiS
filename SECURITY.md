# Security policy

DiS runs entirely on the local computer and has no servers, accounts, telemetry or update
checks. The most sensitive thing it stores is the user's own YouTube session
(`%LOCALAPPDATA%\DiS\cookies.txt`), which is only ever sent to YouTube when fetching metadata or
downloading a video.

## Reporting a vulnerability

Please **do not open a public issue** for security problems. Report them privately through
GitHub's [private vulnerability reporting](https://github.com/Taha-Kelley/DiS-/security/advisories/new)
with:

- the DiS version and Windows version,
- a description of the issue and its impact,
- reproduction steps or a proof of concept,
- any suggested fix.

You can expect an initial response within a few days. Please avoid including real cookies,
tokens or personal links in the report; synthetic examples are enough.

## Out of scope

- Issues that require a compromised local machine or administrator rights.
- Anything that needs a modified `yt-dlp`, FFmpeg, Node.js or Windows installation.
- Reports about YouTube's own service, terms of service or account restrictions.
- Bugs without a security impact belong in the regular issue tracker.

## Supported versions

Only the latest released version on the `main` branch receives fixes.
