# Menagerie Pin Policy

The exact full Git SHA is deliberately not guessed or copied from a search result. On the first successful Windows setup, `fetch_menagerie.ps1` clones the repository and writes `vendor/menagerie.lock.json` with the actual checked-out SHA and SHA-256 hashes of the UR5e source files. Commit that lock file. All later setup runs check out and verify the exact SHA.
