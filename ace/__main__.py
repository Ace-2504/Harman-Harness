"""Enable ``python3 -m ace`` by deferring to the CLI's main()."""

from .cli import main

if __name__ == "__main__":
    main()
