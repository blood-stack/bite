# Blood needs a manifest before pinning

The first attempt to pin the compiler ran in an empty repository. Blood
reported `no workspace.blood or package.blood found above '.'`. No package
or compiler default changed. This happened before the ABI test.

The installed package guide scopes the pin to a workspace or package.
Searching incident memory for the diagnostic and `blood toolchain` found
unrelated pointer handling guidance and no registered fix. The repository
had neither manifest. Creating `workspace.blood` before running
`blood toolchain use 0.0.25` resolved the ordering issue. Both that command
and `blood --version` exited 0. The workspace now contains the pin, so
future checkouts need no repair command.

The native assertion failed with `0 != 1` against the stub and passed with
the intended return value. `scripts/check bitenative/src/abi_tests.blood 1`,
`blood check` and `blood lint` all exited 0. No desktop restart was needed.
