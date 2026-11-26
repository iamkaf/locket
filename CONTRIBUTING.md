# Contributing

Bug reports, fixes and measurements are welcome. Open an [issue](https://github.com/iamkaf/sleeve/issues) for a bug or an idea, and a pull request for a change. Report a suspected vulnerability privately, as the [security policy](SECURITY.md) describes, not in a public issue.

## Keep the format

Version 1 of the disk and the manifest is frozen ([FORMAT.md](FORMAT.md)). A change may make the tool better, but the same folder and options must still give the same disk and the same manifest, byte for byte, and `sleeve check` must keep accepting every disk and manifest it accepts now. A change that needs other bytes needs a new version number.

The C, `sleeve.c` and `main.c`, is held to the Python reference, `sleeve.py`. A change to what is written goes into both, and `test.py` checks that they still agree. With `--mtools`, a disk must stay the bytes mtools 4.0.49 writes, and in Pinion's profile the bytes Pinion's own disk tool writes; `tests/parity.py` checks that where a checkout of Pinion is at hand.

## Set up

You need a C compiler with AddressSanitizer and UndefinedBehaviorSanitizer, such as Clang, and Python 3. mtools 4.0.49 and `fsck.fat` (dosfstools) are used when installed. There is nothing else to install: the tests build what they need.

## Run the checks

CI runs these on Ubuntu 24.04, from the repository root:

```sh
gcc -std=c11 -O2 -Wall -Wextra -Werror main.c sleeve.c -o sleeve
gcc -std=c11 -Os -Wall -Wextra -Werror -ffreestanding -nostdlib -c sleeve.c -o sleeve.o
CC=clang python3 test.py
python3 tests/parity.py
```

The first two build the tool and the freestanding library with every warning an error. `test.py` builds everything again with both sanitizers and runs the tests the README's [Run the tests](README.md#run-the-tests) section lists, in about fifteen seconds. Ubuntu 24.04's mtools is older than 4.0.49, so CI skips the comparison with it; run it locally. `tests/parity.py` skips without a checkout of Pinion. CI also builds the tool with MSVC and makes and checks a disk on Windows. A pull request needs CI to pass.

If you add a check to the reader, add a test that fails without it.

## Write the change

Keep the library small and freestanding: integer arithmetic, no allocation, no static state, no C library. If a change affects its size, measure it again the way the README describes, and update the table.

Make each commit one change. Write its subject as a short plain sentence, and use its body to say why the change is needed and anything a reader of the diff can't see.
