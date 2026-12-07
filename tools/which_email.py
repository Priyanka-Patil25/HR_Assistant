"""Does data/handbook.md belong to this email?  (It does NOT change any file.)

    python tools/which_email.py your.invitation@email.com

Every email makes a different handbook. Your handbook, your answer keys and the graders' hidden handbook must all come
from the SAME email: the one your invitation was sent to.
"""
import importlib.util, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.stdout.reconfigure(encoding="utf-8")
spec = importlib.util.spec_from_file_location("generate", ROOT / "data" / "generate.py")
gen = importlib.util.module_from_spec(spec); spec.loader.exec_module(gen)

email = sys.argv[1].strip()
with tempfile.TemporaryDirectory() as folder:
    gen.make(email, Path(folder))
    expected = (Path(folder) / "handbook.md").read_text(encoding="utf-8").replace("\r\n", "\n")
current = (ROOT / "data" / "handbook.md").read_text(encoding="utf-8").replace("\r\n", "\n")
if expected == current:
    print(f"MATCH: your data/handbook.md was made from {email}")
else:
    print(f"DIFFERENT: your data/handbook.md was NOT made from {email}")
    print(f"Fix:  python data/generate.py --me {email}   then re-run the make_*questions.py scripts with the same email")
