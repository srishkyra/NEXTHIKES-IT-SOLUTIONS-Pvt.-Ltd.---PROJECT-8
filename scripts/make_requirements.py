"""Write requirements.txt from the versions installed in this environment.

Author: Srishti Sharma

Run from the project root:  python -m scripts.make_requirements
"""

from importlib import metadata

from src import config

# Only what the API and the app need at run time
PACKAGES = [
    "numpy", "pandas", "pyarrow", "scipy", "scikit-learn", "nltk",
    "matplotlib", "plotly", "flask", "streamlit",
]
# Production web server, used only inside the API container
EXTRA = ["gunicorn==27.0.1"]


def main():
    lines = [f"{name}=={metadata.version(name)}" for name in PACKAGES] + EXTRA
    path = config.PROJECT_ROOT / "requirements.txt"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
