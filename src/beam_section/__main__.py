"""Entry point: python -m beam_section"""

from .app import App


def main() -> None:
    App().mainloop()


if __name__ == "__main__":
    main()
