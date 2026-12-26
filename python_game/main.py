"""Entry point for Forest Adventure (Python + Pygame).

Supports both `python -m python_game.main` from the workspace root
and `python main.py` from inside the `python_game/` directory.
"""

import os
import sys

if __package__ is None or __package__ == "":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from python_game.game import Game


def main() -> None:
    game = Game()
    game.run()


if __name__ == "__main__":
    main()
