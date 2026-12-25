# Agent rules

## Code structure check

- After every code change, once the tests pass (`python -m pytest tests`) and before you report the work as done: run `deslop-please` from the project root to check for sloppy code structure. Do this without being asked. Skip it only when no code file changed, and say so.
- Exit code 0 means clean, 1 means findings, 2 means it could not run. Never report the check as passed when it did not run.
- If the command is missing, install version 0.3.0:
    - Linux and Apple Silicon Mac: `curl -fsSL https://raw.githubusercontent.com/deterministic-machines/deslop-please/v0.3.0/install.sh | DESLOP_PLEASE_VERSION=0.3.0 sh`. It goes to `~/.local/bin`; call it by that path if it is not on `PATH`.
    - Windows and Intel Mac: the author publishes no build. Tell the owner; with Rust, `cargo install deslop-please --version 0.3.0 --locked` works.
- Fix errors in the code you changed. Findings that were there before: list them and ask before fixing them.
- Fix errors from first principles. Do not make mechanical moves to hide them, and do not mute them with `--ignore` or an allow file unless the owner agrees.
    - `module-cycle` and `tangle`: what is the intended layer of abstraction? Which module should be at which layer?
    - `field-leak` and `shallow-module`: why do these fields or functions exist at all? What are the patterns of use? Can they be hidden behind a narrow interface? Fix them together, not one leak at a time.
    - `time-in-test`: what is the test waiting for? Wait for that itself, or pass the clock in and let the test set it.
    - Draw a diagram of the structure before and after, so the owner can follow the change.
- Run the tests again after fixing.
