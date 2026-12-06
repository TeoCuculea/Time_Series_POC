"""
echo_poc.py — entry point for the "echo of anomalies in TSFMs" experiments.

The code lives in the echo/ package (structure in README.md, every command in docs/COMMANDS.md).

Examples:
  python echo_poc.py --help                       the subcommands
  python echo_poc.py rebuild                      everything without GPU, up to the tests
  python echo_poc.py h4 --tsfm small,base,c2,timesfm,tirex,t5
  python echo_poc.py plot --tsfm small --kind burst --len 0.5 --period 48

The old flags (python echo_poc.py --h4 ...) still work and print the new form.
"""

from echo.cli import main

if __name__ == "__main__":
    main()
